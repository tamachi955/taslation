"""What the right side pane knows of the screens turned past in normal reading, no Tk (`ui.side` keeps it on the
window, `ui.seethrough.right_rows` says it): the screens (`SideModel`), each with its two stages - reading the text and
the translation - from the engine's ``page_stage`` events, the screen on show (``page_on_show``) and the backlog's
totals and order of work (``backlog``); the mark each screen gets (`Screen.mark`), counted for the pane's lines
(`SideModel.counts`); and the pages in play for the pane's column (`SideModel.stack`): the pages behind the reader in
the backlog's order of work, each with its small picture (``page_thumb``) and, while it is translated, its lines done
(``page_progress``). Memory only: a picture is held while its page is in play and dropped as it leaves (`prune`)."""

from __future__ import annotations

import bisect
from dataclasses import dataclass, field
from typing import Any

from .. import fingerprint as fp

MERGED = "merged"  # read "merged": a screen that went by was taken all the same, under another seq: its own goes
SIDE_STAGES = ("read", "translate")  # normal reading has no erase of its own: a page is erased as it is shown
STATES = ("waiting", "working", "done", "failed", "skipped", "missed")
MARKS = ("done", "working", "waiting", "failed", "missed")  # a screen's mark, by its stages (`Screen.mark`)
LINGER_S = 2.5  # the column of the pages in play stays so long with each page behind done, then goes (`stack`)


# ------------------------------------------------------------------ the state
@dataclass
class Screen:
    """A screen turned past (one page, or a spread: what is captured and cached as one): its number in the order of
    first sight, its fingerprint as the engine told it, and its two stages."""

    seq: int
    fingerprint: str = ""
    stages: dict[str, str] = field(default_factory=lambda: {s: "waiting" for s in SIDE_STAGES})
    thumb: Any = None  # (its small picture, ``page_thumb``: held while it is in play, `SideModel.prune`)
    progress: tuple[int, int] | None = None  # (its lines done of those its translation behind asks for: done, total)

    @property
    def mark(self) -> str:
        """The screen's mark: "missed" (it went by before it could be caught; or it was on show, turned past and not
        caught - its read done, its translation "missed": it is read when shown again), "working" (a stage under way,
        or the translation begun - some lines answered and kept - and not finished), "failed", "done" (translated, or
        with nothing to translate), "waiting" (caught, its work to come)."""
        read, translate = self.stages["read"], self.stages["translate"]
        if read == "missed":
            return "missed"
        if "working" in (read, translate):
            return "working"
        if "failed" in (read, translate):
            return "failed"
        if translate in ("done", "skipped") or read == "skipped":
            return "done"
        if translate == "missed":
            return "missed"
        return "waiting"

    def state(self, stage: str) -> str:
        """A stage's state: the translation of a screen that went by too fast is not caught either (nothing waits for
        it until the person turns back to it)."""
        state = self.stages[stage]
        if stage == "translate" and state == "waiting" and self.stages["read"] == "missed":
            return "missed"
        return state


@dataclass
class Backlog:
    """The backlog's totals as the engine last told them (``backlog``): the screens caught and not done yet, the lines
    still to translate of those read, whether the work is paused (Auto off, Stop, the model released), and how many
    screens went by too fast to be caught (or were not caught: over the caps), not caught or done since."""

    pages: int = 0
    lines: int = 0
    paused: bool = False
    dropped: int = 0
    queue: tuple[int, ...] = ()  # (the screens caught, in the order of work)
    sight: tuple[int, ...] = ()  # (those of them caught on sight)


@dataclass(frozen=True)
class InPlay:
    """A page of the right pane's column (`SideModel.stack`): its screen's number, its picture (None: none yet), its
    state ("working", "waiting", "done", "failed"), its lines done of its lines where they are known (0 of 0: not),
    whether it is the page on show and whether it was caught on sight."""

    seq: int | None
    thumb: Any
    state: str
    done: int = 0
    total: int = 0
    front: bool = False
    provisional: bool = False

    def __repr__(self) -> str:  # (its picture never in a log)
        return (f"InPlay({self.seq}, {self.state}, {self.done}/{self.total}"
                f"{', front' if self.front else ''}{', on sight' if self.provisional else ''})")


class SideModel:
    """The screens of normal reading, by their number (``seq``, the order of first sight), the screen on show, and the
    backlog. Events may come in any order; the latest one for a stage wins. Memory only, dropped with the book
    (`clear`)."""

    def __init__(self) -> None:
        self.screens: dict[int, Screen] = {}
        self.order: list[int] = []
        self.on_show: int | None = None
        self.backlog = Backlog()
        self.finished: list[int] = []  # (the pages behind that left the order of work since it was last empty)
        self.calm_since: float | None = None  # (when the order of work became empty with pages finished in it)

    def __len__(self) -> int:
        return len(self.order)

    def clear(self) -> None:
        self.screens.clear()
        self.order.clear()
        self.on_show = None
        self.backlog = Backlog()
        self.finished.clear()
        self.calm_since = None

    def update(self, seq: Any, fingerprint: Any = "", stage: Any = None, state: Any = None) -> bool:
        """One ``page_stage`` event; True when it brought a screen not seen before. A stage or a state it does not
        know changes nothing but the screen's being there ("erase" among them: normal reading has none); read
        "merged" takes a placeholder away (the screen is there under another number)."""
        try:
            seq = int(seq)
        except (TypeError, ValueError):
            return False
        if stage == "read" and state == MERGED:
            if self.screens.pop(seq, None) is not None:
                self.order.remove(seq)
                if self.on_show == seq:
                    self.on_show = None
                if seq in self.finished:
                    self.finished.remove(seq)
            return False
        screen = self.screens.get(seq)
        new = screen is None
        if screen is None:
            screen = self.screens[seq] = Screen(seq)
            bisect.insort(self.order, seq)
        if fingerprint and not screen.fingerprint:
            screen.fingerprint = str(fingerprint)
        if stage in SIDE_STAGES and state in STATES:
            screen.stages[stage] = state
            if stage == "translate" and state != "working":
                screen.progress = None  # (its lines done: the step's while it is under way)
        return new

    def renumbered(self, seq: Any, fingerprint: Any, within: int) -> bool:
        """Whether *fingerprint* told for the screen *seq* is another screen's than the one known under that number:
        the engine numbers the screens of another book from 1 again (the window then starts afresh: `ui.side`)."""
        try:
            screen = self.screens.get(int(seq))
        except (TypeError, ValueError):
            return False
        if screen is None or not screen.fingerprint or not fingerprint:
            return False
        try:
            return fp.hamming(screen.fingerprint, str(fingerprint)) > max(0, int(within))
        except (TypeError, ValueError):
            return screen.fingerprint != str(fingerprint)

    def show(self, seq: Any) -> bool:
        """The screen on show (``page_on_show``; None: none of the book's); whether that changed. The picture of the
        page it replaces goes unless that page is behind the reader in the column."""
        try:
            seq = None if seq is None else int(seq)
        except (TypeError, ValueError):
            seq = None
        if seq == self.on_show:
            return False
        self.on_show = seq
        if seq in self.finished:
            self.finished.remove(seq)
        self.prune()
        return True

    def set_backlog(self, pages: Any, lines: Any, paused: Any, dropped: Any, now: float = 0.0, queue: Any = (),
                    sight: Any = ()) -> bool:
        """The backlog's totals and its order of work (``backlog``); whether they changed. A page that leaves the
        order of work done or not done (its translation told first: `backlog.Backlog._finish`) is kept for the column
        as finished (`stack`) - not the page on show, nor one that left it otherwise (shown again, let go) -, all of
        them until LINGER_S after the order of work is empty."""
        told = Backlog(_count(pages), _count(lines), bool(paused), _count(dropped) if dropped is not True else 0,
                       _seqs(queue), _seqs(sight))
        if told == self.backlog:
            return False
        before = self.backlog.queue
        self.backlog = told
        if told.queue:
            self.calm_since = None
        for seq in before:
            screen = self.screens.get(seq)
            if (seq not in told.queue and seq not in self.finished and seq != self.on_show and screen is not None
                    and screen.mark in ("done", "failed")):
                self.finished.append(seq)
        self.finished = [s for s in self.finished if s not in told.queue]
        if not told.queue and self.finished and self.calm_since is None:
            self.calm_since = now
        self.prune()
        return True

    def set_thumb(self, seq: Any, thumb: Any) -> bool:
        """A screen's small picture (``page_thumb``); whether it was taken - by a screen known and in play (the
        page on show, or behind the reader in the column: `in_play`), else let go at once."""
        try:
            seq = int(seq)
        except (TypeError, ValueError):
            return False
        screen = self.screens.get(seq)
        if screen is None or thumb is None or seq not in self.in_play():
            return False
        screen.thumb = thumb
        return True

    def set_progress(self, seq: Any, done: Any, total: Any) -> bool:
        """A screen's lines done of those its translation behind asks for (``page_progress``); whether it changed."""
        try:
            screen = self.screens.get(int(seq))
        except (TypeError, ValueError):
            return False
        if screen is None:
            return False
        told = (min(_count(done), _count(total)), _count(total))
        if told == screen.progress:
            return False
        screen.progress = told
        return True

    def in_play(self, now: float | None = None) -> list[int]:
        """The screens of the column: the page on show, then the pages behind - those finished (`set_backlog`; not
        once LINGER_S passed with the order of work empty, when *now* is given), then the order of work."""
        behind = [s for s in self.finished if s != self.on_show]
        if now is not None and self.calm_since is not None and now - self.calm_since >= LINGER_S:
            behind = []
        behind += [s for s in self.backlog.queue if s != self.on_show and s not in behind]
        front = [self.on_show] if self.on_show is not None else []
        return [*front, *(s for s in behind if s in self.screens)]

    def stack(self, now: float, most: int = 4) -> tuple[list[InPlay], int]:
        """The pages behind the reader as the right pane's column is given them at *now*, nearest first -
        finished first (a page done or not done: the most recent, as many as leave room for the order of work),
        then the order of work's, at the most *most* (the pane shows as many as its room holds: `panes.fewer`) -,
        and the pages of the order of work past those; ([], 0) where nothing is behind (or LINGER_S passed since the
        last one finished). The page on show's own is the window's (`seethrough`: its lettering's progress); the
        states are the screens' (`Screen.mark`): working (with its lines done where told), waiting (paused behind
        the page on show, or the work paused), done, failed."""
        if self.calm_since is not None and now - self.calm_since >= LINGER_S and self.finished:
            self.finished.clear()  # (the column goes: each page behind done a while)
            self.prune()
        queue = [s for s in self.backlog.queue if s != self.on_show and s in self.screens]
        done = [s for s in self.finished if s != self.on_show and s in self.screens and s not in queue]
        if not queue and not done:
            return [], 0
        shown_queue = queue[:most]
        room = max(0, most - len(shown_queue))  # (the most recent of those finished: as many as leave room)
        shown_done = done[max(0, len(done) - room):] if room else []
        out = []
        for seq in [*shown_done, *shown_queue]:
            screen = self.screens[seq]
            mark = screen.mark
            state = {"working": "working", "failed": "failed", "done": "done"}.get(mark, "waiting")
            done_n, total = screen.progress if state == "working" and screen.progress else (0, 0)
            out.append(InPlay(seq, screen.thumb, state, done_n, total, False, seq in self.backlog.sight))
        return out, max(0, len(queue) - len(shown_queue))

    def prune(self) -> None:
        """The pictures of the screens no longer in play let go."""
        keep = set(self.in_play())
        for seq, screen in self.screens.items():
            if screen.thumb is not None and seq not in keep:
                screen.thumb = None

    def working(self) -> bool:
        return any("working" in s.stages.values() for s in self.screens.values())

    def counts(self) -> dict[str, int]:
        """How many screens have each mark."""
        out = {mark: 0 for mark in MARKS}
        for screen in self.screens.values():
            out[screen.mark] += 1
        return out


def _seqs(value: Any) -> tuple[int, ...]:
    out = []
    for v in value or ():
        try:
            out.append(int(v))
        except (TypeError, ValueError):
            continue
    return tuple(out)


def _count(value: Any) -> int:
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return 0
