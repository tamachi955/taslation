"""What the right side pane knows of the screens turned past in normal reading, no Tk (`ui.side` keeps it on the
window, `ui.seethrough.right_rows` says it): the screens (`SideModel`), each with its two stages - reading the text and
the translation - from the engine's ``page_stage`` events, the screen on show (``page_on_show``) and the backlog's
totals and order of work (``backlog``); the mark each screen gets (`Screen.mark`), counted for the pane's lines
(`SideModel.counts`); the pages of the pane's column (`SideModel.column`), every page of this sitting while one is
known: the page on show, then the pages behind the reader still to do in the backlog's order of work, then those the
reader has been on or that were finished behind, the most recent first, each with its small picture (``page_thumb``)
and, while it is translated behind, its lines done (``page_progress``); where the reader scrolled that column
(`ColumnScroll`); and the pace of this sitting's work (`Pace`), what the time left is reckoned from. Memory only:
every page of the sitting keeps its picture (each within `frames.THUMB_W` x `THUMB_H`, some 160 to 200 KiB: about
20 MiB a hundred pages) until the book or the viewer window changes (`clear`) or the program ends; what they hold is
logged at debug level each THUMBS_LOGGED more pictures (`set_thumb`). Nothing of a page's picture is ever written
anywhere, and a page of an earlier sitting has none."""

from __future__ import annotations

import bisect
import logging
import statistics
from collections import deque
from dataclasses import dataclass, field
from typing import Any

from .. import fingerprint as fp

LOG = logging.getLogger(__name__)

MERGED = "merged"  # read "merged": a screen that went by was taken all the same, under another seq: its own goes
SIDE_STAGES = ("read", "translate")  # normal reading has no erase of its own: a page is erased as it is shown
STATES = ("waiting", "working", "done", "failed", "skipped", "missed")
MARKS = ("done", "working", "waiting", "failed", "missed")  # a screen's mark, by its stages (`Screen.mark`)
THUMBS_LOGGED = 100  # the memory the column's pictures hold is logged (debug) each time so many more are held
SCROLL_HOLD_S = 8.0  # the column back at its top so long after the reader last scrolled it (`ColumnScroll`) ...
SCROLL_GRACE_S = 1.5  # ... or at a page coming on show, but not one within so long of a scroll of the reader's
# the pace of the work (`Pace`), what the time left is reckoned from: the newest so many lines' and pages' measures
PACE_LINES_KEPT, PACE_PAGES_KEPT = 40, 12
PACE_LINES_LEAST = 5  # lines timed before any time left is said
PACE_STEP_MOST = 8  # the samples one step of lines gives at the most (a burst of lines lettered at once)
LINE_MOST_S, READ_MOST_S = 120.0, 600.0  # a line's or a page's reading measured longer than this is left out
COUNTDOWN_S = 1.0  # the time left worked out again at most this often (at once on a change of the work's state)
TIME_HOLD = 0.75  # ... and changed only when off the time said by this much of its step
TIME_MINUTES_FROM = 600  # s: from here on the time left is said in whole minutes (under it in steps of 5 s)


# ------------------------------------------------------------------ the state
@dataclass
class Screen:
    """A screen turned past (one page, or a spread: what is captured and cached as one): its number in the order of
    first sight, its fingerprint as the engine told it, and its two stages."""

    seq: int
    fingerprint: str = ""
    stages: dict[str, str] = field(default_factory=lambda: {s: "waiting" for s in SIDE_STAGES})
    thumb: Any = None  # (its small picture, ``page_thumb``: held for the sitting, `SideModel.set_thumb`)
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


class Pace:
    """How fast this sitting's work goes on this computer, as the window saw it (`SideModel`): the seconds a line of a
    page took to translate (a page behind's lines as its step told them, `page_progress`; the page on show's as they
    were lettered, its first left out - its reading is in it), the seconds a page took to read, and how many
    lines a page had - each a running median of the newest. Nothing is kept across sittings: another computer, another
    placement of the translator or another book is measured anew (`SideModel.clear`; the window starts it again when
    the translator's place changes)."""

    def __init__(self) -> None:
        self.per_line: deque[float] = deque(maxlen=PACE_LINES_KEPT)
        self.reads: deque[float] = deque(maxlen=PACE_PAGES_KEPT)
        self.page_lines: deque[int] = deque(maxlen=PACE_PAGES_KEPT)
        self.where = ""  # (the translator's place it was measured at: `SideModel.pace_at`)

    def lines(self, n: int, seconds: float) -> None:
        """*n* lines done in *seconds* (one sample a line, PACE_STEP_MOST at the most for one step)."""
        if n > 0 and 0 < seconds <= LINE_MOST_S * n:
            self.per_line.extend([seconds / n] * min(n, PACE_STEP_MOST))

    def read(self, seconds: float) -> None:
        if 0 < seconds <= READ_MOST_S:
            self.reads.append(seconds)

    def page(self, lines: int) -> None:
        if lines > 0:
            self.page_lines.append(int(lines))

    def line_s(self) -> float | None:
        """The seconds a line takes; None before PACE_LINES_LEAST lines were timed."""
        return statistics.median(self.per_line) if len(self.per_line) >= PACE_LINES_LEAST else None

    def left(self, lines: int, unread: int) -> float | None:
        """The seconds the work still takes: *lines* known to go, and *unread* pages whose lines are not known yet (each
        its reading and a page's median lines); None where that is not measured yet - no estimate rather than a
        guess."""
        per = self.line_s()
        if per is None:
            return None
        if unread <= 0:
            return lines * per
        if not self.reads or not self.page_lines:
            return None
        return lines * per + unread * (statistics.median(self.reads) + statistics.median(self.page_lines) * per)


def step_of(seconds: float) -> int:
    """The step a time left is said in: 5 s under TIME_MINUTES_FROM, a minute from there on."""
    return 5 if seconds < TIME_MINUTES_FROM else 60


def rounded(seconds: float) -> int:
    """*seconds* in the step it is said in (`step_of`), never under the first step."""
    step = step_of(seconds)
    return max(5, int(round(seconds / step)) * step)


class Countdown:
    """The time left as the pane says it: worked out again at most once in COUNTDOWN_S (or at once when the work's
    state changed: another page on show, another order of work), and the time said changed only when the new estimate
    is off it by TIME_HOLD of its step or more - so that it never jumps about from one redraw to the next."""

    def __init__(self) -> None:
        self.key: Any = None
        self.at: float | None = None
        self.shown: int | None = None

    def update(self, raw: float | None, now: float, key: Any) -> int | None:
        if key == self.key and self.at is not None and now - self.at < COUNTDOWN_S:
            return self.shown
        changed, self.key, self.at = key != self.key, key, now
        if raw is None:
            self.shown = None
        elif changed or self.shown is None or abs(raw - self.shown) >= TIME_HOLD * step_of(self.shown):
            self.shown = rounded(raw)
        return self.shown


@dataclass(frozen=True)
class Tally:
    """What the pane's counts say of this sitting (`SideModel.tally`): the pages still to do - at work or waiting -,
    the lines known to go of those read behind, and the seconds the work still takes where they are known
    (`Countdown`: rounded, steady; None: not measured yet, or nothing to do)."""

    to_do: int = 0
    lines: int = 0
    left: int | None = None


class ColumnScroll:
    """Where the reader scrolled the right pane's column (memory only): the page at the view's top, by its screen's
    number, and the px of it above the view (`panes.Row.at`), kept as pages come, go or change above it - what the
    reader looks at stays where it is. Back at the top SCROLL_HOLD_S after the reader last scrolled it, or at a page
    coming on show SCROLL_GRACE_S or more after that (`turned`: a turn while the reader scrolls does not take the list
    away). Each scroll of the reader's comes with the column as last drawn (*scroll*: `panes.Scroll`) and its screens'
    numbers in its order (*seqs*): the wheel (`wheel`), a press on the thumb and the drag after it (`press_thumb`,
    `drag`, `release`) or on the track above or below it (`press_track`: a view's height less a page up or down)."""

    def __init__(self) -> None:
        self.anchor: tuple[int, int] | None = None  # (the screen at the view's top, the px of it above the view)
        self.touched: float | None = None  # (when the reader last scrolled)
        self.grab: int | None = None  # (a drag of the thumb: where in it the pointer took it)

    def at(self, seqs: list[int], now: float) -> tuple[int, int]:
        """`panes.Row.at` for the column of *seqs* at *now*: the top (0, 0) where nothing holds it elsewhere."""
        if self.anchor is None:
            return 0, 0
        if self.grab is None and self.touched is not None and now - self.touched >= SCROLL_HOLD_S:
            self.top()
            return 0, 0
        seq, within = self.anchor
        try:
            return seqs.index(seq), within
        except ValueError:  # (that page gone: the top)
            self.top()
            return 0, 0

    def top(self) -> None:
        self.anchor = self.grab = None

    def turned(self, now: float) -> None:
        """A page came on show: back at the top, unless the reader is scrolling it."""
        if self.grab is None and (self.touched is None or now - self.touched >= SCROLL_GRACE_S):
            self.top()

    def _to(self, scroll: Any, seqs: list[int], offset: int, now: float) -> None:
        self.touched = now
        index, within = scroll.at(offset)
        self.anchor = None if offset <= 0 or not 0 <= index < len(seqs) else (seqs[index], within)

    def wheel(self, scroll: Any, seqs: list[int], delta: int, now: float) -> None:
        """The wheel turned *delta* (a notch: 120, away from the reader positive: the list up) over the column."""
        self._to(scroll, seqs, scroll.offset - round(delta / 120 * scroll.step), now)

    def press_track(self, scroll: Any, seqs: list[int], y: int, now: float) -> None:
        """A press on the track at *y* (the picture's px): a view's height less a page towards it."""
        page = max(scroll.step, (scroll.view[3] - scroll.view[1]) - scroll.step)
        self._to(scroll, seqs, scroll.offset + (page if y >= scroll.thumb[3] else -page if y < scroll.thumb[1] else 0),
                 now)

    def press_thumb(self, scroll: Any, y: int, now: float) -> None:
        """A press on the thumb at *y*: the drag that follows moves it (`drag`)."""
        self.grab, self.touched = y - scroll.thumb[1], now

    def drag(self, scroll: Any, seqs: list[int], y: int, now: float) -> bool:
        """The pointer at *y* while the thumb is held: whether it moved anything."""
        if self.grab is None:
            return False
        self._to(scroll, seqs, scroll.thumb_to(y - self.grab), now)
        return True

    def release(self, now: float) -> None:
        if self.grab is not None:
            self.grab, self.touched = None, now


class SideModel:
    """The screens of normal reading, by their number (``seq``, the order of first sight), the screen on show, the
    backlog, the order the reader has been on them in and the pace of the work. Events may come in any order; the
    latest one for a stage wins. Memory only, dropped with the book (`clear`)."""

    def __init__(self) -> None:
        self.screens: dict[int, Screen] = {}
        self.order: list[int] = []
        self.on_show: int | None = None
        self.backlog = Backlog()
        self.recent: list[int] = []  # (the pages the reader left, or finished behind: the newest last)
        self.scroll = ColumnScroll()
        self.pace = Pace()
        self.countdown = Countdown()
        # (a page's reading begun: when, the page on show then, whether beside a translation behind)
        self._read_at: dict[int, tuple[float, int | None, bool]] = {}
        self._lines_at: dict[int, tuple[int, float, int | None]] = {}  # (its lines done last told: how many, when)
        self._front: tuple[Any, int, float] | None = None  # (the page on show's lines lettered last seen)
        self._paged: set[Any] = set()  # (the pages whose lines were counted for the pace)
        self._thumbs_logged = 0  # (the pictures held when their memory was logged last: `set_thumb`)

    def __len__(self) -> int:
        return len(self.order)

    def clear(self) -> None:
        self.__init__()  # type: ignore[misc]

    def update(self, seq: Any, fingerprint: Any = "", stage: Any = None, state: Any = None,
               now: float | None = None) -> bool:
        """One ``page_stage`` event; True when it brought a screen not seen before. A stage or a state it does not
        know changes nothing but the screen's being there ("erase" among them: normal reading has none); read
        "merged" takes a placeholder away (the screen is there under another number). With *now*, a page's reading
        is timed for the pace (`Pace.read`: from "working" to "done", where no other page came on show meanwhile - the
        work behind waits for the page on show's -, the page on show's own too; not a read beside a translation behind,
        which hardly adds to the work's time)."""
        try:
            seq = int(seq)
        except (TypeError, ValueError):
            return False
        if stage == "read" and state == MERGED:
            if self.screens.pop(seq, None) is not None:
                self.order.remove(seq)
                if self.on_show == seq:
                    self.on_show = None
                if seq in self.recent:
                    self.recent.remove(seq)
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
                self._lines_at.pop(seq, None)
            if stage == "read" and now is not None:
                if state == "working":  # (a read beside a translation behind - read ahead - is not timed: it
                    overlapped = any(s.stages["translate"] == "working" for k, s in self.screens.items() if k != seq)
                    self._read_at[seq] = (now, self.on_show, overlapped)  # costs the work next to nothing)
                elif seq in self._read_at:
                    began, shown, overlapped = self._read_at.pop(seq)
                    if state == "done" and self.on_show in (shown, seq) and not overlapped:
                        self.pace.read(now - began)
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

    def _recent(self, seq: int) -> None:
        """*seq* the newest of the pages the reader has been on."""
        if seq in self.recent:
            self.recent.remove(seq)
        self.recent.append(seq)

    def show(self, seq: Any, now: float | None = None) -> bool:
        """The screen on show (``page_on_show``; None: none of the book's); whether that changed. The page it replaces
        is the newest of those the reader has been on (the column's, under the pages still to do). With *now*, the
        column scrolled goes back to its top (`ColumnScroll.turned`)."""
        try:
            seq = None if seq is None else int(seq)
        except (TypeError, ValueError):
            seq = None
        if seq == self.on_show:
            return False
        if self.on_show is not None and self.on_show in self.screens:
            self._recent(self.on_show)
        self.on_show = seq
        if seq in self.recent:
            self.recent.remove(seq)
        self._front = None
        if now is not None:
            self.scroll.turned(now)
        return True

    def set_backlog(self, pages: Any, lines: Any, paused: Any, dropped: Any, now: float = 0.0, queue: Any = (),
                    sight: Any = ()) -> bool:
        """The backlog's totals and its order of work (``backlog``); whether they changed. A page that leaves the
        order of work done or not done (its translation told first: `backlog.Backlog._finish`) is the newest of those
        the reader has been on (`recent`) - not the page on show."""
        told = Backlog(_count(pages), _count(lines), bool(paused), _count(dropped) if dropped is not True else 0,
                       _seqs(queue), _seqs(sight))
        if told == self.backlog:
            return False
        before = self.backlog.queue
        self.backlog = told
        for seq in before:
            screen = self.screens.get(seq)
            if (seq not in told.queue and seq != self.on_show and screen is not None
                    and screen.mark in ("done", "failed")):
                self._recent(seq)
        return True

    def set_thumb(self, seq: Any, thumb: Any) -> bool:
        """A screen's small picture (``page_thumb``); whether it was taken - by a screen known, for the sitting (a
        screen not known lets it go at once). Each THUMBS_LOGGED more pictures held, what they hold is logged (debug:
        how many, how many MiB), so that a long sitting can be judged afterwards."""
        try:
            seq = int(seq)
        except (TypeError, ValueError):
            return False
        screen = self.screens.get(seq)
        if screen is None or thumb is None:
            return False
        new = screen.thumb is None
        screen.thumb = thumb
        if new:
            held = [s.thumb for s in self.screens.values() if s.thumb is not None]
            if len(held) >= self._thumbs_logged + THUMBS_LOGGED:
                self._thumbs_logged = len(held) // THUMBS_LOGGED * THUMBS_LOGGED
                size = sum(len(getattr(t, "rgb", b"")) for t in held)
                LOG.debug("the column's pictures: %d held, %.1f MiB", len(held), size / 2 ** 20)
        return True

    def set_progress(self, seq: Any, done: Any, total: Any, now: float | None = None) -> bool:
        """A screen's lines done of those its translation behind asks for (``page_progress``); whether it changed.
        With *now*, the lines done since it was told last are timed for the pace (`Pace.lines`), where no other page
        came on show meanwhile, and its lines counted once (`Pace.page`)."""
        try:
            seq = int(seq)
        except (TypeError, ValueError):
            return False
        screen = self.screens.get(seq)
        if screen is None:
            return False
        told = (min(_count(done), _count(total)), _count(total))
        if now is not None:
            last = self._lines_at.get(seq)
            if last is not None and told[0] > last[0] and last[2] == self.on_show:
                self.pace.lines(told[0] - last[0], now - last[1])
            self._lines_at[seq] = (told[0], now, self.on_show)
            if told[1] and ("behind", seq) not in self._paged:
                self._paged.add(("behind", seq))
                self.pace.page(told[1])
        if told == screen.progress:
            return False
        screen.progress = told
        return True

    def front_lines(self, key: Any, done: int, total: int, now: float) -> None:
        """The page on show's lines lettered (*done* of *total*; *key*: which page, the frame it fills in), as the
        window letters them: the lines lettered since they were seen last are timed for the pace (`Pace.lines`) - not
        the first, whose time holds the page's reading - and its lines counted once (`Pace.page`)."""
        last = self._front
        if last is not None and last[0] == key and done > last[1] >= 1:
            self.pace.lines(done - last[1], now - last[2])
        if last is None or last[0] != key or done != last[1]:
            self._front = (key, done, now)
        if total and ("front", key) not in self._paged:
            self._paged.add(("front", key))
            self.pace.page(total)
            del_old = [k for k in self._paged if k[0] == "front" and k != ("front", key)]
            for k in del_old[:-PACE_PAGES_KEPT]:
                self._paged.discard(k)

    def _behind(self) -> tuple[list[int], list[int]]:
        """(the pages still to do behind the reader, in the backlog's order of work; every other page of this
        sitting: those the reader has been on or that were finished behind, the most recent first, then any not
        among them - a page gone by too fast, one caught on sight that left the order of work - the newest first)."""
        queue = [s for s in self.backlog.queue if s != self.on_show and s in self.screens]
        taken = {self.on_show, *queue}
        rest = [s for s in reversed(self.recent) if s not in taken and s in self.screens]
        taken.update(rest)
        rest += [s for s in reversed(self.order) if s not in taken]
        return queue, rest

    def column(self) -> list[int]:
        """The screens of the column in its order: the page on show, then the pages behind it (`stack`)."""
        queue, rest = self._behind()
        front = [self.on_show] if self.on_show is not None and self.on_show in self.screens else []
        return [*front, *queue, *rest]

    def stack(self) -> list[InPlay]:
        """The pages under the page on show in the right pane's column, every one of this sitting: those still to do
        in the backlog's order of work, then those the reader has been on or that were finished behind, the most
        recent first (the column scrolls where they do not all fit: `panes.fit_column`). The page on show's own is the
        window's (`seethrough`: its lettering's progress); the states are the screens' (`Screen.mark`): working
        (with its lines done where told), waiting (paused behind the page on show, or the work paused), done, failed
        (not done, or gone by too fast)."""
        queue, rest = self._behind()
        out = []
        for seq in [*queue, *rest]:
            screen = self.screens[seq]
            mark = screen.mark
            state = {"working": "working", "failed": "failed", "missed": "failed", "done": "done"}.get(mark, "waiting")
            done_n, total = screen.progress if state == "working" and screen.progress else (0, 0)
            out.append(InPlay(seq, screen.thumb, state, done_n, total, False, seq in self.backlog.sight))
        return out

    def working(self) -> bool:
        return any("working" in s.stages.values() for s in self.screens.values())

    def front_counted(self) -> bool:
        """Whether the page on show is among the pages still to do by its own mark (`tally`)."""
        screen = self.screens.get(self.on_show) if self.on_show is not None else None
        return screen is not None and screen.mark in ("working", "waiting")

    def pace_at(self, where: str) -> None:
        """The translator placed *where* ("gpu", "cpu", "": not known yet): another place than the pace was measured
        at, and it is measured anew."""
        if where != self.pace.where:
            self.pace = Pace()
            self.pace.where = where
            self.countdown = Countdown()

    def counts(self) -> dict[str, int]:
        """How many screens have each mark."""
        out = {mark: 0 for mark in MARKS}
        for screen in self.screens.values():
            out[screen.mark] += 1
        return out

    def tally(self, now: float, front: tuple[int, int] | None = None) -> Tally:
        """The pane's counts at *now* (`Tally`): the pages still to do this sitting - at work or waiting (one not
        done or gone by too fast is done only when the reader turns back to it: the pane says those apart) -, the
        lines known to go of those read behind, and the time the work still takes (`Pace.left`, `Countdown`): the
        lines to go, the pages behind not read yet and, while the page on show is at work (*front*: its lines
        lettered, of its lines - 0 of 0 while it is read), its lines still to come. The work behind waits while the
        page on show is at work, so that its time is in the whole: what the pane says holds where the reader turns no
        further."""
        counts = self.counts()
        to_do = counts["working"] + counts["waiting"]
        queue, _rest = self._behind()
        unread = sum(1 for s in queue if self.screens[s].stages.get("read") != "done")
        lines = self.backlog.lines
        front_lines = front_unread = 0
        if front is not None:
            done, total = front
            front_lines, front_unread = (max(0, total - done), 0) if total else (0, 1)
        whole = self.pace.left(lines + front_lines, unread + front_unread) if (queue or front) else None
        left = self.countdown.update(whole, now, (self.on_show, tuple(queue)))
        return Tally(to_do, lines, left)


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
