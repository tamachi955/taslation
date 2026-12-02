"""DEVELOPER TOOL, NOT PART OF THE APPLICATION: the work behind the reader replayed on the public sample pages, its read
ahead off and on (``behind_read_ahead``), numbers only.

The pages of OpenMantra (``~/.taslation/datasets/openmantra``: tools/fetch_openmantra.py; CC BY-NC, never shipped) are
taken as frames the reader turned past with no page job on them, one after the other (a quick flip: all of them before
the backlog's first step, so that every pass has the same order of work), as the window takes such a frame
(`backlog.catch_frame`: caught for good, packed, read behind the reader), into the window's own backlog
(`backlog.backlog_of`), whose steps the window's own pieces run: its idle look queues them (`backlog.tick`, every
EVENTS_IDLE_MS, EVENTS_BUSY_MS while a page job runs, as the window's event pump), its worker takes the jobs
(`ui.jobs.next_job`); a page on show is the window's page job without a gate (`backlog.tracking_for`,
`Pipeline.page_on_show`, `Pipeline.process`, `Tracking.finished`, the saves, `Pipeline.keep_shown`), and a turn stops
the step under way as the window's does (`Pipeline.behind_stop`, `ui.live._stop_behind`; the page job before turned
away from, `pipeline.turn_away`). The readers and the translation program are TASlation's own, as the window starts
them (`ocr.Readers` with the session's plan, `ocr.place.plan_for`; --engine: `translate.models.make_translator` over
`models.engine_for` - llama-server started by the first request, on a loopback port of its own, stopped at the end by
`llama_server.finish_all`), or --canned MS (tools/canned_engine.py: a server in its place answering each line after
MS ms, no model). Nothing is drawn, no window opened, no key taken.

Every pass begins alike: with --server fresh (the default) the translation program is started anew for it (the one
before stopped: `models.forget_engines`) - no prompt of an earlier pass in the server's slot nor in its RAM prompt cache
(``--cache-ram``), which would let a request of this pass continue from a prefix the server computed otherwise -, then
asked one line (the model loaded, as the window does at its start); --server kept keeps one server for the whole run, as
before 2026-12-03. Then, for each of --read-ahead (off, on, or both: off first) two passes, each from a cold cache in a
scratch folder of its own, the same seed, the same pages:

* plain: --pages pages fed, nothing else - the time from the first step's start to the last step's end, each step's
  median (a read, a read done ahead, a translation: its own seconds), what came of the reads ahead, the translator's
  requests beside a read ahead and alone (median ms, lines a second: PLaMo asks one line a request), the GPU's peak
  (torch's allocated memory of this process, and the card's used memory by NVML every 0.2 s: the translation
  program's too), and the translations: IDENTICAL line by line between the two plain passes, or how many lines differ,
  and for every request to the server apart (its prompt, seed or answer) its number, page and call, whether its prompt
  was the same (a digest), its seed and the prompt's tokens the server took from its cache against the prompt's length
  in both runs - what changed first says why: "prompt" (an input of the request changed: the call's lines - "read" -,
  its earlier pairs - "context" - or else), "seed", "cache" (the same prompt and seed continued from another part of
  the server's cache: the KV cache's numbers differ a little that way) or "engine" (the same prompt, seed and cache,
  another answer: the server itself);
* turns (--turn-every S, 0 for none): the same pages fed, and every S seconds a page on show - a page of its own, never
  among those fed (--turn-pages) - read and translated as the window's page job while the backlog works, until the
  backlog is done: from each turn, the ms to its first translated line and to its end (median, p90, max), the waits of
  the turns for the step under way (`Backlog.waits`), and the same numbers of the backlog as the plain pass; and per
  turn what it met and where its time went (`turn_parts`): what was under way (`Backlog.doing`: a read, a
  translation - with a read ahead beside it or not -, the wait for a read ahead after a translation, its taking up, a
  page job, nothing), whether a request of the backlog's was in the server then, the ms until the page's job began
  (the step's stop, a read ahead's own end among it), until its first request (its reading), that request's ms - the
  server's own and what it waited for before it: a request given up still computed by the server, the connection;
  with --canned the server's ms are the canned engine's reckoning, a few ms over the request's at times -, and its
  first line; the five slowest turns are printed so.

--control runs the plain pass twice with the read ahead off (no turns pass) and compares the two as off and on are
compared: what the server gives the same requests from one run to the next.

Every request to the server is labelled against the last one sent to the same slot, in memory (`classify`: where its
prompt parts from what the slot holds - tools/prompt_replay.py's reasons: "extends", "context block", "history cut",
... -, whether it has a ``context`` element, whether the server gave back more than the beginning they share - a state
of its RAM prompt cache -, whether the other side sent the one before and how that one stood); per pass and side (the
page on show's, the backlog's) the requests computed in full and why, those given back, and the ms and answer tokens a
second with a request of the other side in the server - the window's worker sends the two sides' requests one after the
other, so that is a request given up which the server still computes (estimated) - and alone (`request_kinds`), and
the pass's ms a computed prompt token. A turn is D1 where its first request
was computed in full (less than D1_SHARE of its prompt from the cache) and D2 where it waited more than D2_MS before the
server's own work on it, with the labels of that request and of the backlog's request in flight.

--warm-cut (``warm_cut``, the app's setting: "on", the default, as the app runs; "off"; "behind": "on" with the page
job's own warming left out, `page_warm_left_out`; "both": off then on, the read ahead on - --read-ahead off for the
other order -, a plain and a turns pass each, the plain passes compared as off and on are; "all": off, behind and on,
behind's turns pass alone - a plain pass has no page job, behind is on there) measures the app's handling of the cut
of the earlier pairs (`translate.base.GrowingContext`: past 60 pairs, the newest 20 kept, about once in 50 requests,
after which everything past the premises is computed again): with "on" the beginning the next request will start from
is computed as soon as a cut is pending - by the translation of the backlog's whose pairs left it pending, as it ends
(`backlog._CutWarming`), else by the backlog's next step, as a step of its own (`backlog.Backlog._warm`,
`Pipeline.warm_cut`), and by a page job that finds it pending, while its page is read (`Pipeline.warm_for_page`) -,
and the backlog's requests whose beginning the server does not hold have it computed in steps first
(`backlog.stepped_behind`, `PlamoTranslator.stepped`), a turn waiting for one step. The tool changes nothing of it but
what "behind" leaves out: the passes run the app's own code with the setting given. Only with the model on the GPU, as
the app; --warm-anywhere has the passes take the model as wholly on the GPU wherever it runs and lifts the warming's
end after a step slower than `plamo.WARM_STEP_MOST_S` (the tool's alone, put back after each pass), for the
measurement on the processor (--processor-only) the app's rule waits for. With --canned the canned engine is taken as on
the GPU (it serves no model of its own), so that it warms.

Each pass says how many cuts it made and its warming steps: how many and by what ("cut", the backlog's warming of a cut,
as a translation ended or as a step of its own; "stepped", before a request of the backlog's; "page", a page job's own;
"window", the window's own warming, which the tool's window never starts), their tokens and ms, their seconds in all,
and the requests stepped first (sent after the steps, or given up between them by a turn); and a table of the passes:
the backlog's span, the turns' first line and stop (median/p90/max), the D1 and D2 turns, the warming steps and their
seconds (`warm_table`). Each cut is followed as it becomes pending and is taken (`CutWatch`: by what, the steps its
warming sends), and each turn that met one says so on its row - "[cut pending since N ms (by), warming begun yes/no,
steps done k of n, the page's own m]", or "cut made pending N ms after the turn" where the turn's own stop kept the
lines a translation had answered (`cut_at_turn`). A warming step's beginning is computed in other batches than the
request's own would be: the answers differ a little from "off"'s all the same (23 of 292 lines on 2026-12-03, one
request apart by "engine" - the very prompt and seed, another answer - and every later one by "prompt", that answer
being one of its earlier pairs: docs/DEVELOPMENT.md; the same effect as the window's warming's,
docs/OFFLINE_VERIFICATION.md, 2026-11-20); the comparison says why each request is apart.

--try NAME[:FLAGS] (repeatable) runs the experiments' arms beside a base arm (today's launch), a plain and a turns pass
each, the read ahead on (--read-ahead off for the other order), each arm's plain pass compared with the base's as off
and on are (IDENTICAL, or the requests apart and why). Each changes the engine's launch of its own passes and nothing
else, never the app's (`arm_applied`); its flags are the pinned build's (its --help), checked against
`llama_server.NEVER_PASSED`:

* E1 - two slots: ``-np 2``, ``-c`` doubled so that each slot keeps today's context, ``--no-kv-unified``; the page on
  show's requests pinned to slot 0 and the backlog's to slot 1 (``id_slot`` in the request's body, the tool's alone;
  the slot the server says it used is kept: ``pinned_elsewhere``): each side's next request finds its own last one
  in its slot after the other side's (D1), and a page's request is computed beside a given-up one of the backlog's
  instead of after it (D2). Optional: ``--no-cache-idle-slots`` (the build saves idle slots to the RAM prompt cache on
  a new task, and clears them with a unified KV cache).
* E2 - the server's batch sizes: ``-b N`` (``--batch-size``, logical, default 2048) and/or ``-ub N``
  (``--ubatch-size``, physical, default 512): whether a given-up prompt ends sooner (D2).
* E3 - the RAM prompt cache and how a prompt finds a state: ``--cache-ram N`` (MiB; today 256),
  ``-sps X`` (``--slot-prompt-similarity``, default 0.10), ``--cache-reuse N`` (KV shifting, default 0),
  ``--no-cache-idle-slots``: whether the page's earlier state comes back (D1).

E1 to E3 were measured on 2026-12-03 and none was taken (docs/DEVELOPMENT.md): the slow first requests are the cuts
of the earlier pairs, after which everything past the premises is computed again, about once in 50 requests. The two
arms of the replay's own on the cut that were taken (E4a, the beginning after a cut warmed as soon as it is known; E4b,
a backlog request's beginning computed in steps first) are the app's behaviour since (``warm_cut``, above). One more
arm changes the replay's own work, not the engine's launch, and nothing of the app (`replay_experiment`), measured and
not taken (it changes what the model is given):

* E4c - ``--cut-to N``: the pairs cut back to the newest N at a cut instead of 20 - with N under 20 more of them go
  at once: a cut every 61 - N pairs instead of every 41, each computing fewer pairs again, the requests after it
  given fewer earlier pairs; this changes the prompts, and so the answers: the lines apart are counted as for any
  arm.

--processor-only runs the translator on the processor as ``translator_device = "cpu"`` launches it (``-ngl 0``, no
device) and the readers on the processor (--ocr-runs-on cpu), with 8 pages fed, 8 for the turns and a turn every 15 s
by default (about five times slower), the read ahead off and on as ever - but "on" reads ahead only with the
translator on the GPU, as the app does since 2026-12-03 (`backlog.Backlog._reads_ahead`), so that there it reads after
the translation; --read-ahead-anywhere has the setting alone decide, as before that rule (the measurement behind it).

    python tools/behind_replay.py --engine
    python tools/behind_replay.py --engine --control
    python tools/behind_replay.py --engine --control --server kept
    python tools/behind_replay.py --engine --pages 60 --turn-every 6 --out C:/Temp/behind.json
    python tools/behind_replay.py --engine --try E1 --try "E2:-ub 128" --try "E3:--cache-ram 1024" --out C:/Temp/e.json
    python tools/behind_replay.py --engine --try "E4c:--cut-to 10" --out C:/Temp/e4c.json
    python tools/behind_replay.py --engine --warm-cut both --out C:/Temp/wc.json
    python tools/behind_replay.py --engine --warm-cut all --out C:/Temp/wc-all.json
    python tools/behind_replay.py --engine --processor-only --warm-cut both --warm-anywhere --out C:/Temp/wc-cpu.json
    python tools/behind_replay.py --engine --processor-only --out C:/Temp/cpu.json
    python tools/behind_replay.py --engine --read-ahead on --turn-every 0 --series NAME
    python tools/behind_replay.py --canned 300 --pages 3 --ocr-runs-on cpu --turn-every 4 --turn-pages 1
    python tools/behind_replay.py --canned 300 --pages 3 --ocr-runs-on cpu --turn-every 4 --turn-pages 1 --warm-cut both

NUMBERS ONLY: no reading, no translation, no page's name is printed or in the report (--out) - of a prompt and an
answer only a digest; the translations are compared in memory. The program's log, each pass's analysis log (numbers)
and its cache (the sample pages' translations, as the program stores them) go to the tool's state folder (made in the
computer's temporary folder unless --state), deleted at the end unless --keep-state. Not started while another
TASlation runs on this computer (exit code 3; --beside-a-running-one starts it all the same).

How to read it: the table's row a pass - "span s" the backlog's time from its first step's start to its last step's
end; "read", "ahead", "transl" the medians (ms) of a read from the frame, a read done ahead, a translation's own time;
"kept" the reads ahead taken up; "req beside/alone" the median ms of a request while a read ahead ran and else; "first
line ms" and "page ms" the turns' median/p90/max; "waits ms" the turns' waits for the step under way; "torch" and
"card" the peaks (MiB). Then whether the plain passes stored the very same translations (off and on; the control's two;
with --warm-cut both "warm off/on"; with --try each arm's against the base's: "base/E1" ...), with the requests apart
and why, by cause; then each pass's requests by side (computed in full and why, given back, after the other side's,
beside the other side and alone) and its cuts and warming steps; the table of the warming (`warm_table`); then for
each turns pass the medians of a turn's parts, the D1 and D2 turns with their labels (D1: by what the cut it met was
left pending, at how many its warming had begun) and its five slowest turns ("[D1]", "[D2]"), each with the cut it met:
"[cut pending since N ms (by), warming begun yes/no, steps done k of n, the page's own m]" - by "page" (a page job's
pairs), "translation" (a translation of the backlog's that ran to its end) or "stopped" (one a turn or a job stopped,
the lines answered by then kept); n the steps a warming of it sends from what the server held, m the page job's own
steps while its page was read - or "[cut made pending N ms after the turn (stopped), ...]": the turn's own stop.
The JSON (--out) has every number, every turn, every request apart, each arm's flags, and each pass's summary of its
"behind" lines (`analysis.behind_lines`); --keep-state keeps each pass's engine log (counts, no text) in its folder.
"""

from __future__ import annotations

import argparse
import contextlib
import dataclasses
import functools
import hashlib
import json
import logging
import os
import queue
import shlex
import shutil
import statistics
import sys
import tempfile
import threading
import time
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, Iterator, Sequence

ROOT = Path(__file__).resolve().parent.parent
TOOLS = Path(__file__).resolve().parent
for _p in (ROOT, TOOLS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

REAL_STATES = (".taslation", ".selftrans", ".cleantrans")  # the program's own state folders: never the tool's
HWND = 1  # (the viewer window the frames are taken from: one, never a real window)
MODES = ("off", "on")
SETTLED_S = 0.5  # the backlog idle this long (nothing queued, nothing at work): the pass is over
NVML_EVERY_S = 0.2
WARM_LINE = "こんにちは"  # (each pass's first request, before its log: the model loaded, the server's slot alike)
SLOWEST = 5  # the turns printed with their parts
ROWS_PRINTED = 20  # the requests apart printed (all of them in the JSON)
D1_SHARE = 0.2  # a request the server took less than this share of its prompt for from its cache: computed in full
D2_MS = 300.0  # a page's first request that waited longer than this before the server's own work on it (D2)
RESTORED_MARGIN = 32  # tokens the server took from its cache beyond the beginning shared with the slot's last request
PROCESSOR_DEFAULTS = {"pages": 8, "turn_pages": 8, "turn_every": 15.0}  # --processor-only (about five times slower)
GPU_DEFAULTS = {"pages": 40, "turn_pages": 40, "turn_every": 6.0}
SLOT_OF = {"page": 0, "behind": 1}  # E1: the slot each side's requests are pinned to (``id_slot``)
# The experiments (--try NAME[:FLAGS]): each changes the engine's launch of its passes alone, never the app's. Their
# flags, with how many values each takes, from the pinned build's --help (2026-12-03); none of them fetches, serves or
# writes a file (`llama_server.NEVER_PASSED`, refused all the same: `arm_args`). E1: two slots (``-np 2``, the context
# doubled so that each keeps today's, the KV cache not unified, each side's requests pinned to its slot), its flags
# optional; E2: the server's batch sizes; E3: its RAM prompt cache and how a prompt finds a slot or a saved state.
# Measured on 2026-12-03 and not taken (docs/DEVELOPMENT.md): kept to say so. E4c changes the replay's own work, not
# the engine's launch (`REPLAY_EXPERIMENTS`): the pairs cut back to another number at a cut (`replay_experiment`). E4a
# and E4b of that day are the app's ``warm_cut`` since (--warm-cut).
EXPERIMENTS: dict[str, dict[str, int]] = {
    "E1": {"--cache-idle-slots": 0, "--no-cache-idle-slots": 0},
    "E2": {"--batch-size": 1, "--ubatch-size": 1},
    "E3": {"--cache-ram": 1, "--slot-prompt-similarity": 1, "--cache-reuse": 1, "--cache-idle-slots": 0,
           "--no-cache-idle-slots": 0},
    "E4c": {"--cut-to": 1},
}
REPLAY_EXPERIMENTS = frozenset({"E4c"})  # (no flag of theirs reaches the engine)
NEEDS_FLAG = frozenset({"E2", "E3", "E4c"})
SPELLINGS = {"-b": "--batch-size", "-ub": "--ubatch-size", "-cram": "--cache-ram", "-sps": "--slot-prompt-similarity"}
FLOAT_VALUES = {"--slot-prompt-similarity"}  # (the others take whole numbers)
LEAST = {"--batch-size": 1, "--ubatch-size": 1, "--cut-to": 1}  # (the others take 0 or more)
MOST = {"--cut-to": 60}  # (`translate.base.CONTEXT_GROWS_TO`: the pairs a request is given at the most)
# --warm-cut both and all: the passes' ``warm_cut``, in this order ("behind": "on" without the page job's own warming)
WARMS = {"both": ("off", "on"), "all": ("off", "behind", "on")}


# ------------------------------------------------------------------ numbers
def spread(values: Sequence[float]) -> dict[str, Any]:
    """n, median, p90 (the nearest rank) and max of *values* (ms or s as given; rounded to 0.1)."""
    got = sorted(float(v) for v in values)
    if not got:
        return {"n": 0}
    p90 = got[min(len(got) - 1, int(round(0.9 * (len(got) - 1))))]
    return {"n": len(got), "median": round(statistics.median(got), 1), "p90": round(p90, 1), "max": round(got[-1], 1)}


def _num(value: Any) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def step_numbers(lines: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """The backlog's steps of one pass, from its analysis lines (``"type": "behind"``): the span from the first step's
    start to the last step's end (s), each kind's ms (a read from the frame; a read done ahead - its own line -; a
    translation's own stage, without the wait for a read ahead and its taking up), what came of the reads ahead
    (``ahead_read`` on the translation they ran beside), the translations that found their page read, and the pages
    finished (by a step's own work, ``page_done``, or as a read ahead was taken up, ``ahead_page_done``)."""
    steps = [ln for ln in lines if ln.get("type") == "behind"]
    starts = [_num(ln.get("t")) for ln in steps]
    ends = [_num(ln.get("end")) for ln in steps]
    span = ((max(e for e in ends if e is not None) - min(s for s in starts if s is not None)) / 1000.0
            if any(s is not None for s in starts) and any(e is not None for e in ends) else None)
    reads = [ln for ln in steps if ln.get("step") == "read" and ln.get("did") == "read"]
    plain = [_num(ln.get("ms")) for ln in reads if not ln.get("ahead")]
    ahead = [_num(ln.get("ms")) for ln in reads if ln.get("ahead")]
    translations = [ln for ln in steps if ln.get("step") == "translate" and ln.get("did") == "translate"]
    own = [_num((ln.get("stages") or {}).get("translate")) for ln in translations]
    fates: dict[str, int] = {}
    for ln in steps:
        if ln.get("ahead_read"):
            fates[str(ln["ahead_read"])] = fates.get(str(ln["ahead_read"]), 0) + 1
    return {"span_s": round(span, 2) if span is not None else None,
            "read_ms": spread([v for v in plain if v is not None]),
            "read_ahead_ms": spread([v for v in ahead if v is not None]),
            "translate_ms": spread([v for v in own if v is not None]),
            "reads_ahead": fates,
            "found_read": sum(1 for ln in steps if ln.get("read_ahead")),
            "ahead_wait_s": round(sum(v for ln in steps if (v := _num(ln.get("ahead_wait_ms"))) is not None) / 1000, 2),
            "ahead_taken_s": round(sum(v for ln in steps if (v := _num(ln.get("ahead_taken_ms"))) is not None) / 1000,
                                   2),
            "pages_done": (sum(1 for ln in steps if ln.get("page_done"))
                           + sum(1 for ln in steps if ln.get("ahead_page_done"))),
            "stopped": sum(1 for ln in steps if ln.get("did") == "stopped")}


def request_numbers(lines: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """The translator's requests of the backlog's translations (each translation line's ``requests``: [start ms from
    the line's start, ms]) that began while a read ahead ran (between an ``ahead`` line's start and end) and the others:
    their ms (median, p90, max) and lines a second (one line a request: 1000 / the mean ms)."""
    steps = [ln for ln in lines if ln.get("type") == "behind"]
    spans = [(float(ln["t"]), float(ln["t"]) + float(ln.get("ms") or 0.0)) for ln in steps
             if ln.get("ahead") and _num(ln.get("t")) is not None]
    beside: list[float] = []
    alone: list[float] = []
    for ln in steps:
        if ln.get("step") != "translate" or _num(ln.get("t")) is None:
            continue
        for item in ln.get("requests") or []:
            if not isinstance(item, list) or len(item) != 2:
                continue
            at = float(ln["t"]) + float(item[0])
            (beside if any(a <= at <= b for a, b in spans) else alone).append(float(item[1]))

    def rate(ms: list[float]) -> float | None:
        return round(1000.0 * len(ms) / sum(ms), 2) if ms and sum(ms) > 0 else None

    return {"beside_read_ms": spread(beside), "alone_ms": spread(alone),
            "lines_per_s_beside_read": rate(beside), "lines_per_s_alone": rate(alone)}


# ------------------------------------------------------------------ the experiments' arms
@dataclasses.dataclass(frozen=True)
class Arm:
    """An arm of --try: its *label* (as given), the experiment's *name* (`EXPERIMENTS`), the engine's *flags* it sets
    (each in its long spelling, its value after it) and its *slots* (2 for E1)."""

    label: str
    name: str
    flags: tuple[str, ...] = ()
    slots: int = 1


def parse_arm(spec: str) -> Arm:
    """``NAME[:FLAGS]`` as --try takes it ("E1", "E2:-ub 128", "E3:--cache-ram 1024 -sps 0.5", "E4c:--cut-to 10"):
    the experiment and its flags, each one of the experiment's own (`EXPERIMENTS`, short spellings taken:
    `SPELLINGS`) with a number where it takes a value. ValueError for anything else - another experiment, a flag of
    another one or none of them, a missing or wrong value, E2, E3 and E4c without a flag."""
    name, _, rest = spec.partition(":")
    name = name.strip()
    name = {n.upper(): n for n in EXPERIMENTS}.get(name.upper(), name)
    if name not in EXPERIMENTS:
        raise ValueError(f"--try {spec!r}: the experiments are {', '.join(EXPERIMENTS)}")
    allowed = EXPERIMENTS[name]
    words = shlex.split(rest)
    flags: list[str] = []
    i = 0
    while i < len(words):
        flag = SPELLINGS.get(words[i], words[i])
        if flag not in allowed:
            raise ValueError(f"--try {spec!r}: {words[i]} is not one of {name}'s flags ({', '.join(allowed)})")
        if flag in flags:
            raise ValueError(f"--try {spec!r}: {flag} twice")
        flags.append(flag)
        if allowed[flag]:
            if i + 1 >= len(words):
                raise ValueError(f"--try {spec!r}: {flag} takes a value")
            value = words[i + 1]
            try:
                number = float(value) if flag in FLOAT_VALUES else int(value)
            except ValueError:
                raise ValueError(f"--try {spec!r}: {flag} {value!r} is not a number") from None
            if number < LEAST.get(flag, 0):
                raise ValueError(f"--try {spec!r}: {flag} takes {LEAST.get(flag, 0)} or more")
            if flag in MOST and number > MOST[flag]:
                raise ValueError(f"--try {spec!r}: {flag} takes {MOST[flag]} at the most")
            flags.append(str(number))
            i += 2
        else:
            i += 1
    if "--cache-idle-slots" in flags and "--no-cache-idle-slots" in flags:
        raise ValueError(f"--try {spec!r}: --cache-idle-slots or --no-cache-idle-slots, not both")
    if name in NEEDS_FLAG and not flags:
        raise ValueError(f"--try {spec!r}: {name} needs one of its flags ({', '.join(allowed)})")
    return Arm(spec.strip(), name, tuple(flags), 2 if name == "E1" else 1)


def arm_args(args: Sequence[str], arm: Arm | None) -> list[str]:
    """The engine's command line *args* (`llama_server.Launch.args`'s) as *arm* changes it: E1 two slots (``-np 2``)
    with the context doubled (``-c``: each slot keeps today's) and the KV cache not unified (``--no-kv-unified``, the
    build's default for a number of slots given; said so that its idle slots are never cleared - the help's
    ``--cache-idle-slots``); a flag the launch has already (``--cache-ram``) given the arm's value, the others added.
    Refuses (ValueError) a command line that would hold a flag of `llama_server.NEVER_PASSED` or a ``--...-default``
    preset. The replay's own experiments (`REPLAY_EXPERIMENTS`) leave it as it is."""
    from taslation import llama_server

    out = list(args)
    if arm is None or arm.name in REPLAY_EXPERIMENTS:
        return out
    if arm.slots > 1:
        for flag, value in ((llama_server.FLAGS["parallel"], str(arm.slots)), (llama_server.FLAGS["ctx"], None)):
            at = out.index(flag)
            out[at + 1] = value if value is not None else str(int(out[at + 1]) * arm.slots)
        out.append("--no-kv-unified")
    i = 0
    flags = list(arm.flags)
    while i < len(flags):
        flag = flags[i]
        takes = EXPERIMENTS[arm.name].get(flag, 0)
        value = flags[i + 1] if takes else None
        if flag in out and value is not None:
            out[out.index(flag) + 1] = value
        elif flag not in out:
            out += [flag] + ([value] if value is not None else [])
        i += 2 if takes else 1
    for arg in out[1:]:
        if arg in llama_server.NEVER_PASSED or (arg.startswith("--") and arg.endswith("-default")):
            raise ValueError(f"never passed to the engine: {arg}")
    return out


_REQ = threading.local()  # (the request under way on this thread: ``who`` asks it - `Recorder` -, ``slot`` it got)
_PIN = {"on": False}  # (E1: each side's requests pinned to its slot, `SLOT_OF`)


@contextlib.contextmanager
def arm_applied(arm: Arm | None) -> Iterator[None]:
    """For the passes of *arm*: the engine started with its command line (`arm_args` over `Launch.args`), E1's
    requests pinned to their side's slot (``id_slot`` in `llama_http.completion_body`'s body); always, the slot the
    server says it used kept for the request's record (``id_slot`` of its last object, `llama_http.completion_answer`).
    Put back as it was afterwards. The tool's alone: the app's client and launch are never changed."""
    from taslation import llama_server
    from taslation.translate import llama_http

    real_args, real_body, real_answer = llama_server.Launch.args, llama_http.completion_body, \
        llama_http.completion_answer

    def args(self: Any, exe: Any) -> list[str]:
        return arm_args(real_args(self, exe), arm)

    def body(*a: Any, **k: Any) -> dict[str, Any]:
        out = real_body(*a, **k)
        slot = SLOT_OF.get(getattr(_REQ, "who", None) or "") if _PIN["on"] else None
        if slot is not None:
            out["id_slot"] = slot
        return out

    def answer(obj: Any, *a: Any, **k: Any) -> Any:
        _REQ.slot = obj.get("id_slot") if isinstance(obj, dict) else None
        return real_answer(obj, *a, **k)

    if arm is not None and arm.name not in REPLAY_EXPERIMENTS:
        llama_server.Launch.args = args  # type: ignore[method-assign]
    llama_http.completion_body, llama_http.completion_answer = body, answer
    _PIN["on"] = arm is not None and arm.slots > 1
    try:
        yield
    finally:
        _PIN["on"] = False
        llama_server.Launch.args = real_args  # type: ignore[method-assign]
        llama_http.completion_body, llama_http.completion_answer = real_body, real_answer


# ------------------------------------------------------------------ what was asked and answered
def digest(value: Any) -> str:
    """A short digest of a prompt or an answer (text, or messages as JSON): equal or not, nothing of it readable."""
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


class Recorder:
    """The translator's calls and its server's requests kept in memory, never written as they are: each
    `translate_page` call's lines, the pairs before them and the answers (wrapped with its own signature, which the
    sequence looks at: `functools.wraps`), and each request to the server (the translator's own client,
    `llama_http.Client.complete`, or ``chat`` for a chat model): its number, who asked (*where*: the backlog's step and
    the fed page it works on, or a page on show and its turn), the call it belongs to, its prompt's digest and length,
    its seed and cap, its start and end (`time.perf_counter`), how it ended, the answer's digest, the prompt's tokens
    the server took from its cache (``cache_n``) and computed (``prompt_n``) and its own ms (``prompt_ms``,
    ``predicted_ms``); the slot it was pinned to (``pinned``, E1) and the one the server says it used (``slot``); and
    labels of its prompt against the last one sent to that slot (`classify`). The prompts and answers themselves are
    held in memory only, the last of each slot. A warming step (`llama_http.Client.warm`: `PlamoTranslator._warm_step`,
    ``warm_cut``) is kept apart (``warms``: who, by what - `warm_by`: "cut", the backlog's warming of a cut; "stepped",
    before a request of the backlog's; "page", a page job's own; "window", the window's own warming -, its start and
    end, the tokens the server computed and took from its cache, its ms) and is the last request of its slot from then
    on (the next one is labelled against it), never one of ``requests``."""

    def __init__(self, translator: Any, where: Callable[[], dict[str, Any]]) -> None:
        self.calls: dict[int, tuple[tuple[str, ...], tuple[tuple[str, str], ...], tuple[str, ...] | None]] = {}
        self.requests: list[dict[str, Any]] = []
        self.warms: list[dict[str, Any]] = []
        self._where = where
        self._lock = threading.Lock()
        self._now = threading.local()  # (``call``: the call under way on this thread)
        self._n = 0
        self._last: dict[Any, dict[str, Any]] = {}  # slot -> the last request sent there (prompt, answer: memory only)
        real = translator.translate_page

        @functools.wraps(real)
        def translate_page(*args: Any, **kwargs: Any) -> Any:
            texts = tuple(args[0] if args else kwargs.get("texts", ()))
            context = args[1] if len(args) > 1 else kwargs.get("context", ())
            pairs = tuple((str(a), str(b)) for a, b in list(context or ()))
            with self._lock:
                index, self._n = self._n, self._n + 1
            before, self._now.call = getattr(self._now, "call", None), index
            try:
                out = real(*args, **kwargs)
            except BaseException:
                self.calls[index] = (texts, pairs, None)
                raise
            finally:
                self._now.call = before
            self.calls[index] = (texts, pairs, tuple(str(x) for x in (out or ())))
            return out

        translator.translate_page = translate_page
        client = getattr(translator, "client", None)
        for name in ("complete", "chat"):
            method = getattr(client, name, None)
            if method is not None:
                setattr(client, name, self._request(method, name))
        method = getattr(client, "warm", None)
        if method is not None:
            client.warm = self._warm(method)

    def _warm(self, real: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(real)
        def warm(prompt: Any, *args: Any, **kwargs: Any) -> Any:
            rec: dict[str, Any] = {"kind": "warm", **self._where(), "t0": time.perf_counter(), "outcome": "answer",
                                   "prompt_chars": len(prompt) if isinstance(prompt, str) else None}
            rec["by"] = warm_by(threading.current_thread().name, rec.get("doing"))
            rec["pinned"] = SLOT_OF.get(rec.get("who") or "") if _PIN["on"] else None
            with self._lock:
                rec["i"] = len(self.warms)
                self.warms.append(rec)
                if isinstance(prompt, str):  # (what its slot holds from now on: the prompt, its one token left out)
                    self._last[rec["pinned"]] = {"prompt": prompt, "answer": "", "who": "warm", "rec": rec}
            before, _REQ.who, _REQ.slot = getattr(_REQ, "who", None), rec.get("who"), None
            try:
                answer = real(prompt, *args, **kwargs)
            except BaseException as e:
                rec["outcome"] = type(e).__name__
                raise
            finally:
                rec["t1"] = time.perf_counter()
                rec["slot"] = getattr(_REQ, "slot", None)
                _REQ.who = before
            timings = dict(getattr(answer, "timings", None) or {})
            rec.update(cache_n=getattr(answer, "cached", None), prompt_n=getattr(answer, "computed", None),
                       prompt_ms=_num(timings.get("prompt_ms")), predicted_ms=_num(timings.get("predicted_ms")))
            return answer

        return warm

    def _request(self, real: Callable[..., Any], name: str) -> Callable[..., Any]:
        @functools.wraps(real)
        def request(prompt: Any, *args: Any, **kwargs: Any) -> Any:
            rec: dict[str, Any] = {"kind": name, **self._where(), "call": getattr(self._now, "call", None),
                                   "prompt": digest(prompt), "prompt_chars": len(prompt) if isinstance(prompt, str)
                                   else None, "seed": kwargs.get("seed"), "max_tokens": kwargs.get("max_tokens"),
                                   "t0": time.perf_counter(), "outcome": "answer"}
            rec["pinned"] = SLOT_OF.get(rec.get("who") or "") if _PIN["on"] else None
            with self._lock:
                rec["i"] = len(self.requests)
                self.requests.append(rec)
                held = self._sent(rec, prompt)  # (in the order sent: what the slot holds as it comes)
            before, _REQ.who, _REQ.slot = getattr(_REQ, "who", None), rec.get("who"), None
            try:
                answer = real(prompt, *args, **kwargs)
            except BaseException as e:
                rec["outcome"] = "cancelled" if type(e).__name__ == "Cancelled" else type(e).__name__
                raise
            finally:
                rec["t1"] = time.perf_counter()
                rec["slot"] = getattr(_REQ, "slot", None)
                _REQ.who = before
            timings = dict(getattr(answer, "timings", None) or {})
            cached = getattr(answer, "cached", None)
            computed = getattr(answer, "computed", None)
            text = getattr(answer, "text", "")
            if held is not None:
                held["answer"] = text if isinstance(text, str) else ""
            rec.update(answer=digest(text), cache_n=cached, prompt_n=computed,
                       prompt_tokens=(int(cached or 0) + int(computed)) if computed is not None else None,
                       prompt_ms=_num(timings.get("prompt_ms")), predicted_ms=_num(timings.get("predicted_ms")),
                       predicted_n=timings.get("predicted_n"))
            if cached is not None and rec.get("common_tokens") is not None:
                rec["restored"] = int(cached) > int(rec["common_tokens"]) + RESTORED_MARGIN
            return answer

        return request

    def _sent(self, rec: dict[str, Any], prompt: Any) -> dict[str, Any] | None:
        """(under the lock, as *rec* is sent) Its labels against the last request sent to its slot (`classify`); that
        last request is now this one (its answer filled in when it comes). None for a prompt that is not one text."""
        if not isinstance(prompt, str):
            return None
        key = rec.get("pinned")
        prev = self._last.get(key)
        try:
            rec.update(classify(prompt, prev, rec.get("who")))
        except Exception:  # noqa: BLE001 - a prompt not of PLaMo's shape: no labels, the request as ever
            rec["parts"] = "unknown"
        held = {"prompt": prompt, "answer": "", "who": rec.get("who"), "rec": rec}
        self._last[key] = held
        return held

    def call_list(self) -> list[tuple[Any, ...]]:
        return [self.calls[i] for i in sorted(self.calls)]


def warm_by(thread: str, doing: Any) -> str:
    """Whose a warming step is: "window" on the window's own warming thread (`Pipeline.warm_soon`), "page" on a page
    job's own (`Pipeline.warm_for_page`), "cut" on the thread of a cut's warming as a translation ends
    (`backlog._CutWarming`) or in the backlog's step of its own (`backlog.Backlog._warm`: `Backlog.doing` "warm"), else
    "stepped" (before a request of the backlog's: `PlamoTranslator.stepped`)."""
    if thread == "taslation-warm":
        return "window"
    if thread == "taslation-warm-page":
        return "page"
    return "cut" if thread == "taslation-warm-cut" or doing == "warm" else "stepped"


class CutWatch:
    """The cuts of a pass's earlier pairs as they become pending and are taken (`translate.base.GrowingContext`: the
    pass's pipeline's ``_grown``, its ``append`` and ``take`` wrapped on that instance alone - the app's code
    unchanged): when the pairs added made a cut pending (`Pipeline.cut_pending`; ``pending_at``,
    `time.perf_counter`), who added them (``by``: "page", a page job's; "stopped", a translation of the backlog's
    stopped by a turn or a job, the lines answered by then kept as earlier pairs; "translation", one that ran to its
    end), how many steps a warming of the beginning it leaves sends from what the server holds (``steps_of``:
    `plamo.warm_steps` as `PlamoTranslator.warm_prefix` reckons them - none where the server holds all but
    `plamo.WARM_LEAST` tokens of it -, after the last pair added; None for a translator that is not PLaMo), and when and
    by whom it was taken (``taken_at``, ``taken_by``: the request's side). *who*: the pass's `where`."""

    def __init__(self, pipeline: Any, who: Callable[[], dict[str, Any]]) -> None:
        self.pipeline, self._who = pipeline, who
        self.events: list[dict[str, Any]] = []
        self._open: dict[str, Any] | None = None
        grown = getattr(pipeline, "_grown", None)
        if grown is None or not callable(getattr(grown, "take", None)):
            return
        real_append, real_take = grown.append, grown.take

        def append(pair: Any) -> None:
            real_append(pair)
            self._added()

        def take(fits: Any = None) -> Any:
            before = grown.cuts
            out = real_take(fits)
            if grown.cuts != before:
                self._taken()
            return out

        grown.append, grown.take = append, take

    def _added(self) -> None:
        try:
            pending = bool(self.pipeline.cut_pending())
        except Exception:  # noqa: BLE001 - not known: nothing noted
            return
        if not pending:
            return
        if self._open is None:
            behind = getattr(self.pipeline, "behind_stop", None)
            by = ("page" if self._who().get("who") == "page"
                  else "stopped" if behind is not None and behind.is_set() else "translation")
            self._open = {"pending_at": time.perf_counter(), "by": by}
            self.events.append(self._open)
        self._open["steps_of"] = self._steps_of()

    def _steps_of(self) -> int | None:
        try:
            from taslation.translate import plamo as pl
            from taslation.translate.base import context_fits

            p, tr = self.pipeline, self.pipeline.translator
            notes = p.premises()
            pairs = p._grown.peek(context_fits(tr, notes))
            ends = pl.pfml_ends(tr.target_code, tr._context(str(notes)),
                                pl.earlier_pairs(list(pairs)[-tr.history_pairs:]))
            held = tr.held_of(ends[-1])
            if pl.tokens_about(ends[-1][held:]) < pl.WARM_LEAST:
                return 0  # (all but a little held: `_warm_through` sends none)
            return len(pl.warm_steps(ends, held))
        except Exception:  # noqa: BLE001 - a translator not PLaMo's: not reckoned
            return None

    def _taken(self) -> None:
        if self._open is not None:
            self._open.update(taken_at=time.perf_counter(), taken_by=self._who().get("who"))
            self._open = None


def cut_at_turn(cuts: Sequence[dict[str, Any]], warms: Sequence[dict[str, Any]], turned: float,
                until: float | None) -> dict[str, Any] | None:
    """The cut of the earlier pairs a turn at *turned* met (*cuts*: `CutWatch.events`): pending at the turn
    (``pending_ms``: since when, ms before the turn), or made pending after it, before the page's first request (or its
    end: *until*), by the turn's own stop (``by`` "stopped": the lines a translation had answered kept as earlier
    pairs; ``pending_ms`` then below 0); by what (``by``); whether a warming of it had begun by the turn
    (``warm_begun``: a warming step of the backlog's or the window's - *warms*, `Recorder.warms` - sent after it became
    pending), its steps answered by then (``steps_done``) and one in the server at the turn (``step_in_server``), the
    steps a warming of it sends in all (``steps_of``, reckoned from what the server held as its last pair was added),
    and the page job's own steps while its page was read (``page_steps``: `Pipeline.warm_for_page`). None: no cut
    then."""
    found = None
    for e in cuts:
        at, taken = e.get("pending_at"), e.get("taken_at")
        if at is None:
            continue
        if at <= turned and (taken is None or taken >= turned):
            found = e
            break
        if e.get("by") == "stopped" and until is not None and turned < at <= until:
            found = e
            break
    if found is None:
        return None
    at = found["pending_at"]
    mine = [w for w in warms if w.get("by") in ("cut", "window") and w["t0"] >= at and w["t0"] < turned]
    done = [w for w in mine if w.get("outcome") == "answer" and w.get("t1", float("inf")) <= turned]
    page = [w for w in warms if w.get("by") == "page" and w["t0"] >= turned and (until is None or w["t0"] <= until)]
    return {"pending_ms": round(1000.0 * (turned - at), 1), "by": found.get("by"), "warm_begun": bool(mine),
            "steps_done": len(done), "step_in_server": any(w.get("t1", float("inf")) > turned for w in mine),
            "steps_of": found.get("steps_of"), "page_steps": len(page)}


def classify(prompt: str, prev: dict[str, Any] | None, who: Any = None) -> dict[str, Any]:
    """Labels of a request's *prompt* (a PLaMo prompt, `plamo.pfml_prompt`), sent by *who*, against *prev*, the last
    request sent to the same slot (its prompt, its answer as far as known, who sent it, its record): where the prompt
    parts from what the slot holds after *prev* (``parts``: tools/prompt_replay.py's `why` - "extends", "context
    block", "history cut", "glossary", "joined run", "line not kept", "answer changed", "pair changed" -, "first" with
    none before), whether it has a ``context`` element (``context``), the tokens of the beginning they share
    (``common_tokens``, reckoned as the translator reckons them, `plamo.tokens_about`: high) and of the whole prompt
    (``prompt_est``), whether *prev* was the other side's (``switched``) or a warming step (``after_warm``) and how it
    stood as this one was sent (``prev_outcome``: "answer", "cancelled", another ending, or "running" - this one then
    waits for it with one slot). Labels and counts only."""
    import prompt_replay as pr

    from taslation.translate import plamo as pl

    shape = pr.shape_of(prompt)
    out: dict[str, Any] = {"context": bool(shape.context), "prompt_est": pl.tokens_about(prompt)}
    if prev is None:
        return {**out, "parts": "first", "common_tokens": 0, "switched": False, "after_warm": False,
                "prev_outcome": None}
    before = pr.Asked("main", pr.shape_of(prev["prompt"]), prev.get("answer") or "", None, {})
    parts, _detail = pr.why(pr.Asked("main", shape, "", None, {}), before)
    shared = pr.common(prompt, before.state)
    rec = prev.get("rec") or {}
    return {**out, "parts": parts, "common_tokens": pl.tokens_about(prompt[:shared]),
            "switched": prev.get("who") not in (who, "warm"), "after_warm": prev.get("who") == "warm",
            "prev_outcome": rec.get("outcome") if "t1" in rec else "running"}


def stored_lines(cache: Any) -> dict[str, list[tuple[Any, str]]]:
    """The cache's page units by fingerprint: each bubble's box and text (in memory only)."""
    return {page.fingerprint: [(tuple(b.box), b.text) for b in page.bubbles] for page in cache.pages}


def compare_requests(a: Sequence[dict[str, Any]], b: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Two runs' requests to the server (`Recorder.requests`, the backlog's alone, in their order) side by side: every
    one apart - its prompt, seed or answer, or one run has none of that number -, each with its number, page and call,
    whether its prompt was the same (and both digests), both seeds, the prompt's tokens the server took from its cache
    and the prompt's length in both, whether the answer was the same, and why it is apart, the first reason found:
    "missing", "prompt" (an input of the request changed), "seed", "cache" (the same prompt and seed continued from
    another part of the server's cache) or "engine" (the same prompt, seed and cache, another answer), counted by that
    cause (``by_why``); and how many of those the same took another part of the cache all the same (``cache_apart``)."""
    rows: list[dict[str, Any]] = []
    cache_apart = 0
    for i in range(max(len(a), len(b))):
        x = a[i] if i < len(a) else None
        y = b[i] if i < len(b) else None
        if x is not None and y is not None and x.get("cache_n") != y.get("cache_n"):
            cache_apart += 1
        if (x is not None and y is not None and x.get("prompt") == y.get("prompt") and x.get("seed") == y.get("seed")
                and x.get("answer") == y.get("answer")):
            continue
        both = [x or {}, y or {}]
        prompt_same = x is not None and y is not None and x.get("prompt") == y.get("prompt")
        why = ("missing" if x is None or y is None else "prompt" if not prompt_same
               else "seed" if x.get("seed") != y.get("seed")
               else "cache" if x.get("cache_n") != y.get("cache_n") else "engine")
        rows.append({"i": i, "page": (x or y or {}).get("page"), "call": (x or y or {}).get("call"), "why": why,
                     "prompt_same": prompt_same, "prompt": [r.get("prompt") for r in both],
                     "seed": [r.get("seed") for r in both], "cache_n": [r.get("cache_n") for r in both],
                     "prompt_tokens": [r.get("prompt_tokens") for r in both],
                     "answer_same": x is not None and y is not None and x.get("answer") == y.get("answer"),
                     "outcome": [r.get("outcome") for r in both]})
    return {"counts": [len(a), len(b)], "apart": len(rows), "cache_apart": cache_apart,
            "by_why": dict(Counter(row["why"] for row in rows)), "first": rows[0] if rows else None, "rows": rows}


def compare(off: dict[str, Any], on: dict[str, Any]) -> dict[str, Any]:
    """Whether two plain passes stored the very same lines (*off*, *on*: ``stored``, ``calls``, ``requests``), line
    by line: the lines, how many differ (another text, a bubble only one has); for the first call apart which of its
    inputs changed ("read": its lines, "context": the pairs before them, "other": neither - the requests say what -,
    "store": the same calls and answers, stored otherwise); and the requests to the server (`compare_requests`)."""
    a, b = off["stored"], on["stored"]
    total = differ = 0
    for fingerprint in sorted(set(a) | set(b)):
        left, right = a.get(fingerprint, []), b.get(fingerprint, [])
        total += max(len(left), len(right))
        differ += sum(1 for x, y in zip(left, right) if x != y) + abs(len(left) - len(right))
    out: dict[str, Any] = {"identical": differ == 0, "lines": total, "differing": differ}
    ca, cb = off.get("calls") or [], on.get("calls") or []
    for i, (x, y) in enumerate(zip(ca, cb)):
        if x == y:
            continue
        out["first_call_apart"] = i
        out["changed"] = "read" if x[0] != y[0] else "context" if x[1] != y[1] else "other"
        break
    else:
        if len(ca) != len(cb):
            out["first_call_apart"] = min(len(ca), len(cb))
            out["changed"] = "read"
        elif differ:
            out["changed"] = "store"
    out["calls"] = [len(ca), len(cb)]
    out["requests"] = compare_requests(off.get("requests") or [], on.get("requests") or [])
    return out


def compare_lines(label: str, same: dict[str, Any]) -> list[str]:
    """The comparison said: IDENTICAL or DIFFER with the lines and the requests apart, the first of them with its
    numbers, then each request apart (ROWS_PRINTED of them)."""
    req = same.get("requests") or {}
    counts = req.get("counts") or [0, 0]
    by_why = req.get("by_why") or {}
    head = (f"translations {label}: {'IDENTICAL' if same['identical'] else 'DIFFER'} ({same['differing']} of "
            f"{same['lines']} lines apart; requests {counts[0]}/{counts[1]}, {req.get('apart', 0)} apart"
            + (" (" + ", ".join(f"{k} {v}" for k, v in sorted(by_why.items(), key=lambda kv: (-kv[1], kv[0]))) + ")"
               if by_why else "")
            + f", {req.get('cache_apart', 0)} of the same ones from another part of the server's cache")
    first = req.get("first")
    if first is not None:
        head += (f"; the first apart #{first['i']} (page {first['page']}, call {first['call']}): {first['why']}"
                 + (f", call's {same['changed']}" if first["why"] == "prompt" and same.get("changed") else ""))
    out = [head + ")"]
    rows = req.get("rows") or []
    if rows:
        out.append(f"  {'#':>5} {'page':>4} {'call':>4} {'why':8} {'prompt':6} {'seed':>15} "
                   f"{'cache / prompt tokens':>25} {'answer':6}")
    for row in rows[:ROWS_PRINTED]:
        seeds = "/".join(str(v) for v in row["seed"])
        cache = " ; ".join(f"{c}/{p}" for c, p in zip(row["cache_n"], row["prompt_tokens"]))
        out.append(f"  {row['i']:5d} {str(row['page']):>4} {str(row['call']):>4} {row['why']:8} "
                   f"{'same' if row['prompt_same'] else 'other':6} {seeds:>15} {cache:>25} "
                   f"{'same' if row['answer_same'] else 'other':6}")
    if len(rows) > ROWS_PRINTED:
        out.append(f"  ... {len(rows) - ROWS_PRINTED} more in the JSON")
    return out


# ------------------------------------------------------------------ a turn's parts
def _ms(a: float | None, b: float | None) -> float | None:
    return round(1000.0 * (b - a), 1) if a is not None and b is not None else None


def turn_parts(shown: Sequence[dict[str, Any]], requests: Sequence[dict[str, Any]],
               lines: Sequence[dict[str, Any]], warms: Sequence[dict[str, Any]] = (),
               cuts: Sequence[dict[str, Any]] = ()) -> list[dict[str, Any]]:
    """Each turn's parts (*shown*: the page jobs' records; *requests*: `Recorder.requests`; *lines*: the pass's
    analysis lines): what it met (``under_way``, `Backlog.doing` then, or "page" - the page job before - or "idle";
    ``ahead``: a read ahead running; ``in_flight``: a request of the backlog's in the server), the step under way's
    line (its step, how it ended, what came of its read ahead and the ms its end waited for that read,
    ``ahead_join_ms``), the ms from the turn to its job's start (``stop_ms``), from there to its first request
    (``read_ms``: its reading), that request's ms (``request_ms``), the server's own ms of it (``server_ms``: prompt and
    answer) and the rest (``queue_ms``: what it waited for - a request given up computed to its end, the connection),
    its tokens from the cache and the prompt's, the ms from the turn to its first line and to its end, and the page
    line's stages. And the labels (`classify`) of that first request (``first_parts``, ``first_context``,
    ``first_restored``: the server took more from its cache than the beginning shared with the slot's last request) and
    of the backlog's request in flight at the turn (``in_flight_parts``, ``in_flight_new``: its tokens past the
    beginning it shared with the slot's last request, reckoned high); ``warm_in_flight``: a warming step (*warms*,
    `Recorder.warms`) in the server at the turn; ``d1``: the first request computed in full (less than `D1_SHARE` of
    its prompt from the cache), ``d2``: it waited more than `D2_MS` before the server's own work on it; ``cut``: the cut
    of the earlier pairs the turn met (*cuts*, `CutWatch.events`: `cut_at_turn` - since when it was pending, by what,
    how far its warming had come), None where none was pending."""
    out: list[dict[str, Any]] = []
    for rec in shown:
        k = rec["turn"]
        mine = sorted((r for r in requests if r.get("who") == "page" and r.get("turn") == k),
                      key=lambda r: r["t0"])
        first = mine[0] if mine else None
        turned, wall = rec["turned"], rec["turned_wall"]
        flying = next((r for r in requests if r.get("who") == "behind"
                       and r["t0"] <= turned <= r.get("t1", float("inf"))), None)
        in_flight = flying is not None
        step = next((ln for ln in lines if ln.get("type") == "behind" and not ln.get("ahead")
                     and (_num(ln.get("t")) or float("inf")) <= wall <= (_num(ln.get("end")) or -1.0)), None)
        page = next((ln for ln in lines if ln.get("type") == "page" and rec.get("started_wall") is not None
                     and rec["started_wall"] - 5 <= (_num(ln.get("t")) or -1.0)
                     <= (rec.get("end_wall") or float("inf"))), None)
        server = None
        if first is not None and (first.get("prompt_ms") is not None or first.get("predicted_ms") is not None):
            server = round((first.get("prompt_ms") or 0.0) + (first.get("predicted_ms") or 0.0), 1)
        request_ms = _ms(first["t0"], first.get("t1")) if first is not None else None
        queue = round(request_ms - server, 1) if request_ms is not None and server is not None else None
        cache_n = first.get("cache_n") if first else None
        tokens = first.get("prompt_tokens") if first else None
        out.append({"turn": k, "under_way": rec.get("under_way"), "ahead": bool(rec.get("ahead")),
                    "in_flight": in_flight,
                    "step": step.get("step") if step else None, "step_did": step.get("did") if step else None,
                    "ahead_read": step.get("ahead_read") if step else None,
                    "ahead_join_ms": step.get("ahead_wait_ms") if step and step.get("ahead_read") else None,
                    "stop_ms": _ms(turned, rec.get("started")),
                    "read_ms": _ms(rec.get("started"), first["t0"]) if first is not None else None,
                    "request_ms": request_ms, "server_ms": server, "queue_ms": queue,
                    "cache_n": cache_n, "prompt_tokens": tokens,
                    "first_line_ms": _ms(turned, rec.get("first")), "page_ms": _ms(turned, rec.get("end")),
                    "cancelled": bool(rec.get("cancelled")),
                    "stages": dict(page.get("stages") or {}) if page else None,
                    "first_parts": first.get("parts") if first else None,
                    "first_context": first.get("context") if first else None,
                    "first_restored": first.get("restored") if first else None,
                    "in_flight_parts": flying.get("parts") if flying else None,
                    "in_flight_new": (int(flying["prompt_est"]) - int(flying.get("common_tokens") or 0))
                    if flying is not None and flying.get("prompt_est") is not None else None,
                    "warm_in_flight": any(w["t0"] <= turned <= w.get("t1", float("inf")) for w in warms),
                    "d1": cache_n is not None and bool(tokens) and cache_n < D1_SHARE * tokens,
                    "d2": queue is not None and queue > D2_MS,
                    "cut": cut_at_turn(cuts, warms, turned, first["t0"] if first is not None else rec.get("end"))})
    return out


def request_kinds(requests: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """A pass's requests (`Recorder.requests`) by side (the page on show's, the backlog's): how many, given up, computed
    in full (less than `D1_SHARE` of the prompt from the cache) and their labels, given back from the server's cache
    beyond the beginning shared with the slot's last request (``restored``), the labels of all of them (`classify`),
    those that came after the other side's (``switched``) and of those how many were computed in full, the pinned ones
    the server put on another slot, those after a warming step (``after_warm``), the ms of those computed in full
    (``ms_full``), and the ms of a request and the answer's tokens a second (the server's own ``predicted_n`` over
    ``predicted_ms``) while one of the other side was in the server too (``both``) and alone.

    The window's worker runs the backlog's steps and the page jobs one after the other, so the two sides' requests
    never overlap as the client sees them; in the server they do where a request was given up (a turn): the server
    computes its prompt to the end all the same. Such a request counts as in the server until its new tokens (the
    prompt's past the beginning shared with its slot's last request, `classify`: reckoned high) were computed at the
    pass's own pace (the median ms a computed prompt token of its answered requests: ``ms_per_prompt_token``) - an
    estimate, generous rather than short."""
    out: dict[str, Any] = {}
    paces = [float(r["prompt_ms"]) / int(r["prompt_n"]) for r in requests
             if r.get("outcome") == "answer" and isinstance(r.get("prompt_n"), int) and r["prompt_n"] >= 32
             and _num(r.get("prompt_ms"))]
    pace = statistics.median(paces) if paces else None
    out["ms_per_prompt_token"] = round(pace, 3) if pace is not None else None

    def until(q: dict[str, Any]) -> float:
        """When *q* is done in the server, as far as the tool can tell (a request given up: estimated)."""
        end = q.get("t1", float("inf"))
        if q.get("outcome") == "cancelled" and pace is not None and q.get("prompt_est") is not None:
            new = max(0, int(q["prompt_est"]) - int(q.get("common_tokens") or 0))
            end = max(end, q["t0"] + new * pace / 1000.0)
        return end

    def full(r: dict[str, Any]) -> bool:
        return (r.get("cache_n") is not None and bool(r.get("prompt_tokens"))
                and r["cache_n"] < D1_SHARE * r["prompt_tokens"])

    for who in ("page", "behind"):
        mine = [r for r in requests if r.get("who") == who]
        others = [r for r in requests if r.get("who") not in (who, None)]

        def beside(r: dict[str, Any], others: list[dict[str, Any]] = others) -> bool:
            end = r.get("t1", float("inf"))
            return any(q["t0"] < end and until(q) > r["t0"] for q in others)

        def rate(r: dict[str, Any]) -> float | None:
            n, ms = r.get("predicted_n"), r.get("predicted_ms")
            return 1000.0 * float(n) / float(ms) if isinstance(n, (int, float)) and ms else None

        both = [r for r in mine if r.get("outcome") == "answer" and beside(r)]
        alone = [r for r in mine if r.get("outcome") == "answer" and not beside(r)]
        switched = [r for r in mine if r.get("switched")]
        out[who] = {
            "n": len(mine), "given_up": sum(1 for r in mine if r.get("outcome") == "cancelled"),
            "full": sum(1 for r in mine if full(r)), "full_parts": dict(Counter(r.get("parts") for r in mine
                                                                                if full(r))),
            "restored": sum(1 for r in mine if r.get("restored")), "parts": dict(Counter(r.get("parts") for r in mine)),
            "switched": len(switched), "switched_full": sum(1 for r in switched if full(r)),
            "pinned_elsewhere": sum(1 for r in mine if r.get("pinned") is not None and r.get("slot") is not None
                                    and r["slot"] != r["pinned"]),
            "after_warm": sum(1 for r in mine if r.get("after_warm")),
            "ms_full": spread([_ms(r["t0"], r["t1"]) for r in mine if r.get("outcome") == "answer" and full(r)]),
            "ms_both": spread([_ms(r["t0"], r["t1"]) for r in both]),
            "ms_alone": spread([_ms(r["t0"], r["t1"]) for r in alone]),
            "tok_s_both": spread([x for x in (rate(r) for r in both) if x is not None]),
            "tok_s_alone": spread([x for x in (rate(r) for r in alone) if x is not None])}
    return out


PARTS = ("stop_ms", "read_ms", "request_ms", "queue_ms", "first_line_ms", "page_ms")


def turn_summary(parts: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """The turns' parts (`turn_parts`) in numbers: each part's spread, and by what the turn met (``under_way``, with
    "+ahead" where a read ahead ran) the count and the spreads of the stop and of the first line; the D1 and D2 turns
    with the labels of their first request (D1) and of the backlog's request in flight (D2), and the D1 turns by what
    left the cut they met pending (``cut_by``: `cut_at_turn`; None, no cut pending) and whether its warming had begun
    (``warm_begun``)."""
    out: dict[str, Any] = {key: spread([p[key] for p in parts if p.get(key) is not None]) for key in PARTS}
    out["in_flight"] = sum(1 for p in parts if p.get("in_flight"))
    out["warm_in_flight"] = sum(1 for p in parts if p.get("warm_in_flight"))
    d1 = [p for p in parts if p.get("d1")]
    d2 = [p for p in parts if p.get("d2")]
    out["d1"] = {"n": len(d1), "parts": dict(Counter(p.get("first_parts") for p in d1)),
                 "context": sum(1 for p in d1 if p.get("first_context")),
                 "first_line_ms": spread([p["first_line_ms"] for p in d1 if p.get("first_line_ms") is not None]),
                 "cut_by": dict(Counter(str((p.get("cut") or {}).get("by")) for p in d1)),
                 "warm_begun": sum(1 for p in d1 if (p.get("cut") or {}).get("warm_begun"))}
    out["d2"] = {"n": len(d2), "in_flight_parts": dict(Counter(p.get("in_flight_parts") for p in d2)),
                 "queue_ms": spread([p["queue_ms"] for p in d2]),
                 "first_line_ms": spread([p["first_line_ms"] for p in d2 if p.get("first_line_ms") is not None])}
    by: dict[str, list[dict[str, Any]]] = {}
    for p in parts:
        by.setdefault(f"{p.get('under_way') or 'idle'}{'+ahead' if p.get('ahead') else ''}", []).append(p)
    out["by_under_way"] = {kind: {"n": len(items),
                                  "stop_ms": spread([p["stop_ms"] for p in items if p.get("stop_ms") is not None]),
                                  "first_line_ms": spread([p["first_line_ms"] for p in items
                                                           if p.get("first_line_ms") is not None])}
                           for kind, items in sorted(by.items())}
    return out


def turn_rows(parts: Sequence[dict[str, Any]], n: int = SLOWEST) -> list[str]:
    """The *n* slowest turns to their first line, each with its parts (and the labels of the backlog's request in
    flight and of the first request, where the requests had them: `classify`)."""
    def f(v: Any) -> str:
        return "-" if v is None else f"{v:.0f}"

    def flying(p: dict[str, Any]) -> str:
        said = ", a warming step in the server" if p.get("warm_in_flight") else ""
        if not p.get("in_flight"):
            return said
        said += ", a request in the server"
        if p.get("in_flight_parts"):
            said += f" [{p['in_flight_parts']}, ~{f(p.get('in_flight_new'))} new]"
        return said

    def labels(p: dict[str, Any]) -> str:
        if not p.get("first_parts"):
            return ""
        return (f", {p['first_parts']}" + (", context" if p.get("first_context") else "")
                + (", restored" if p.get("first_restored") else ""))

    slow = sorted((p for p in parts if p.get("first_line_ms") is not None), key=lambda p: -p["first_line_ms"])[:n]
    return [f"  turn {p['turn']:2d}: first line {f(p['first_line_ms'])} ms = stop {f(p['stop_ms'])} "
            f"(met {p.get('under_way') or 'idle'}{'+ahead' if p.get('ahead') else ''}{flying(p)}"
            f"{', join ' + f(p['ahead_join_ms']) if p.get('ahead_join_ms') is not None else ''}) + read "
            f"{f(p['read_ms'])} + first request {f(p['request_ms'])} (server {f(p['server_ms'])}, waited "
            f"{f(p['queue_ms'])}, cache {p.get('cache_n')}/{p.get('prompt_tokens')}{labels(p)}) + lettering"
            + (" [D1]" if p.get("d1") else "") + (" [D2]" if p.get("d2") else "") + cut_said(p.get("cut"))
            for p in slow]


def cut_said(cut: dict[str, Any] | None) -> str:
    """A turn's cut (`cut_at_turn`) in a few words for its row: "" without one."""
    if not cut:
        return ""
    ms = float(cut.get("pending_ms") or 0.0)
    when = (f"cut pending since {ms:.0f} ms" if ms >= 0 else f"cut made pending {-ms:.0f} ms after the turn")
    of = cut.get("steps_of")
    return (f" [{when} ({cut.get('by')}), warming begun {'yes' if cut.get('warm_begun') else 'no'}, steps done "
            f"{cut.get('steps_done', 0)}{' +1 in the server' if cut.get('step_in_server') else ''} of "
            f"{'-' if of is None else of}, the page's own {cut.get('page_steps', 0)}]")


# ------------------------------------------------------------------ the window, as the backlog sees it
class Window:
    """What the backlog and a page job ask of the window (`backlog.Backlog.tick`, `catch_frame`, `tracking_for`,
    `ui.jobs.next_job`): its pipeline and settings, the viewer chosen, ready, busy while a page job runs, its worker's
    job queue, Auto on, no follow of the viewer. Nothing is drawn; its events are counted."""

    def __init__(self, pipeline: Any, settings: Any) -> None:
        self.pipeline, self.settings = pipeline, settings
        self.selected = SimpleNamespace(hwnd=HWND)
        self.ready, self.busy, self._queued = True, False, None
        self._jobs: queue.Queue[Any] = queue.Queue()
        self.auto_var = None
        self._following = None
        self.events: dict[str, int] = {}

    def _post(self, kind: str, **data: Any) -> None:
        self.events[kind] = self.events.get(kind, 0) + 1


class _Stop(Exception):
    pass


def _worker(window: Window) -> None:
    """The window's worker (`JobsMixin._worker_loop`): its next job (`ui.jobs.next_job`) run, until the tool's end."""
    from taslation.messages import Cancelled
    from taslation.ui.jobs import next_job

    while True:
        job = next_job(window)
        try:
            job()
        except _Stop:
            return
        except Cancelled:
            pass
        except Exception:  # noqa: BLE001 - said in the tool's log, the pass goes on
            logging.getLogger("behind_replay").exception("a job failed")


def _pump(window: Window, stop: threading.Event) -> None:
    """The window's event pump as far as the backlog goes (`JobsMixin._poll_events`): `backlog.tick` every
    EVENTS_BUSY_MS while a page job runs, EVENTS_IDLE_MS else."""
    from taslation import backlog
    from taslation.ui.constants import EVENTS_BUSY_MS, EVENTS_IDLE_MS

    while not stop.is_set():
        try:
            backlog.tick(window)
        except Exception:  # noqa: BLE001 - never stop the pump
            logging.getLogger("behind_replay").exception("the backlog's tick failed")
        stop.wait((EVENTS_BUSY_MS if window.busy else EVENTS_IDLE_MS) / 1000.0)


class CardWatch:
    """The card's used memory (NVML, every NVML_EVERY_S: every program's, the translation program's too) at its most."""

    def __init__(self, on: bool) -> None:
        self.on = on
        self.before: int | None = None
        self.peak: int | None = None
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._run, name="behind-replay-card", daemon=True)

    def _run(self) -> None:
        from taslation import devices

        while not self.stop.is_set():
            got = devices.nvml_usage_mib()
            if got is not None:
                self.peak = max(self.peak or 0, int(got[1]))
            self.stop.wait(NVML_EVERY_S)

    def __enter__(self) -> "CardWatch":
        if self.on:
            from taslation import devices

            got = devices.nvml_usage_mib()
            self.before = int(got[1]) if got is not None else None
            self.thread.start()
        return self

    def __exit__(self, *exc: Any) -> None:
        self.stop.set()
        if self.thread.is_alive():
            self.thread.join(5)


def _torch_mib(what: str) -> int | None:
    """torch's memory on the GPU in this process (MiB): *what* "now" allocated, "peak" the most allocated since the
    last "reset" (which resets it and says what is allocated now); None without CUDA."""
    torch = sys.modules.get("torch")
    try:
        if torch is None or not torch.cuda.is_available() or not torch.cuda.is_initialized():
            return None
        if what == "reset":
            torch.cuda.reset_peak_memory_stats()
        if what == "peak":
            return int(torch.cuda.max_memory_allocated() // (1024 * 1024))
        return int(torch.cuda.memory_allocated() // (1024 * 1024))
    except Exception:  # noqa: BLE001 - not known
        return None


def _let_go() -> None:
    """(between passes) What the pass before held let go: its pipeline's detector and models, torch's cached blocks."""
    import gc

    gc.collect()
    torch = sys.modules.get("torch")
    try:
        if torch is not None and torch.cuda.is_available() and torch.cuda.is_initialized():
            torch.cuda.empty_cache()
    except Exception:  # noqa: BLE001 - nothing to let go
        pass


# ------------------------------------------------------------------ one pass
def one_pass(ctx: SimpleNamespace, name: str, mode: str, turns: bool, arm: Arm | None = None,
             warm: str = "on") -> dict[str, Any]:
    """One pass *name* (see the module's docstring): the read ahead *mode*, ``warm_cut`` *warm*, with *turns* or not,
    the engine launched and its requests sent as *arm* says (`arm_applied`; None: today's); a pipeline, a cache, a
    translator and a backlog of its own over the tool's readers and engine (``ctx.before_pass`` first: the server
    started anew, its model loaded), the pages fed, the turns made, until the backlog is done; its numbers. The engine's
    log (counts, no text: `llama_server`'s docstring, "Its log") is kept in the pass's folder. The replay's own
    experiment (E4c) is set up on the pass's pipeline (`replay_experiment`); with ``ctx.warm_anywhere``
    (--warm-anywhere) the warming's rules on where the model runs are lifted for the pass (`warm_applied`); *warm*
    "behind" is "on" with the page job's own warming left out (`page_warm_left_out`)."""
    with arm_applied(arm), warm_applied(bool(getattr(ctx, "warm_anywhere", False))), \
            page_warm_left_out(warm == "behind"):
        out = _one_pass(ctx, name, mode, turns, arm, "on" if warm == "behind" else warm)
    out["arm"] = None if arm is None else {"label": arm.label, "name": arm.name, "flags": list(arm.flags),
                                           "slots": arm.slots}
    out["warm_cut"] = warm
    for log in sorted(Path(ctx.state).glob("engine*.log")):
        try:
            shutil.copyfile(log, Path(ctx.state) / folder_name(name) / log.name)
        except OSError:
            pass
    return out


def folder_name(name: str) -> str:
    """A pass's folder in the state folder: its name with every character but letters, digits, ".", "_" and "-" made
    "_" (an arm's label holds a colon and spaces)."""
    return "".join(c if c.isascii() and (c.isalnum() or c in "._-") else "_" for c in name)


# ------------------------------------------------------------------ the replay's own experiment (E4c), the warming
def replay_experiment(arm: Arm | None, pipeline: Any) -> None:
    """The replay's own experiment of *arm* set up on a pass's *pipeline* (nothing for another arm). The app is not
    changed: the pass's pipeline is given another `GrowingContext`.

    * E4c: the pass's pairs cut back to the newest N at a cut instead of `CONTEXT_CUT_TO` (``--cut-to N``:
      `GrowingContext` of its own): with N under 20 the cuts come more often (one every 61 - N pairs) and each computes
      fewer pairs again; this changes prompts."""
    from taslation.translate.base import GrowingContext

    if arm is not None and arm.name == "E4c":
        pipeline._grown = GrowingContext(cut_to=int(arm.flags[arm.flags.index("--cut-to") + 1]))


@contextlib.contextmanager
def warm_applied(anywhere: bool) -> Iterator[None]:
    """(--warm-anywhere) For a pass: the model taken as wholly on the GPU by the warming and the stepping
    (`PlamoTranslator.gpu_share` 1.0 wherever it runs) and no warming ended after a step slower than
    `plamo.WARM_STEP_MOST_S` - so that ``warm_cut`` "on" warms and steps on the processor too, which the app never does
    there (a step of 75 to 100 tokens takes 1 to 1.5 s); the measurement the app's rule waits for. Put back after the
    pass; nothing without *anywhere*. The tool's alone: the app's code is not changed."""
    if not anywhere:
        yield
        return
    from taslation.translate import plamo as pl

    real_share, real_most = pl.PlamoTranslator.gpu_share, pl.WARM_STEP_MOST_S
    pl.PlamoTranslator.gpu_share = lambda self, model=None: 1.0  # type: ignore[method-assign]
    pl.WARM_STEP_MOST_S = float("inf")
    try:
        yield
    finally:
        pl.PlamoTranslator.gpu_share = real_share  # type: ignore[method-assign]
        pl.WARM_STEP_MOST_S = real_most


@contextlib.contextmanager
def page_warm_left_out(off: bool) -> Iterator[None]:
    """(--warm-cut behind, all) For a pass: the page job's own warming of a cut pending while its page is read
    (`Pipeline.warm_for_page`) left out - ``warm_cut`` "on" as the app has it but for that -, so that what it gains or
    costs is measured: the readers share the GPU with its steps meanwhile. Put back after the pass; nothing without
    *off*. The tool's alone: the app's code is not changed."""
    if not off:
        yield
        return
    from taslation.pipeline import Pipeline

    real = Pipeline.warm_for_page
    Pipeline.warm_for_page = lambda self: False  # type: ignore[method-assign]
    try:
        yield
    finally:
        Pipeline.warm_for_page = real  # type: ignore[method-assign]


def warm_numbers(warms: Sequence[dict[str, Any]], requests: Sequence[dict[str, Any]],
                 lines: Sequence[dict[str, Any]] = ()) -> dict[str, Any]:
    """A pass's warming steps (`Recorder.warms`) in numbers: how many and by what (`warm_by`: "cut", "stepped",
    "page", "window"), the tokens the server computed in them, a step's ms and tokens (median/p90/max), their seconds in
    all (``s``: the cost of the warming, the server's time it took); the backlog's warmings of a cut (*lines*: its
    ``behind`` lines with ``step`` "warm", and those of the translations that warmed the cut their pairs left pending as
    they ended, ``warm_why`` on them: ``cut_ended``) by why each ended (``warm_why``) and their seconds (``warm_ms``);
    and the requests of the backlog's stepped first - each run of "stepped" steps followed by the backlog's next request
    (``stepped_sent``, with the ms of that request and of the steps and the request together) or not, given up between
    steps by a turn (``stepped_given_up``)."""
    done = [w for w in warms if w.get("outcome") == "answer" and "t1" in w]
    events = sorted([("w", w) for w in warms if "t1" in w] + [("r", r) for r in requests], key=lambda e: e[1]["t0"])
    sent: list[float] = []
    together: list[float] = []
    stepped_sent = given_up = 0
    run: list[dict[str, Any]] = []
    for kind, item in events + [("end", {})]:
        if kind == "w" and item.get("by") == "stepped":
            run.append(item)
            continue
        if run:
            if kind == "r" and item.get("who") == "behind":  # (the request after its steps, answered or given up)
                stepped_sent += 1
                if item.get("outcome") == "answer" and "t1" in item:
                    sent.append(_ms(item["t0"], item["t1"]) or 0.0)
                    together.append(_ms(run[0]["t0"], item["t1"]) or 0.0)
            else:
                given_up += 1  # (a page's request, a warming of another kind or the end came next: given up)
            run = []
    cut_lines = [ln for ln in lines if ln.get("type") == "behind" and (ln.get("step") == "warm" or ln.get("warm_why"))]
    return {"steps": len(warms), "by": dict(Counter(w.get("by") for w in warms)),
            "tokens": sum(int(w.get("prompt_n") or 0) for w in done),
            "s": round(sum(_ms(w["t0"], w["t1"]) or 0.0 for w in warms if "t1" in w) / 1000.0, 2),
            "step_ms": spread([_ms(w["t0"], w["t1"]) or 0.0 for w in done]),
            "step_tokens": spread([w["prompt_n"] for w in done if isinstance(w.get("prompt_n"), int)]),
            "cut_warmings": len(cut_lines),
            "cut_ended": sum(1 for ln in cut_lines if ln.get("step") != "warm"),
            "cut_why": dict(Counter(str(ln.get("warm_why") or "done") for ln in cut_lines)),
            "cut_s": round(sum((_num(ln.get("warm_ms")) if ln.get("warm_ms") is not None else _num(ln.get("ms")))
                               or 0.0 for ln in cut_lines) / 1000.0, 2),
            "stepped_sent": stepped_sent, "stepped_given_up": given_up,
            "stepped_then_ms": spread(sent), "stepped_and_request_ms": spread(together)}


def _one_pass(ctx: SimpleNamespace, name: str, mode: str, turns: bool, arm: Arm | None = None,
              warm: str = "on") -> dict[str, Any]:
    from taslation import analysis
    from taslation import backlog as backlog_mod
    from taslation.cache import CacheStore
    from taslation.messages import Cancelled
    from taslation.pipeline import Pipeline, keeps_answered, turn_away
    from taslation.translate.models import make_translator

    folder = ctx.state / folder_name(name)
    folder.mkdir(parents=True, exist_ok=True)
    s = dataclasses.replace(ctx.settings, behind_read_ahead=mode, warm_cut=warm)
    before = getattr(ctx, "before_pass", None)
    if before is not None:
        before(s)
    if ctx.canned is not None:
        with ctx.canned.server.lock:
            ctx.canned.server.lines = 0  # (the same answers for the same requests in every pass)
    translator = make_translator(s, seed=ctx.seed)
    if ctx.canned is not None and getattr(translator, "gpu_share", None) is not None:
        # (the canned engine serves no model of its own: taken as wholly on the GPU, so that ``warm_cut`` warms)
        translator.gpu_share = lambda model=None: 1.0
    cache = CacheStore(folder / "cache").open("behind-replay", "replay", s.target_language)
    pipeline = Pipeline(s, ocr=ctx.readers, translator=translator, cache=cache)
    pipeline.set_margins((0, 0, 0, 0))  # (the page images are the whole capture)
    window = Window(pipeline, s)
    analysis.start(folder, "on")
    b = backlog_mod.backlog_of(window)  # (as the worker makes it at the first page job: `tracking_for`)
    assert b is not None
    if getattr(ctx, "ahead_anywhere", False):  # (--read-ahead-anywhere: the setting alone, wherever it translates)
        b._reads_ahead = backlog_mod.reads_ahead  # type: ignore[method-assign]
    stop = threading.Event()
    shown: list[dict[str, Any]] = []
    on_show: dict[str, Any] = {}
    fed: dict[str, int] = {}
    fed_at: dict[int, int] = {}  # (a screen's number -> its place among the pages fed)

    def where() -> dict[str, Any]:
        """Who asks now: a page job (its turn), else the backlog's step (the page it works on, what the step does:
        "warm" for the warming of a cut, `Backlog.doing`)."""
        turn = on_show.get("turn")
        if turn is not None:
            return {"who": "page", "turn": turn}
        facts = getattr(getattr(getattr(b, "_line", None), "page", None), "facts", None) or {}
        screen = facts.get("screen")
        return {"who": "behind", "page": fed_at.get(int(screen)) if isinstance(screen, int) else None,
                "doing": b.doing}

    recorder = Recorder(translator, where)
    replay_experiment(arm, pipeline)
    cuts = CutWatch(pipeline, where)  # (after the experiment's own pairs, E4c's)
    worker = threading.Thread(target=_worker, args=(window,), name="behind-replay-worker", daemon=True)
    pump = threading.Thread(target=_pump, args=(window, stop), name="behind-replay-pump", daemon=True)
    torch_start = _torch_mib("reset")

    def page_job(image: Any, rec: dict[str, Any]) -> Any:
        """The window's page job of a page taken as settled (`ui.jobs._job_translate` with no gate)."""
        def job() -> None:
            rec["started"], rec["started_wall"] = time.perf_counter(), time.time() * 1000.0
            on_show["turn"] = rec["turn"]
            cancel = threading.Event()
            on_show["cancel"] = cancel
            tracking = backlog_mod.tracking_for(window, image, None)
            work = None

            def events(kind: str, data: dict[str, Any]) -> None:
                if kind == "translated" and rec["first"] is None:
                    rec["first"] = time.perf_counter()

            try:
                with pipeline.page_on_show() as work:
                    if tracking is not None:
                        tracking.attach(work)
                    result = pipeline.process(image, cancel=cancel, events=events, progress=lambda m: None)
                rec["end"], rec["end_wall"] = time.perf_counter(), time.time() * 1000.0
                if tracking is not None:
                    tracking.finished(result)
                pipeline.flush_saves()
                if result.cache_misses and not result.error:
                    pipeline.keep_shown(image, complete=False, cancel=cancel)  # (its next showing lettered ahead)
            except Cancelled:
                rec["cancelled"] = True
                if tracking is not None:
                    tracking.cancelled(keeps_answered(cancel), work, at=getattr(cancel, "turned_at", None))
            finally:
                pipeline.forget_render()
                if tracking is not None:
                    tracking.over()
                pipeline.flush_saves()
                on_show.pop("cancel", None)
                on_show.pop("turn", None)
                shown.append(rec)
                window.busy = False

        return job

    def idle() -> bool:
        return (not b.has_work() and not b.step_queued and window._jobs.empty() and not window.busy
                and not b.pending)

    # (turned past one after the other, each packed before the next, all of them before the backlog's first step: a
    # quick flip through the pages, the same order of work in every pass)
    for place, page in enumerate(ctx.pages):
        image = page.open("ja")
        got = backlog_mod.catch_frame(window, image, HWND)
        fed[got] = fed.get(got, 0) + 1
        del image
        if got == "caught" and b.entries:
            newest = max(b.entries, key=lambda e: e.order)
            fed_at[int(newest.screen.seq or 0)] = place
        end = time.monotonic() + 10.0
        while time.monotonic() < end and any(e.raw is not None for e in list(b.entries)):
            time.sleep(0.01)
    began = time.perf_counter()
    with CardWatch(ctx.nvml) as card:
        worker.start()
        pump.start()
        turn_pages = list(ctx.turn_pages) if turns else []
        next_turn = time.perf_counter() + ctx.turn_every if turns else float("inf")
        quiet_since: float | None = None
        deadline = time.perf_counter() + ctx.timeout
        k = 0
        while time.perf_counter() < deadline:
            now = time.perf_counter()
            if turn_pages and now >= next_turn and b.has_work():
                image = turn_pages.pop(0).open("ja")
                cancel = on_show.get("cancel")
                running = b._ahead  # (a read ahead beside the translation under way; "ahead wait": its end waited for)
                rec = {"turn": k, "turned": time.perf_counter(), "turned_wall": time.time() * 1000.0,
                       "under_way": "page" if cancel is not None else (b.doing or ("queued" if b.step_queued
                                                                                    else "idle")),
                       "ahead": (running is not None and running.thread.is_alive()) or b.doing == "ahead wait",
                       "first": None, "end": None, "cancelled": False}
                if cancel is not None:
                    turn_away(cancel)  # (the page job before turned away from)
                behind = pipeline.behind_stop
                if behind is not None:
                    behind.set()  # (`ui.live._stop_behind`)
                window.busy = True
                window._jobs.put(page_job(image, rec))
                del image
                next_turn = rec["turned"] + ctx.turn_every
                k += 1
            if idle():
                quiet_since = quiet_since or now
                if now - quiet_since >= SETTLED_S:
                    break
            else:
                quiet_since = None
            time.sleep(0.02)
        timed_out = time.perf_counter() >= deadline
        stop.set()
        pump.join(5)

        def end() -> None:
            raise _Stop()

        window._jobs.put(end)
        worker.join(30)
    torch_peak = _torch_mib("peak")
    lines = _lines(folder)
    analysis.stop()
    b.close()
    out: dict[str, Any] = {"pass": name, "mode": mode, "wall_s": round(time.perf_counter() - began, 2),
                           "timed_out": timed_out, "fed": fed, **step_numbers(lines),
                           "requests": request_numbers(lines),
                           "turn_waits_ms": spread([1000 * w for w in b.waits]),
                           "request_kinds": request_kinds(recorder.requests),
                           "gpu": {"torch_start_mib": torch_start, "torch_peak_mib": torch_peak,
                                   "card_used_before_mib": card.before, "card_used_peak_mib": card.peak},
                           "summary": analysis.behind_lines(lines),
                           "cuts": getattr(getattr(pipeline, "_grown", None), "cuts", None),
                           # (each cut: from the pass's start, when it became pending and was taken, by whom)
                           "cut_events": [{"pending_s": round(e["pending_at"] - began, 3), "by": e.get("by"),
                                           "steps_of": e.get("steps_of"),
                                           "taken_s": round(e["taken_at"] - began, 3) if "taken_at" in e else None,
                                           "taken_by": e.get("taken_by")} for e in cuts.events],
                           "warms": warm_numbers(recorder.warms, recorder.requests, lines)}
    if turns:
        parts = turn_parts(sorted(shown, key=lambda r: r["turn"]), recorder.requests, lines, recorder.warms,
                           cuts.events)
        firsts = [p["first_line_ms"] for p in parts if p["first_line_ms"] is not None]
        ends = [p["page_ms"] for p in parts if p["page_ms"] is not None]
        out["page_on_show"] = {"turns": len(shown), "cancelled": sum(1 for r in shown if r["cancelled"]),
                               "first_line_ms": spread(firsts), "page_ms": spread(ends),
                               "parts": turn_summary(parts), "turns_each": parts}
    else:
        behind = [r for r in recorder.requests if r.get("who") == "behind"]
        out["_compare"] = {"stored": stored_lines(cache), "calls": recorder.call_list(), "requests": behind}
    return out


def _lines(folder: Path) -> list[dict[str, Any]]:
    """The pass's analysis log (numbers and the program's own names only)."""
    from taslation import analysis

    path = folder / analysis.FILE_NAME
    out: list[dict[str, Any]] = []
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return out
    for row in text.splitlines():
        try:
            out.append(json.loads(row))
        except ValueError:
            continue
    return out


# ------------------------------------------------------------------ the table
def table(runs: dict[str, dict[str, Any]]) -> list[str]:
    """One row a pass: span, the steps' medians, reads ahead kept, requests beside a read and alone, the turns'
    first line and page (median / p90 / max) and their waits, the GPU's peaks."""
    def m(d: dict[str, Any] | None) -> str:
        return "-" if not d or not d.get("n") else f"{d['median']:.0f}"

    def mpm(d: dict[str, Any] | None) -> str:
        return "-" if not d or not d.get("n") else f"{d['median']:.0f}/{d['p90']:.0f}/{d['max']:.0f}"

    width = max([12] + [len(name) for name in runs])
    rows = [f"{'pass':{width}} {'span s':>7} {'read':>6} {'ahead':>6} {'transl':>6} {'kept':>5} "
            f"{'req beside/alone':>17} {'first line ms':>16} {'page ms':>16} {'waits ms':>14} {'torch':>6} {'card':>6}"]
    for name, r in runs.items():
        req = r.get("requests") or {}
        show = r.get("page_on_show") or {}
        gpu = r.get("gpu") or {}
        rows.append(f"{name:{width}} {r.get('span_s') or 0:7.1f} {m(r.get('read_ms')):>6} "
                    f"{m(r.get('read_ahead_ms')):>6} {m(r.get('translate_ms')):>6} "
                    f"{(r.get('reads_ahead') or {}).get('kept', 0):5d} "
                    f"{m(req.get('beside_read_ms')) + '/' + m(req.get('alone_ms')):>17} "
                    f"{mpm(show.get('first_line_ms')):>16} {mpm(show.get('page_ms')):>16} "
                    f"{mpm(r.get('turn_waits_ms')):>14} {str(gpu.get('torch_peak_mib') or '-'):>6} "
                    f"{str(gpu.get('card_used_peak_mib') or '-'):>6}")
    return rows


def turns_said(name: str, show: dict[str, Any]) -> list[str]:
    """A turns pass's parts: each part's median/p90/max, by what the turns met, and the slowest turns."""
    parts = show.get("parts") or {}

    def mpm(d: dict[str, Any] | None) -> str:
        return "-" if not d or not d.get("n") else f"{d['median']:.0f}/{d['p90']:.0f}/{d['max']:.0f}"

    out = [f"{name}: a turn's parts, median/p90/max ms - " + ", ".join(f"{key[:-3]} {mpm(parts.get(key))}"
                                                                       for key in PARTS)
           + f"; a request of the backlog's in the server at {parts.get('in_flight', 0)} turns"
           + (f", a warming step at {parts['warm_in_flight']}" if parts.get("warm_in_flight") else "")]
    for kind, d in (parts.get("by_under_way") or {}).items():
        out.append(f"  met {kind}: {d['n']} turns, stop {mpm(d.get('stop_ms'))}, first line "
                   f"{mpm(d.get('first_line_ms'))}")
    d1, d2 = parts.get("d1"), parts.get("d2")
    if d1 is not None and d2 is not None:
        out.append(f"  D1 (first request computed in full): {d1['n']} turns {d1['parts']}, {d1['context']} with a "
                   f"context element, the cut left pending by {d1.get('cut_by') or {}}, its warming begun at "
                   f"{d1.get('warm_begun', 0)}, first line {mpm(d1.get('first_line_ms'))}; D2 (waited over {D2_MS:.0f} "
                   "ms): "
                   f"{d2['n']} turns, the backlog's request in flight {d2['in_flight_parts']}, waited "
                   f"{mpm(d2.get('queue_ms'))}, first line {mpm(d2.get('first_line_ms'))}")
    return out + turn_rows(show.get("turns_each") or [])


def kinds_said(name: str, kinds: dict[str, Any]) -> list[str]:
    """A pass's requests by side (`request_kinds`), one line each."""
    def m(d: dict[str, Any] | None) -> str:
        return "-" if not d or not d.get("n") else f"{d['median']:.0f}"

    out = []
    for who in ("page", "behind"):
        k = kinds.get(who) or {}
        if not k.get("n"):
            continue
        out.append(f"{name} {who}: {k['n']} requests ({k['given_up']} given up), computed in full {k['full']} "
                   f"{k['full_parts']} (median {m(k.get('ms_full'))} ms), restored {k['restored']}, after the other "
                   f"side's {k['switched']} (in full {k['switched_full']}), after a warming step "
                   f"{k.get('after_warm', 0)}, on another slot than pinned {k['pinned_elsewhere']}; ms both/alone "
                   f"{m(k.get('ms_both'))}/{m(k.get('ms_alone'))}, answer tokens a second both/alone "
                   f"{m(k.get('tok_s_both'))}/{m(k.get('tok_s_alone'))}")
    if out and kinds.get("ms_per_prompt_token") is not None:
        out.append(f"{name}: a prompt token computed in {kinds['ms_per_prompt_token']} ms (the answered requests' "
                   "median)")
    return out


def warms_said(name: str, r: dict[str, Any]) -> list[str]:
    """A pass's cuts of the earlier pairs and its warming steps (`warm_numbers`), where it had any: one line, one for
    the backlog's warmings of a cut and one for its requests stepped first."""
    w = r.get("warms") or {}

    def mpm(d: dict[str, Any] | None) -> str:
        return "-" if not d or not d.get("n") else f"{d['median']:.0f}/{d['p90']:.0f}/{d['max']:.0f}"

    if not w.get("steps") and not w.get("cut_warmings") and not r.get("cuts"):
        return []
    out = [f"{name}: {r.get('cuts') if r.get('cuts') is not None else '-'} cuts of the earlier pairs; "
           f"{w.get('steps', 0)} warming steps {w.get('by') or {}}, {w.get('s', 0.0):.2f} s, {w.get('tokens', 0)} "
           f"tokens computed in them, a step's ms {mpm(w.get('step_ms'))} and tokens {mpm(w.get('step_tokens'))} "
           "(median/p90/max)"]
    if w.get("cut_warmings"):
        out.append(f"  warmings of a cut: {w['cut_warmings']} ({w.get('cut_ended', 0)} as a translation ended) "
                   f"{w.get('cut_why') or {}}, {w.get('cut_s', 0.0):.2f} s")
    if w.get("stepped_sent") or w.get("stepped_given_up"):
        out.append(f"  requests stepped first: {w.get('stepped_sent', 0)} sent after their steps, "
                   f"{w.get('stepped_given_up', 0)} given up between steps; the request after them "
                   f"{mpm(w.get('stepped_then_ms'))}, steps and request {mpm(w.get('stepped_and_request_ms'))} ms")
    return out


def warm_table(runs: dict[str, dict[str, Any]]) -> list[str]:
    """One row a pass, the numbers --warm-cut is judged by: ``warm_cut``, the backlog's span (s), the turns' first line
    and stop - from the turn to its page job's start - (median/p90/max ms), the D1 and D2 turns, the warming steps
    (all, the cut's, the stepped ones, the page jobs' own) and their seconds."""
    def mpm(d: dict[str, Any] | None) -> str:
        return "-" if not d or not d.get("n") else f"{d['median']:.0f}/{d['p90']:.0f}/{d['max']:.0f}"

    width = max([12] + [len(name) for name in runs])
    rows = [f"{'pass':{width}} {'warm':>6} {'span s':>7} {'first line ms':>16} {'stop ms':>14} {'D1':>3} {'D2':>3} "
            f"{'steps cut/stepped/page':>23} {'warm s':>7}"]
    for name, r in runs.items():
        show = r.get("page_on_show") or {}
        parts = show.get("parts") or {}
        w = r.get("warms") or {}
        by = w.get("by") or {}
        d1, d2 = (parts.get("d1") or {}).get("n"), (parts.get("d2") or {}).get("n")
        steps = f"{w.get('steps', 0)} {by.get('cut', 0)}/{by.get('stepped', 0)}/{by.get('page', 0)}"
        rows.append(f"{name:{width}} {str(r.get('warm_cut') or '-'):>6} {r.get('span_s') or 0:7.1f} "
                    f"{mpm(show.get('first_line_ms')):>16} {mpm(parts.get('stop_ms')):>14} "
                    f"{'-' if d1 is None else d1:>3} {'-' if d2 is None else d2:>3} {steps:>23} "
                    f"{w.get('s', 0.0):7.2f}")
    return rows


def plan(read_ahead: str, control: bool, turns: bool, arms: Sequence[Arm] = (),
         warm: str = "on") -> list[tuple[str, str, bool, Arm | None, str]]:
    """The passes in their order: (name, read ahead, turns or not, arm, ``warm_cut``). --control: the plain pass twice,
    off. With arms (--try): "base" (today's launch) then each arm, a plain pass and a turns pass each, the read ahead
    *read_ahead* ("both" is "on" there). With *warm* "both" (--warm-cut both): "warm-off" then "warm-on", a plain and a
    turns pass each, the read ahead as with arms; "all": "warm-behind" between them, its turns pass alone (a plain pass
    has no page job: "behind" is "on" there). Else the read ahead off and on (or the one given), *warm* in all."""
    one = "on" if warm in WARMS else warm
    if control:
        return [("off-plain", "off", False, None, one), ("off-plain-again", "off", False, None, one)]
    kinds = [False, True] if turns else [False]
    mode = "on" if read_ahead == "both" else read_ahead
    if arms:
        return [(f"{label}-{'turns' if t else 'plain'}", mode, t, arm, one)
                for label, arm in [("base", None)] + [(a.label, a) for a in arms] for t in kinds]
    if warm in WARMS:
        return [(f"warm-{w}-{'turns' if t else 'plain'}", mode, t, None, w) for w in WARMS[warm] for t in kinds
                if t or w != "behind"]
    modes = MODES if read_ahead == "both" else (read_ahead,)
    return [(f"{m}-{'turns' if t else 'plain'}", m, t, None, warm) for m in modes for t in kinds]


# ------------------------------------------------------------------ the run
def resolve(args: argparse.Namespace) -> argparse.Namespace:
    """The command line made whole: the defaults (`GPU_DEFAULTS`, or `PROCESSOR_DEFAULTS` with --processor-only, the
    readers then on the processor), the arms of --try (`parse_arm`, as ``args.arms``), and SystemExit for what does
    not go together: one translator, counts below their least, --processor-only with the readers elsewhere, --try with
    --control or with --server kept (each arm's passes need a server started with its own launch), --warm-cut both or
    all with --try or --control (one thing compared at a time)."""
    if args.canned < 0 or bool(args.engine) == bool(args.canned):
        raise SystemExit("one translator: --engine (TASlation's own translation program) or --canned MS")
    defaults = PROCESSOR_DEFAULTS if args.processor_only else GPU_DEFAULTS
    for key, value in defaults.items():
        if getattr(args, key) is None:
            setattr(args, key, value)
    if args.ocr_runs_on is None:
        args.ocr_runs_on = "cpu" if args.processor_only else "auto"
    elif args.processor_only and args.ocr_runs_on != "cpu":
        raise SystemExit("--processor-only runs the readers on the processor: --ocr-runs-on cpu or none")
    if args.pages < 1 or args.turn_pages < 0 or args.turn_every < 0:
        raise SystemExit("--pages 1 or more; --turn-pages and --turn-every 0 or more")
    try:
        args.arms = [parse_arm(spec) for spec in args.tries]
    except ValueError as e:
        raise SystemExit(str(e)) from None
    if args.arms and args.control:
        raise SystemExit("--try or --control, not both")
    if args.arms and args.server == "kept":
        raise SystemExit("--try starts the translation program anew for each pass: not with --server kept")
    if len({a.label for a in args.arms}) < len(args.arms) or any(a.label == "base" for a in args.arms):
        raise SystemExit("--try: each arm once")
    if args.warm_cut in WARMS and (args.arms or args.control):
        raise SystemExit(f"--warm-cut {args.warm_cut} compares the warming off and on: not with --try or --control")
    return args


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 epilog=__doc__[__doc__.index("    python"):],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", action="store_true",
                    help="TASlation's own translation program (llama-server, started for the run, stopped at its end)")
    ap.add_argument("--canned", type=int, default=0, metavar="MS",
                    help="a canned engine answering each line after MS ms (tools/canned_engine.py), no model")
    ap.add_argument("--pages", type=int, default=None,
                    help="the pages fed to the backlog (default 40; 8 with --processor-only)")
    ap.add_argument("--series", default="", help="the sample set's series to take them from (default: all, in order)")
    ap.add_argument("--read-ahead", default="both", choices=("off", "on", "both"),
                    help="the read ahead of the passes (default both: off, then on; with --try, both is on)")
    ap.add_argument("--control", action="store_true",
                    help="the plain pass twice with the read ahead off, compared as off and on are (no turns pass)")
    ap.add_argument("--try", dest="tries", action="append", default=[], metavar="NAME[:FLAGS]",
                    help="an experiment's arm, beside the base arm (today's launch): E1 (two slots, each side's "
                         "requests pinned to its own), 'E2:-ub N' / 'E2:-b N' (the server's batch sizes), "
                         "'E3:--cache-ram N' / 'E3:-sps X' / 'E3:--cache-reuse N' / 'E3:--no-cache-idle-slots', "
                         "'E4c:--cut-to N' (the pairs cut back to N, not 20) - measured 2026-12-03, not taken; "
                         "repeatable")
    ap.add_argument("--warm-cut", default="on", choices=("off", "on", "behind", "both", "all"),
                    help="the app's warm_cut in the passes (default on, as the app runs; behind: on without the page "
                         "job's own warming of a cut; both: off, then on, the read ahead on, the plain passes "
                         "compared; all: off, behind - its turns pass alone -, on)")
    ap.add_argument("--warm-anywhere", action="store_true",
                    help="warm_cut's warming and stepping wherever the translator runs, the warming's end after a "
                         "slow step lifted (the app does them only with the model wholly on the GPU): for "
                         "--processor-only")
    ap.add_argument("--processor-only", action="store_true",
                    help="the translator on the processor (translator_device \"cpu\": -ngl 0) and the readers too "
                         "(--ocr-runs-on cpu); fewer pages and turns by default")
    ap.add_argument("--read-ahead-anywhere", action="store_true",
                    help="the read ahead wherever the translator runs, the setting alone deciding (the app reads ahead "
                         "only with the translator on the GPU)")
    ap.add_argument("--server", default="fresh", choices=("fresh", "kept"),
                    help="--engine: the translation program started anew before each pass (fresh, the default) or one "
                         "for the whole run (kept)")
    ap.add_argument("--turn-every", type=float, default=None, metavar="S",
                    help="a page on show every S seconds in the turns pass (default 6; 15 with --processor-only; 0: "
                         "no turns pass)")
    ap.add_argument("--turn-pages", type=int, default=None,
                    help="the pages of their own for the turns (default 40; 8 with --processor-only)")
    ap.add_argument("--seed", type=int, default=7, help="the translator's sampling seed (default 7)")
    ap.add_argument("--timeout", type=float, default=1800.0, help="a pass's seconds at the most (default 1800)")
    ap.add_argument("--ocr-runs-on", default=None, choices=("auto", "cpu", "gpu"),
                    help="where the readers run (default auto; cpu with --processor-only)")
    ap.add_argument("--models", type=Path, default=None, help="the models folder (default: TASLATION_MODELS_DIR, "
                                                              "else the program's own)")
    ap.add_argument("--root", type=Path, default=None, help="the sample set's folder (default "
                                                            "~/.taslation/datasets/openmantra)")
    ap.add_argument("--state", type=Path, default=None, help="the tool's state folder (default: a temporary one)")
    ap.add_argument("--keep-state", action="store_true", help="keep the state folder (the logs, the analysis logs)")
    ap.add_argument("--out", type=Path, default=None, help="the report (JSON, numbers only) written there")
    ap.add_argument("--beside-a-running-one", action="store_true",
                    help="run while another TASlation runs on this computer (without it the tool does not start then: "
                         "exit code 3)")
    args = resolve(ap.parse_args(argv))
    state = args.state or Path(tempfile.mkdtemp(prefix="taslation-behind-"))
    home = Path.home().resolve()
    if any(state.resolve() == home / n or home / n in state.resolve().parents for n in REAL_STATES):
        raise SystemExit("the tool's state folder is never the program's own")
    import standin_viewer as sv  # (tools/: the look at what else runs)

    refused = sv.refuse_beside_running("behind_replay", args.beside_a_running_one)  # (before a translator or a reader)
    if refused is not None:
        if args.state is None:
            shutil.rmtree(state, ignore_errors=True)
        return refused
    import openmantra

    try:
        pages = openmantra.load(args.root, args.series or None)
    except (OSError, ValueError) as e:
        raise SystemExit(f"the sample set could not be read ({type(e).__name__}): tools/fetch_openmantra.py fetches it")
    if len(pages) < args.pages:
        raise SystemExit(f"the sample set has {len(pages)} pages there, fewer than --pages {args.pages}")
    state.mkdir(parents=True, exist_ok=True)
    os.environ["TASLATION_STATE_DIR"] = str(state)
    os.environ.pop("SELFTRANS_STATE_DIR", None)
    root = logging.getLogger()
    for handler in list(root.handlers):
        root.removeHandler(handler)
    root.addHandler(logging.FileHandler(state / "log.txt", encoding="utf-8"))
    root.setLevel(logging.INFO)
    logging.captureWarnings(True)
    try:
        return _run(args, pages, state)
    finally:
        try:  # (the translation program stopped as TASlation's own end stops it: --engine's; nothing with --canned)
            from taslation import llama_server

            llama_server.finish_all()
        except Exception:  # noqa: BLE001 - nothing of the tool's own left to stop
            pass
        if not args.keep_state and args.state is None:
            shutil.rmtree(state, ignore_errors=True)


def _run(args: argparse.Namespace, pages: list[Any], state: Path) -> int:
    from taslation import netguard
    from taslation.config import Settings
    from taslation.ocr import Readers
    from taslation.translate import models
    from taslation.translate.models import make_translator

    s = Settings(ocr_runs_on=args.ocr_runs_on, analysis_log="on",
                 translator_device="cpu" if args.processor_only else "",
                 **({"models_dir": args.models} if args.models else {}))
    s.validate()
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
    netguard.install()  # (nothing but the engine's port on this computer)
    fresh = canned is None and args.server == "fresh"

    def before_pass(settings: Any) -> None:
        """A pass's beginning: the translation program started anew (--server fresh: the one before stopped and
        forgotten, `models.forget_engines`), then asked one line by a translator of its own - the model loaded, the
        server's slot holding the same prompt at every pass's start."""
        if fresh:
            models.forget_engines()
        make_translator(settings, seed=args.seed).translate_page([WARM_LINE])

    try:
        before_pass(s)  # (the model loaded before the readers, as the window loads it at its start)
        readers = Readers(s.models_dir, s.ocr_threads, settings=s)
        fed, rest = pages[:args.pages], pages[args.pages:]
        ctx = SimpleNamespace(state=state, settings=s, readers=readers, canned=canned, seed=args.seed, pages=fed,
                              turn_pages=rest[:args.turn_pages], turn_every=args.turn_every, timeout=args.timeout,
                              nvml=canned is None, before_pass=before_pass, ahead_anywhere=args.read_ahead_anywhere,
                              warm_anywhere=args.warm_anywhere)
        turns = args.turn_every > 0 and bool(ctx.turn_pages)
        if args.turn_every > 0 and not ctx.turn_pages and not args.control:
            print("no page of its own is left for the turns: no turns pass", flush=True)
        passes = plan(args.read_ahead, args.control, turns, args.arms, args.warm_cut)
        note = ""
        if canned is not None and any(a.name not in REPLAY_EXPERIMENTS for a in args.arms):
            note = " (the canned engine takes no flag: the arms E1 to E3 differ in the slot asked for alone)"
        print(f"{len(fed)} pages fed, {len(ctx.turn_pages)} for the turns; translator "
              f"{'canned ' + str(args.canned) + ' ms' if canned is not None else 'engine, server ' + args.server}"
              f"{note}{', processor only' if args.processor_only else ''}"
              f"{', warming anywhere' if args.warm_anywhere else ''}; "
              f"passes {', '.join(p[0] for p in passes)}; turns every {args.turn_every:g} s", flush=True)
        runs: dict[str, dict[str, Any]] = {}
        compared: dict[str, Any] = {}
        for name, mode, with_turns, arm, warm in passes:
            result = one_pass(ctx, name, mode, with_turns, arm, warm)
            _let_go()
            compared[name] = result.pop("_compare", None)
            runs[name] = result
            print(f"-- {name}: {result['wall_s']:.1f} s" + (" (timed out)" if result["timed_out"] else "")
                  + "; " + "; ".join(f"{k} {v}" for k, v in result["fed"].items()), flush=True)
            for said in result["summary"]:
                print("   " + said, flush=True)
        placement = str(getattr(readers, "placement", None))
        print(f"readers: {placement}", flush=True)
        report: dict[str, Any] = {"tool": "behind_replay", "pages": len(fed), "turn_pages": len(ctx.turn_pages),
                                  "turn_every_s": args.turn_every, "seed": args.seed, "control": args.control,
                                  "server": args.server if canned is None else None,
                                  "translator": f"canned {args.canned}" if canned is not None else "engine",
                                  "processor_only": args.processor_only, "warm_cut": args.warm_cut,
                                  "warm_anywhere": args.warm_anywhere,
                                  "read_ahead_anywhere": args.read_ahead_anywhere, "readers": placement,
                                  "arms": [{"label": a.label, "name": a.name, "flags": list(a.flags), "slots": a.slots}
                                           for a in args.arms], "runs": runs}
        # (what is compared: the control's two passes; each arm's plain pass against the base arm's; the warming off and
        # on; the read ahead off and on)
        if args.arms:
            pairs = [(f"base/{a.label}", "base-plain", f"{a.label}-plain") for a in args.arms]
        elif args.control:
            pairs = [("off/off (control)", "off-plain", "off-plain-again")]
        elif args.warm_cut in WARMS:
            pairs = [("warm off/on", "warm-off-plain", "warm-on-plain")]
        else:
            pairs = [("off/on", "off-plain", "on-plain")]
        said: list[tuple[str, dict[str, Any]]] = []
        for label, a, b in pairs:
            if compared.get(a) and compared.get(b):
                said.append((label, compare(compared[a], compared[b])))
        if said and not args.arms:
            report["identical"] = said[0][1]
        elif said:
            report["identical_arms"] = {label: same for label, same in said}
        print("")
        for row in table(runs):
            print(row)
        for label, same in said:
            for row in compare_lines(label, same):
                print(row)
        print("")
        for name, r in runs.items():
            for row in kinds_said(name, r.get("request_kinds") or {}) + warms_said(name, r):
                print(row)
        print("")
        for row in warm_table(runs):
            print(row)
        for name, r in runs.items():
            if r.get("page_on_show"):
                print("")
                for row in turns_said(name, r["page_on_show"]):
                    print(row)
        if args.out is not None:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(report, indent=1), encoding="utf-8")
        return 0
    finally:
        if canned is not None:
            canned.finish()
            canned.server.stop()
            undo()


if __name__ == "__main__":
    raise SystemExit(main())
