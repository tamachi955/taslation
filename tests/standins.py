"""What the tests of the window's part on X11 and on macOS share of their stand-ins (tests/test_x11_desktop.py,
tests/test_macos_desktop.py, the tests that read the stand-in viewers those start, tests/test_macos_layer.py's child and
tests/test_cross_system_export.py's measurement): a child Python of the test's own running a script given on its command
line (`start_child`), its answers - one line of JSON each - read as they come (`_line`), its error output in a file of
the test's that a failure tells, and its end; the wait for what the window manager or the window server does in its own
time (`_until`), and for a moment no frame of a window came (`quiet_count`); and the stand-in viewer's colours (red, its
right half blue; green once recoloured or for a cover) with the way its pictures are judged (`_halves`, `_close`). Each
system keeps its own stand-in script and the way it finds the stand-in's window: X11's script is told of its visibility
and goes full screen, macOS's reads its commands without blocking Tk, keeps what it was typed and moves - nothing of
them is shared."""

from __future__ import annotations

import json
import os
import select
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Callable

import numpy as np

RED, BLUE, GREEN = (250, 50, 50), (50, 50, 250), (50, 250, 50)


def _until(check, seconds: float = 8.0) -> bool:
    """Whether *check* comes true within *seconds* (the window manager and the compositing manager act in their own
    time)."""
    end = time.monotonic() + seconds
    while True:
        if check():
            return True
        if time.monotonic() > end:
            return False
        time.sleep(0.05)


def quiet_count(count: Callable[[], int | None], fresh: Callable[[int], bool], seconds: float = 8.0) -> int | None:
    """The count of a window's frames (*count*: `stream.count` of it) at a moment no frame came while the desktop's
    `fresh_frame` (*fresh*, of a count) was asked of it - the count the same before and after the question -, where
    its answer must be False: no frame is newer than the newest. Every answer True must have come with a frame newer
    than the count asked of (the count gone past it after the question), whatever the moment. None where no such moment
    came within *seconds*. A window draws in its own time - one just shown does: in ci/linux-66 the stand-in's stream
    on macOS took a frame between a count read after its first and the question -, so that "none newer than the
    newest" is asked where no frame came in between, not of a count that a frame came after."""
    end = time.monotonic() + seconds
    while True:
        before = count()
        said = before is not None and fresh(before)
        after = count()
        assert not said or (before is not None and after is not None and after > before), (before, after)
        if before is not None and after == before:
            return before
        if time.monotonic() > end:
            return None
        time.sleep(0.05)


def _line(proc: subprocess.Popen, told, seconds: float = 30.0) -> dict:
    """The stand-in's next answer (one line of JSON); *told*() says why there is none: its exit code (None: it runs)
    and the end of its error output."""
    ready, _, _ = select.select([proc.stdout], [], [], seconds)
    assert ready, f"the stand-in said nothing in {seconds:.0f} s: {told()}"
    line = proc.stdout.readline()
    assert line, f"the stand-in ended: {told()}"
    return json.loads(line)


def start_child(script: str, args: list[str], errors: Path, quit_s: float = 10.0, **popen) -> SimpleNamespace:
    """A child Python of the test's running *script* with *args* (`proc`, `pid`), its commands on its stdin and its
    answers on its stdout, its error output in the file *errors*. `send` gives it a command and takes its answer
    (`_line`), `told` says what a failure needs (its exit code, $DISPLAY and the end of its error output), `stop` asks
    it to quit and kills it when it has not ended within *quit_s*, its pipes and *errors* closed. *popen*: more of
    `subprocess.Popen`'s arguments (an environment, a folder). Its first answer is the caller's to read."""
    error_file = errors.open("w+", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, "-c", script, *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=error_file, text=True, encoding="utf-8", **popen)

    def told() -> str:
        error_file.flush()
        error_file.seek(0)
        return (f"exit code {proc.poll()}, DISPLAY={os.environ.get('DISPLAY')!r}, its error output: "
                f"{error_file.read()[-4000:]!r}")

    def send(command: str) -> dict:
        proc.stdin.write(command + "\n")
        proc.stdin.flush()
        return _line(proc, told)

    def stop() -> None:
        try:
            proc.stdin.write("quit\n")
            proc.stdin.flush()
            proc.wait(quit_s)
        except (OSError, subprocess.TimeoutExpired):
            proc.kill()
            proc.wait(5)
        for pipe in (proc.stdin, proc.stdout, error_file):
            try:
                pipe.close()
            except OSError:  # (the stand-in gone first: what was left to write goes nowhere)
                pass

    return SimpleNamespace(proc=proc, pid=proc.pid, send=send, told=told, stop=stop)


def _colour(pixels: np.ndarray) -> tuple[int, ...]:
    return tuple(int(v) for v in pixels.reshape(-1, 3).mean(0).round())


def _close(found: tuple[int, ...], want: tuple[int, int, int]) -> bool:
    return all(abs(a - b) <= 12 for a, b in zip(found, want))


def _halves(image) -> tuple[tuple[int, ...], tuple[int, ...]]:
    a = np.asarray(image)
    middle = a.shape[1] // 2
    return _colour(a[:, : middle - 6]), _colour(a[:, middle + 6:])
