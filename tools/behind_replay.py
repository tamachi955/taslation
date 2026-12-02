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

    python tools/behind_replay.py --engine
    python tools/behind_replay.py --engine --control
    python tools/behind_replay.py --engine --control --server kept
    python tools/behind_replay.py --engine --pages 60 --turn-every 6 --out C:/Temp/behind.json
    python tools/behind_replay.py --engine --read-ahead on --turn-every 0 --series NAME
    python tools/behind_replay.py --canned 300 --pages 3 --ocr-runs-on cpu --turn-every 4 --turn-pages 1

NUMBERS ONLY: no reading, no translation, no page's name is printed or in the report (--out) - of a prompt and an
answer only a digest; the translations are compared in memory. The program's log, each pass's analysis log (numbers)
and its cache (the sample pages' translations, as the program stores them) go to the tool's state folder (made in the
computer's temporary folder unless --state), deleted at the end unless --keep-state. Not started while another
TASlation runs on this computer (exit code 3; --beside-a-running-one starts it all the same).

How to read it: the table's row a pass - "span s" the backlog's time from its first step's start to its last step's
end; "read", "ahead", "transl" the medians (ms) of a read from the frame, a read done ahead, a translation's own time;
"kept" the reads ahead taken up; "req beside/alone" the median ms of a request while a read ahead ran and else; "first
line ms" and "page ms" the turns' median/p90/max; "waits ms" the turns' waits for the step under way; "torch" and
"card" the peaks (MiB). Then whether the plain passes stored the very same translations, with the requests apart;
then for each turns pass the medians of a turn's parts and its five slowest turns. The JSON (--out) has every number,
every turn, every request apart, and each pass's summary of its "behind" lines (`analysis.behind_lines`).
"""

from __future__ import annotations

import argparse
import dataclasses
import functools
import hashlib
import json
import logging
import os
import queue
import shutil
import statistics
import sys
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, Sequence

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
    ``predicted_ms``)."""

    def __init__(self, translator: Any, where: Callable[[], dict[str, Any]]) -> None:
        self.calls: dict[int, tuple[tuple[str, ...], tuple[tuple[str, str], ...], tuple[str, ...] | None]] = {}
        self.requests: list[dict[str, Any]] = []
        self._where = where
        self._lock = threading.Lock()
        self._now = threading.local()  # (``call``: the call under way on this thread)
        self._n = 0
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

    def _request(self, real: Callable[..., Any], name: str) -> Callable[..., Any]:
        @functools.wraps(real)
        def request(prompt: Any, *args: Any, **kwargs: Any) -> Any:
            rec: dict[str, Any] = {"kind": name, **self._where(), "call": getattr(self._now, "call", None),
                                   "prompt": digest(prompt), "prompt_chars": len(prompt) if isinstance(prompt, str)
                                   else None, "seed": kwargs.get("seed"), "max_tokens": kwargs.get("max_tokens"),
                                   "t0": time.perf_counter(), "outcome": "answer"}
            with self._lock:
                rec["i"] = len(self.requests)
                self.requests.append(rec)
            try:
                answer = real(prompt, *args, **kwargs)
            except BaseException as e:
                rec["outcome"] = "cancelled" if type(e).__name__ == "Cancelled" else type(e).__name__
                raise
            finally:
                rec["t1"] = time.perf_counter()
            timings = dict(getattr(answer, "timings", None) or {})
            cached = getattr(answer, "cached", None)
            computed = getattr(answer, "computed", None)
            rec.update(answer=digest(getattr(answer, "text", "")), cache_n=cached, prompt_n=computed,
                       prompt_tokens=(int(cached or 0) + int(computed)) if computed is not None else None,
                       prompt_ms=_num(timings.get("prompt_ms")), predicted_ms=_num(timings.get("predicted_ms")),
                       predicted_n=timings.get("predicted_n"))
            return answer

        return request

    def call_list(self) -> list[tuple[Any, ...]]:
        return [self.calls[i] for i in sorted(self.calls)]


def stored_lines(cache: Any) -> dict[str, list[tuple[Any, str]]]:
    """The cache's page units by fingerprint: each bubble's box and text (in memory only)."""
    return {page.fingerprint: [(tuple(b.box), b.text) for b in page.bubbles] for page in cache.pages}


def compare_requests(a: Sequence[dict[str, Any]], b: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Two runs' requests to the server (`Recorder.requests`, the backlog's alone, in their order) side by side: every
    one apart - its prompt, seed or answer, or one run has none of that number -, each with its number, page and call,
    whether its prompt was the same (and both digests), both seeds, the prompt's tokens the server took from its cache
    and the prompt's length in both, whether the answer was the same, and why it is apart, the first reason found:
    "missing", "prompt" (an input of the request changed), "seed", "cache" (the same prompt and seed continued from
    another part of the server's cache) or "engine" (the same prompt, seed and cache, another answer); and how many of
    those the same took another part of the cache all the same (``cache_apart``)."""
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
            "first": rows[0] if rows else None, "rows": rows}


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
    head = (f"translations {label}: {'IDENTICAL' if same['identical'] else 'DIFFER'} ({same['differing']} of "
            f"{same['lines']} lines apart; requests {counts[0]}/{counts[1]}, {req.get('apart', 0)} apart, "
            f"{req.get('cache_apart', 0)} of the same ones from another part of the server's cache")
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
               lines: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each turn's parts (*shown*: the page jobs' records; *requests*: `Recorder.requests`; *lines*: the pass's
    analysis lines): what it met (``under_way``, `Backlog.doing` then, or "page" - the page job before - or "idle";
    ``ahead``: a read ahead running; ``in_flight``: a request of the backlog's in the server), the step under way's
    line (its step, how it ended, what came of its read ahead and the ms its end waited for that read,
    ``ahead_join_ms``), the ms from the turn to its job's start (``stop_ms``), from there to its first request
    (``read_ms``: its reading), that request's ms (``request_ms``), the server's own ms of it (``server_ms``: prompt and
    answer) and the rest (``queue_ms``: what it waited for - a request given up computed to its end, the connection),
    its tokens from the cache and the prompt's, the ms from the turn to its first line and to its end, and the page
    line's stages."""
    out: list[dict[str, Any]] = []
    for rec in shown:
        k = rec["turn"]
        mine = sorted((r for r in requests if r.get("who") == "page" and r.get("turn") == k),
                      key=lambda r: r["t0"])
        first = mine[0] if mine else None
        turned, wall = rec["turned"], rec["turned_wall"]
        in_flight = any(r.get("who") == "behind" and r["t0"] <= turned <= r.get("t1", float("inf"))
                        for r in requests)
        step = next((ln for ln in lines if ln.get("type") == "behind" and not ln.get("ahead")
                     and (_num(ln.get("t")) or float("inf")) <= wall <= (_num(ln.get("end")) or -1.0)), None)
        page = next((ln for ln in lines if ln.get("type") == "page" and rec.get("started_wall") is not None
                     and rec["started_wall"] - 5 <= (_num(ln.get("t")) or -1.0)
                     <= (rec.get("end_wall") or float("inf"))), None)
        server = None
        if first is not None and (first.get("prompt_ms") is not None or first.get("predicted_ms") is not None):
            server = round((first.get("prompt_ms") or 0.0) + (first.get("predicted_ms") or 0.0), 1)
        request_ms = _ms(first["t0"], first.get("t1")) if first is not None else None
        out.append({"turn": k, "under_way": rec.get("under_way"), "ahead": bool(rec.get("ahead")),
                    "in_flight": in_flight,
                    "step": step.get("step") if step else None, "step_did": step.get("did") if step else None,
                    "ahead_read": step.get("ahead_read") if step else None,
                    "ahead_join_ms": step.get("ahead_wait_ms") if step and step.get("ahead_read") else None,
                    "stop_ms": _ms(turned, rec.get("started")),
                    "read_ms": _ms(rec.get("started"), first["t0"]) if first is not None else None,
                    "request_ms": request_ms, "server_ms": server,
                    "queue_ms": round(request_ms - server, 1) if request_ms is not None and server is not None
                    else None,
                    "cache_n": first.get("cache_n") if first else None,
                    "prompt_tokens": first.get("prompt_tokens") if first else None,
                    "first_line_ms": _ms(turned, rec.get("first")), "page_ms": _ms(turned, rec.get("end")),
                    "cancelled": bool(rec.get("cancelled")),
                    "stages": dict(page.get("stages") or {}) if page else None})
    return out


PARTS = ("stop_ms", "read_ms", "request_ms", "queue_ms", "first_line_ms", "page_ms")


def turn_summary(parts: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """The turns' parts (`turn_parts`) in numbers: each part's spread, and by what the turn met (``under_way``, with
    "+ahead" where a read ahead ran) the count and the spreads of the stop and of the first line."""
    out: dict[str, Any] = {key: spread([p[key] for p in parts if p.get(key) is not None]) for key in PARTS}
    out["in_flight"] = sum(1 for p in parts if p.get("in_flight"))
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
    """The *n* slowest turns to their first line, each with its parts."""
    def f(v: Any) -> str:
        return "-" if v is None else f"{v:.0f}"

    slow = sorted((p for p in parts if p.get("first_line_ms") is not None), key=lambda p: -p["first_line_ms"])[:n]
    return [f"  turn {p['turn']:2d}: first line {f(p['first_line_ms'])} ms = stop {f(p['stop_ms'])} "
            f"(met {p.get('under_way') or 'idle'}{'+ahead' if p.get('ahead') else ''}"
            f"{', a request in the server' if p.get('in_flight') else ''}"
            f"{', join ' + f(p['ahead_join_ms']) if p.get('ahead_join_ms') is not None else ''}) + read "
            f"{f(p['read_ms'])} + first request {f(p['request_ms'])} (server {f(p['server_ms'])}, waited "
            f"{f(p['queue_ms'])}, cache {p.get('cache_n')}/{p.get('prompt_tokens')}) + lettering" for p in slow]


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
def one_pass(ctx: SimpleNamespace, name: str, mode: str, turns: bool) -> dict[str, Any]:
    """One pass *name* (see the module's docstring): the read ahead *mode*, with *turns* or not; a pipeline, a cache,
    a translator and a backlog of its own over the tool's readers and engine (``ctx.before_pass`` first: the server
    started anew, its model loaded), the pages fed, the turns made, until the backlog is done; its numbers."""
    from taslation import analysis
    from taslation import backlog as backlog_mod
    from taslation.cache import CacheStore
    from taslation.messages import Cancelled
    from taslation.pipeline import Pipeline, keeps_answered, turn_away
    from taslation.translate.models import make_translator

    folder = ctx.state / name
    folder.mkdir(parents=True, exist_ok=True)
    s = dataclasses.replace(ctx.settings, behind_read_ahead=mode)
    before = getattr(ctx, "before_pass", None)
    if before is not None:
        before(s)
    if ctx.canned is not None:
        with ctx.canned.server.lock:
            ctx.canned.server.lines = 0  # (the same answers for the same requests in every pass)
    translator = make_translator(s, seed=ctx.seed)
    cache = CacheStore(folder / "cache").open("behind-replay", "replay", s.target_language)
    pipeline = Pipeline(s, ocr=ctx.readers, translator=translator, cache=cache)
    pipeline.set_margins((0, 0, 0, 0))  # (the page images are the whole capture)
    window = Window(pipeline, s)
    analysis.start(folder, "on")
    b = backlog_mod.backlog_of(window)  # (as the worker makes it at the first page job: `tracking_for`)
    assert b is not None
    stop = threading.Event()
    worker = threading.Thread(target=_worker, args=(window,), name="behind-replay-worker", daemon=True)
    pump = threading.Thread(target=_pump, args=(window, stop), name="behind-replay-pump", daemon=True)
    shown: list[dict[str, Any]] = []
    on_show: dict[str, Any] = {}
    fed: dict[str, int] = {}
    fed_at: dict[int, int] = {}  # (a screen's number -> its place among the pages fed)

    def where() -> dict[str, Any]:
        """Who asks now: a page job (its turn), else the backlog's step (the page it works on)."""
        turn = on_show.get("turn")
        if turn is not None:
            return {"who": "page", "turn": turn}
        facts = getattr(getattr(getattr(b, "_line", None), "page", None), "facts", None) or {}
        screen = facts.get("screen")
        return {"who": "behind", "page": fed_at.get(int(screen)) if isinstance(screen, int) else None}

    recorder = Recorder(translator, where)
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
                           "gpu": {"torch_start_mib": torch_start, "torch_peak_mib": torch_peak,
                                   "card_used_before_mib": card.before, "card_used_peak_mib": card.peak},
                           "summary": analysis.behind_lines(lines)}
    if turns:
        parts = turn_parts(sorted(shown, key=lambda r: r["turn"]), recorder.requests, lines)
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
           + f"; a request of the backlog's in the server at {parts.get('in_flight', 0)} turns"]
    for kind, d in (parts.get("by_under_way") or {}).items():
        out.append(f"  met {kind}: {d['n']} turns, stop {mpm(d.get('stop_ms'))}, first line "
                   f"{mpm(d.get('first_line_ms'))}")
    return out + turn_rows(show.get("turns_each") or [])


def plan(read_ahead: str, control: bool, turns: bool) -> list[tuple[str, str, bool]]:
    """The passes in their order: (name, read ahead, turns or not). --control: the plain pass twice, off."""
    if control:
        return [("off-plain", "off", False), ("off-plain-again", "off", False)]
    modes = MODES if read_ahead == "both" else (read_ahead,)
    return [(f"{mode}-{'turns' if t else 'plain'}", mode, t) for mode in modes for t in ([False, True] if turns
                                                                                       else [False])]


# ------------------------------------------------------------------ the run
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 epilog=__doc__[__doc__.index("    python"):],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", action="store_true",
                    help="TASlation's own translation program (llama-server, started for the run, stopped at its end)")
    ap.add_argument("--canned", type=int, default=0, metavar="MS",
                    help="a canned engine answering each line after MS ms (tools/canned_engine.py), no model")
    ap.add_argument("--pages", type=int, default=40, help="the pages fed to the backlog (default 40)")
    ap.add_argument("--series", default="", help="the sample set's series to take them from (default: all, in order)")
    ap.add_argument("--read-ahead", default="both", choices=("off", "on", "both"))
    ap.add_argument("--control", action="store_true",
                    help="the plain pass twice with the read ahead off, compared as off and on are (no turns pass)")
    ap.add_argument("--server", default="fresh", choices=("fresh", "kept"),
                    help="--engine: the translation program started anew before each pass (fresh, the default) or one "
                         "for the whole run (kept)")
    ap.add_argument("--turn-every", type=float, default=6.0, metavar="S",
                    help="a page on show every S seconds in the turns pass (default 6; 0: no turns pass)")
    ap.add_argument("--turn-pages", type=int, default=40, help="the pages of their own for the turns (default 40)")
    ap.add_argument("--seed", type=int, default=7, help="the translator's sampling seed (default 7)")
    ap.add_argument("--timeout", type=float, default=1800.0, help="a pass's seconds at the most (default 1800)")
    ap.add_argument("--ocr-runs-on", default="auto", choices=("auto", "cpu", "gpu"))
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
    args = ap.parse_args(argv)
    if args.canned < 0 or bool(args.engine) == bool(args.canned):
        raise SystemExit("one translator: --engine (TASlation's own translation program) or --canned MS")
    if args.pages < 1 or args.turn_pages < 0 or args.turn_every < 0:
        raise SystemExit("--pages 1 or more; --turn-pages and --turn-every 0 or more")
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
                              nvml=canned is None, before_pass=before_pass)
        turns = args.turn_every > 0 and bool(ctx.turn_pages)
        if args.turn_every > 0 and not ctx.turn_pages and not args.control:
            print("no page of its own is left for the turns: no turns pass", flush=True)
        passes = plan(args.read_ahead, args.control, turns)
        print(f"{len(fed)} pages fed, {len(ctx.turn_pages)} for the turns; translator "
              f"{'canned ' + str(args.canned) + ' ms' if canned is not None else 'engine, server ' + args.server}; "
              f"passes {', '.join(p[0] for p in passes)}; turns every {args.turn_every:g} s", flush=True)
        runs: dict[str, dict[str, Any]] = {}
        compared: dict[str, Any] = {}
        for name, mode, with_turns in passes:
            result = one_pass(ctx, name, mode, with_turns)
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
                                  "readers": placement, "runs": runs}
        pair = ("off-plain", "off-plain-again") if args.control else ("off-plain", "on-plain")
        if compared.get(pair[0]) and compared.get(pair[1]):
            report["identical"] = compare(compared[pair[0]], compared[pair[1]])
        print("")
        for row in table(runs):
            print(row)
        if "identical" in report:
            for row in compare_lines("off/off (control)" if args.control else "off/on", report["identical"]):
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
