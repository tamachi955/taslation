"""The program's side of the OCR readers on the graphics card through ggml (`taslation.ocr.ggml`): the helper
processes (`helper`) started, asked, watched and ended.

When (`possible`, `device`): on Windows, where the engine folder holds ``ggml-vulkan.dll`` and Vulkan finds a graphics
card there or an integrated GPU, and where torch has no GPU - which is the caller's to know (`taslation.ocr.place`).
A computer whose torch has one never starts a helper.

How: a `Helper` is the program's own Python running ``taslation.ocr.ggml.helper`` without a window, its standard
input and output anonymous pipes that carry `wire`'s frames, its standard error read into the debug log
(`ERROR_LINES` lines at the most). `EXACT` computes charspot and CPT, `FAST` nar, `PAGE` the page's models
(`helper`'s docstring says why three).
Each ends with the program, however the program ends: at its exit (`close_all`), by the job object Windows closes with
the last handle of a process that is gone, and by its input's end.

What fails, fails quickly and once: every exchange has a deadline (`READ_S`, `LOAD_S`, `START_S`) after which the
helper is ended by a thread that watches (`Helper._watch`), and an answer that does not come, is no frame, is another
exchange's or says an error is a `HelperFailed` - a RuntimeError, the exception that `place.DeviceModels.run` takes to
the processor for the rest of the session, reading that crop there at once. A helper that failed is not started again.

`SWITCH`, an environment variable, is for the tests and the developer's tools: "off" starts no helper ever, "cpu"
computes on ggml's processor backend instead of a GPU."""

from __future__ import annotations

import atexit
import logging
import os
import subprocess
import sys
import threading
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

from . import wire
from .helper import CHARSPOT, CPT, EXACT, FAST, LAMA, LAYOUT, NAR, NO_HALF_FLOATS, PAGE, SWITCHES
from .lib import CPU, VULKAN, Device

LOG = logging.getLogger(__name__)

SWITCH = "TASLATION_OCR_GGML"
START_S = 30.0  # s: a helper's start until it says its device (Python, numpy, the DLLs, the driver)
LOAD_S = 60.0  # s: a network's weights from the disk to the device, or a pass that may compile
READ_S = 10.0  # s: a read (some 60 ms; more while the translation program computes on the same card)
STOP_S = 1.0  # s: a helper's own end once its input is closed
ERROR_LINES, ERROR_CHARS = 200, 300  # of a helper's standard error in the debug log
CLOSED = "closed"  # (`Helper.failed` of one the program ended itself: another may take its place)
NETWORKS = {CHARSPOT: EXACT, CPT: EXACT, NAR: FAST, LAYOUT: PAGE, LAMA: PAGE}


class HelperFailed(RuntimeError):
    """A helper did not start, did not answer in time, ended, or said an error."""


def switched() -> str:
    return os.environ.get(SWITCH, "").strip().lower()


def environment(kind: str) -> dict[str, str]:
    """The environment of the helper *kind*: this process's with `SWITCHES`, ggml-vulkan told not to compute in half
    floats for `EXACT` and `PAGE`."""
    # (PYTHONSAFEPATH would keep the program's folder, the helper's working folder, off its path)
    env = {name: value for name, value in os.environ.items() if name.upper() not in (NO_HALF_FLOATS, "PYTHONSAFEPATH")}
    env.update(SWITCHES)
    if kind != FAST:
        env[NO_HALF_FLOATS] = "1"
    env["OPENBLAS_NUM_THREADS"] = "1"  # (numpy's products there are small: no threads waiting for them)
    return env


def _python() -> str:
    """This program's Python, as python.exe beside the window's pythonw.exe."""
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe" and (exe.parent / "python.exe").is_file():
        return str(exe.parent / "python.exe")
    return str(exe)


def command(folder: Path | str, backend: str) -> list[str]:
    return [_python(), "-m", "taslation.ocr.ggml.helper", backend, str(folder)]


class Helper:
    """One helper process (*kind*: `EXACT`, `FAST` or `PAGE`) on the DLLs of *folder*. `device` waits for
    its start; `ask` is one exchange, one at a time, from any thread."""

    def __init__(self, kind: str, folder: Path | str, backend: str = VULKAN, arguments: Sequence[str] | None = None):
        from ...config import REPO_DIR

        self.kind = kind
        self.failed = ""  # why it is of no more use
        self.networks: set[str] = set()
        self._lock = threading.Lock()
        self._number = 0
        self._device: Device | None = None
        self._late = False  # ended by `_watch`
        self._until: float | None = None  # when the exchange under way is given up (`time.monotonic`)
        self._busy = threading.Event()
        self._job: Any = None
        try:
            self._process = subprocess.Popen(
                list(arguments or command(folder, backend)), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, bufsize=0, cwd=str(REPO_DIR), env=environment(kind),
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError as e:
            raise HelperFailed(f"the helper could not be started ({type(e).__name__})") from None
        if sys.platform == "win32":
            from ...osys.winprocs import Job

            self._job = Job(self._process)
        self._begun = time.monotonic()
        threading.Thread(target=self._errors, name=f"taslation-ocr-{kind}-log", daemon=True).start()
        threading.Thread(target=self._watch, name=f"taslation-ocr-{kind}-watch", daemon=True).start()

    # ------------------------------------------------------------------ the threads beside it
    def _errors(self) -> None:
        """Its standard error read to its end, whatever comes, the first `ERROR_LINES` lines into the debug log."""
        stream, count = self._process.stderr, 0
        try:
            for line in iter(lambda: stream.readline(4096), b""):
                count += 1
                if count <= ERROR_LINES:
                    LOG.debug("ocr helper %s: %s", self.kind, line.decode("utf-8", "replace").rstrip()[:ERROR_CHARS])
        except (OSError, ValueError):
            pass

    def _watch(self) -> None:
        """The process ended where an exchange is past its deadline: the read it waits in then sees the pipe's end."""
        while not self.failed:
            self._busy.wait()
            until = self._until
            if until is None:
                time.sleep(0.05)
            elif time.monotonic() < until:
                time.sleep(min(0.1, max(0.0, until - time.monotonic())))
            elif until is self._until:
                self._late = True
                self._end()
                return

    # ------------------------------------------------------------------ exchanges
    def _exchange(self, seconds: float, request: tuple[str, dict[str, Any], Sequence[np.ndarray]] | None
                  ) -> tuple[str, dict[str, Any], list[np.ndarray]]:
        """(under `_lock`) *request* written, if any, and the next frame read, within *seconds*."""
        if self.failed:
            raise HelperFailed(self.failed)
        self._until = time.monotonic() + seconds
        self._busy.set()
        try:
            if request is not None:
                self._number += 1
                wire.write(self._process.stdin, self._number, *request)
            number, kind, values, arrays = wire.read(self._process.stdout)
            if number != self._number:
                raise wire.BadFrame("an answer to another request")
            if kind == "error":
                raise HelperFailed(str(values.get("error", ""))[:ERROR_CHARS])
            return kind, values, arrays
        except (HelperFailed, wire.BadFrame, wire.Closed, OSError, ValueError) as e:
            why = f"no answer within {seconds:g} s" if self._late else str(e) or type(e).__name__
            self._fail(why)
            raise HelperFailed(why) from None
        finally:
            self._until = None
            if not self.failed:
                self._busy.clear()

    def device(self) -> Device:
        """The device it computes on, once it has said so."""
        with self._lock:
            if self._device is None:
                left = max(0.1, START_S - (time.monotonic() - self._begun))
                kind, values, _ = self._exchange(left, None)
                try:
                    self._device = Device(str(values["name"])[:100], bool(values["integrated"]),
                                          int(values["total_mib"]))
                except (KeyError, TypeError, ValueError):
                    self._fail("no device was said")
                    raise HelperFailed(self.failed) from None
            return self._device

    def ask(self, kind: str, values: dict[str, Any], arrays: Sequence[np.ndarray] = (), seconds: float = READ_S
            ) -> tuple[dict[str, Any], list[np.ndarray]]:
        """One request and its answer; `HelperFailed` for anything else."""
        self.device()
        with self._lock:
            _, answer, back = self._exchange(seconds, (kind, values, arrays))
            return answer, back

    # ------------------------------------------------------------------ its end
    def _fail(self, why: str) -> None:
        if not self.failed:
            self.failed = why or "it failed"
            LOG.info("the OCR helper %s ended: %s", self.kind, self.failed)
        self._end()

    def _end(self) -> None:
        if self._job is not None:
            self._job.close()  # (and with it whatever the process started: a virtual environment's python.exe does)
        try:
            self._process.kill()
        except OSError:
            pass

    def close(self) -> None:
        """Its input closed, on which it ends by itself, and ended after `STOP_S` if it has not - or at once where an
        exchange is under way, a read or a shape being readied, which nobody waits for any more."""
        free = self._lock.acquire(blocking=False)
        try:
            if not self.failed:
                self.failed = CLOSED
            self._busy.set()  # (the watching thread sees it)
            if free:
                try:
                    self._process.stdin.close()
                    self._process.wait(STOP_S)
                except (OSError, ValueError, subprocess.TimeoutExpired):
                    pass
            self._end()
        finally:
            if free:
                self._lock.release()


class Network:
    """A reader's network in a helper: what `place.DeviceModels` holds as that reader's copy on the GPU."""

    def __init__(self, helper: Helper, network: str, folder: Path | str):
        self.helper, self.name = helper, network
        self.readied = False  # the usual shapes are being readied, or are (`ready`)
        self.sizes, _ = helper.ask("load", {"network": network, "folder": str(folder), "half": helper.kind == FAST},
                                   seconds=LOAD_S)
        helper.networks.add(network)

    def read(self, *arrays: np.ndarray, seconds: float = READ_S, **values: Any) -> list[np.ndarray]:
        return self.helper.ask("read", {"network": self.name, **values}, arrays, seconds)[1]

    def warm(self, *sizes: int) -> None:
        self.sizes, _ = self.helper.ask("warm", {"network": self.name, "sizes": list(sizes)}, seconds=LOAD_S)

    def wake(self, stages: int) -> None:
        """(the layout model's) Work that keeps the card ready (`layout.Layout.wake`)."""
        self.helper.ask("wake", {"stages": stages})

    def close(self) -> None:
        """No more reads by it; its helper ends with the last network it holds."""
        self.helper.networks.discard(self.name)
        if not self.helper.networks:
            self.helper.close()


# ------------------------------------------------------------------ this session's helpers
_lock = threading.RLock()
_helpers: dict[str, Helper] = {}
_folder: Path | None = None  # the engine folder the GPU was found with
_found: Device | None = None
_asked = False


def engine_folder(settings: Any) -> Path | None:
    """The folder with the DLLs a helper loads (`llama_server.find_engine`'s), None without them."""
    from ... import llama_server
    from ...config import REPO_DIR

    exe = llama_server.find_engine(REPO_DIR, getattr(settings, "engine_path", "") or None)
    if exe is None:
        return None
    needed = ["ggml-base.dll", "ggml.dll"] + ([llama_server.VULKAN_DLL] if switched() != CPU else [])
    return exe.parent if all((exe.parent / name).is_file() for name in needed) else None


def possible(settings: Any) -> bool:
    """Whether a helper may be started for *settings*, by the system and the files alone."""
    return sys.platform == "win32" and switched() != "off" and engine_folder(settings) is not None


def device(settings: Any) -> Device | None:
    """The GPU the helpers compute on, None without one: asked once a session, of the `EXACT` helper, which stays for
    the readers (`let_go` ends it where none reads there)."""
    global _asked, _folder, _found
    if not possible(settings):
        return None
    with _lock:
        if not _asked:
            _asked, _folder = True, engine_folder(settings)
            try:
                _found = _helper(EXACT).device()
            except HelperFailed as e:
                LOG.info("no GPU for the OCR readers through Vulkan (%s): on the processor", e)
            else:
                LOG.info("the GPU for the OCR readers through Vulkan: %s, %d MiB%s", _found.name, _found.total_mib,
                         ", integrated" if _found.integrated else "")
        return _found


def nvidia() -> bool:
    """Whether the GPU found is NVIDIA's, by the name its driver gives it."""
    return _found is not None and "NVIDIA" in _found.name.upper()


def found() -> Device | None:
    """`device`'s answer, None before it was asked."""
    return _found


def _helper(kind: str) -> Helper:
    with _lock:
        helper = _helpers.get(kind)
        if helper is None or helper.failed == CLOSED:
            if _folder is None:
                raise HelperFailed("the engine folder has no ggml libraries")
            helper = _helpers[kind] = Helper(kind, _folder, CPU if switched() == CPU else VULKAN)
        return helper


def start(networks: Sequence[str]) -> None:
    """The helpers of *networks* started, not waited for: they ready themselves beside each other."""
    for kind in dict.fromkeys(NETWORKS[n] for n in networks):
        try:
            _helper(kind)
        except HelperFailed:
            pass  # (`network` meets it again)


def network(name: str, folder: Path | str) -> Network:
    """The reader *name*'s network of the model in *folder*, loaded into its helper."""
    return Network(_helper(NETWORKS[name]), name, folder)


def usual() -> list[tuple[str, tuple[int, ...]]]:
    """The shapes a page's crops usually have, by network, for `Network.warm`: the grids of crops at most 8 times as
    tall as wide or as wide as tall (`charspot.graph_grids`), the most patches first (the graphs' working memory then
    grows once), and tails of up to 32 characters."""
    from ..charspot import ASPECT, BUDGET, CELL, GRAPH_CHARS, graph_grids

    def largest_first(grids: list[tuple[int, int]]) -> list[tuple[int, int]]:
        return sorted(grids, key=lambda g: -g[0] * g[1])

    shapes = [(CHARSPOT, (h * CELL, w * CELL)) for h, w in largest_first(graph_grids(BUDGET, ASPECT))]
    shapes += [(CHARSPOT, (n,)) for n in range(GRAPH_CHARS, 0, -1)]
    return shapes + [(NAR, grid) for grid in largest_first(graph_grids(324, ASPECT))]


def ready(shapes: Sequence[tuple[Network, tuple[int, ...]]]) -> None:
    """(a thread of its own, behind the reads) Each network's pass over an empty crop of each shape. A helper that
    fails or is closed meanwhile ends it; the next read meets that."""
    began = time.perf_counter()
    try:
        for net, sizes in shapes:
            if not net.helper.failed:
                net.warm(*sizes)
    except HelperFailed:
        return
    LOG.info("the OCR readers' usual shapes were readied on the GPU in %.1f s", time.perf_counter() - began)


def let_go() -> None:
    """The readers' helpers that hold no network ended."""
    with _lock:
        for helper in _helpers.values():
            if helper.kind != PAGE and not helper.networks and not helper.failed:
                helper.close()


def close_all() -> None:
    """Every helper ended (the program's exit), and the GPU asked for anew by the next session (the tests). A thread
    that still waits for one to start is not waited for."""
    global _asked, _folder, _found
    free = _lock.acquire(timeout=STOP_S)
    try:
        for helper in list(_helpers.values()):
            helper.close()
        _helpers.clear()
        _asked, _folder, _found = False, None, None
    finally:
        if free:
            _lock.release()


atexit.register(close_all)
