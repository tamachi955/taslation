"""The right pane's pages left and the time they still take (`ui.side_model`: `Pace`, `rounded`, `Countdown`,
`SideModel.tally`; `ui.seethrough.left_row`, `time_left`): the time worked out from this sitting's own running
medians alone - the seconds a line takes, a page's reading, a page's lines -, said only once they are measured (no
estimate rather than a guess), in 5 s steps under ten minutes and whole minutes from there, worked out again at most
once a second and changed only when off by most of a step (never jumping about); the row's words in the window's
languages. Made-up sequences of events with a clock of their own; no window."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from taslation import i18n
from taslation.ui import seethrough
from taslation.ui import side_model as sm
from taslation.ui.side import SideState
from taslation.ui.side_model import Countdown, Pace, SideModel, rounded, step_of


@pytest.fixture
def english():
    before = i18n.current()
    i18n.set_language("en")
    yield
    i18n.set_language(before)


# ------------------------------------------------------------------ the arithmetic
def test_the_time_is_said_in_5_s_steps_under_ten_minutes_and_in_whole_minutes_from_there():
    assert [step_of(s) for s in (0, 59, 599, 600, 3600)] == [5, 5, 5, 60, 60]
    assert [rounded(s) for s in (0.4, 3, 7, 8, 187, 192.4, 192.6)] == [5, 5, 5, 10, 185, 190, 195]  # (5 at the least)
    assert [rounded(s) for s in (597, 599, 600, 629, 631, 712, 3599)] == [595, 600, 600, 600, 660, 720, 3600]


def test_the_time_s_words_are_in_one_piece_in_the_window_s_language(english):
    nb = " "
    assert [seethrough.time_left(s) for s in (40, 60, 190, 720)] == [
        f"about{nb}40{nb}s", f"about{nb}1{nb}min", f"about{nb}3{nb}min{nb}10{nb}s", f"about{nb}12{nb}min"]
    i18n.set_language("ja")
    assert seethrough.time_left(190) == f"約{nb}3{nb}分{nb}10{nb}秒"
    for code in i18n.UI_LANGUAGES:  # (every window language says each of the row's forms with its numbers)
        if code == "en":
            continue
        catalog = i18n.CATALOGS[code]
        for key in (seethrough.LEFT_NONE, seethrough.LEFT_ONE, seethrough.LEFT_PAGES, seethrough.LEFT_ONE_TIME,
                    seethrough.LEFT_PAGES_TIME, seethrough.TIME_S, seethrough.TIME_M, seethrough.TIME_MS,
                    *seethrough.STATES_SAID, seethrough.BOOK_NONE, seethrough.BOOK_ONE, seethrough.BOOK_PAGES,
                    seethrough.REVIEW_ONE, seethrough.REVIEW_LINES, seethrough.MODE_EDITING):
            said = catalog.get(key, "")
            assert said.strip(), (code, key)
            assert sorted(part for part in ("{n}", "{s}", "{m}", "{time}") if part in key) == sorted(
                part for part in ("{n}", "{s}", "{m}", "{time}") if part in said), (code, key)


def test_no_time_before_the_lines_are_measured_then_the_running_medians_alone():
    pace = Pace()
    assert pace.left(10, 0) is None  # (nothing measured: no estimate rather than a guess)
    for _ in range(sm.PACE_LINES_LEAST - 1):
        pace.lines(1, 0.5)
    assert pace.left(10, 0) is None
    pace.lines(1, 0.5)
    assert pace.left(10, 0) == pytest.approx(5.0)
    pace.lines(1, 9.0)  # (one slow line: the median does not follow it)
    pace.lines(1, sm.LINE_MOST_S + 1)  # (a line longer than a line ever takes: left out - a pause, a sleep)
    assert pace.line_s() == pytest.approx(0.5) and len(pace.per_line) == sm.PACE_LINES_LEAST + 1
    assert pace.left(10, 2) is None  # (pages behind not read yet: their reading and their lines not measured)
    pace.read(1.5)
    assert pace.left(10, 2) is None
    pace.page(20)
    assert pace.left(10, 2) == pytest.approx(10 * 0.5 + 2 * (1.5 + 20 * 0.5))
    pace.lines(30, 3.0)  # (a burst of lines lettered at once: PACE_STEP_MOST samples at the most)
    assert len(pace.per_line) == sm.PACE_LINES_LEAST + 1 + sm.PACE_STEP_MOST
    for _ in range(sm.PACE_LINES_KEPT):  # (the newest PACE_LINES_KEPT alone: the pace follows the sitting)
        pace.lines(1, 2.0)
    assert pace.line_s() == pytest.approx(2.0)


def test_the_time_said_changes_at_most_once_a_second_and_only_when_off_by_most_of_a_step():
    down = Countdown()
    assert down.update(None, 0.0, "a") is None
    assert down.update(187.0, 0.2, "a") is None  # (within the second: as it was)
    assert down.update(187.0, 1.0, "a") == 185
    assert down.update(150.0, 1.5, "a") == 185  # (within the second of the last working out)
    assert down.update(183.0, 2.0, "a") == 185  # (off by less than TIME_HOLD of a step: as it was)
    assert down.update(181.5, 3.0, "a") == 185
    assert down.update(181.2, 4.0, "a") == 180  # (off by 3.8 s: the next step)
    assert down.update(183.0, 5.0, "a") == 180  # (back up a little: no jumping back)
    assert down.update(184.0, 6.0, "a") == 185  # (up by most of a step: the step up)
    assert down.update(40.0, 6.1, "b") == 40  # (another page on show, another order of work: at once)
    assert down.update(None, 7.2, "b") is None  # (no measure: none said)
    big = Countdown()
    assert big.update(712.0, 0.0, "a") == 720 and big.update(690.0, 1.0, "a") == 720  # (a minute's step: 45 s)
    assert big.update(674.0, 2.0, "a") == 660


# ------------------------------------------------------------------ a made-up sitting
class Clock:
    def __init__(self) -> None:
        self.t = 100.0

    def __call__(self) -> float:
        return self.t


def window(clock):
    return SimpleNamespace(_side=SideState(SideModel(), now=clock), _fill=None, busy=False, _compute_where="gpu")


def filling(done, total):
    return SimpleNamespace(states=["lettered"] * done + ["read"] * (total - done), filled=done, final=None,
                           frame=object())


def left(app):
    return seethrough.left_row(app, app._side.model).text.replace(" ", " ")


def test_a_sitting_says_its_pages_left_then_their_time_once_measured_and_none_at_the_end(english):
    clock = Clock()
    app = window(clock)
    model = app._side.model
    assert left(app) == "Left: none"
    row = seethrough.left_row(app, model)
    assert row.name == seethrough.LEFT_ROW and row.lines == seethrough.FOOT_LINES and seethrough.LEFT_NONE in row.alike
    # two pages caught behind (their lines not kept: read again behind), a third on show at work
    for seq in (1, 2):
        model.update(seq, "", "read", "waiting", now=clock.t)
        model.update(seq, "", "translate", "waiting", now=clock.t)
    model.update(3, "", "read", "working", now=clock.t)
    model.show(3, clock.t)
    model.set_backlog(2, 0, False, 0, clock.t, queue=(1, 2))
    fill = filling(0, 12)
    app._fill, app.busy = fill, True
    assert left(app) == "Left: 3 pages"  # (nothing measured yet: the pages alone)
    clock.t += 1.0
    model.update(3, "", "read", "done", now=clock.t)  # (the page on show read in 1 s)
    for k in range(1, 8):  # (its lines lettered half a second apart)
        clock.t += 0.5
        fill.states[k - 1], fill.filled = "lettered", k
        model.front_lines(id(fill.frame), k, 12, clock.t)
    clock.t += 1.0
    # (5 lines left of the page on show at 0.5 s, and two pages behind not read yet - each a reading, 1 s as the
    # page on show's, and its lines, 12 as the page on show's: 2.5 + 2 x (1 + 6) = 16.5 s)
    assert left(app) == "Left: 3 pages (about 15 s)"
    assert model.tally(clock.t, (7, 12)).left == 15
    clock.t += 0.3
    assert left(app) == "Left: 3 pages (about 15 s)"  # (within the second: not worked out again)
    # the page on show done; the first page behind read (1.2 s), its 12 lines known
    app._fill, app.busy = None, False
    model.update(3, "", "translate", "done", now=clock.t)
    model.update(1, "", "read", "working", now=clock.t)
    clock.t += 1.2
    model.update(1, "", "read", "done", now=clock.t)
    model.set_backlog(2, 12, False, 0, clock.t, queue=(1, 2))
    assert left(app) == "Left: 2 pages (about 15 s)"  # (12 x 0.5 + (1.1 + 6) = 13.1: off by less than most of a
    # step, the order of work the same - as it was)
    model.update(1, "", "translate", "working", now=clock.t)
    model.set_progress(1, 0, 12, clock.t)
    for k in range(1, 13):  # (its lines 0.4 s apart)
        clock.t += 0.4
        model.set_progress(1, k, 12, clock.t)
    model.update(1, "", "translate", "done", now=clock.t)
    model.set_backlog(1, 0, False, 0, clock.t, queue=(2,))
    clock.t += 1.0
    # (the line's median now 0.4 s - 12 samples of 0.4, 6 of 0.5 -; page 2 unread: 1.1 + 12 x 0.4 = 5.9 s; another
    # order of work: said at once)
    assert left(app) == "Left: 1 page (about 5 s)"
    model.update(2, "", "read", "done", now=clock.t)
    model.update(2, "", "translate", "done", now=clock.t)
    model.set_backlog(0, 0, False, 0, clock.t, queue=())
    clock.t += 1.0
    assert left(app) == "Left: none"


def test_the_pages_left_are_those_at_work_or_waiting_and_the_page_on_show_while_it_is_read(english):
    clock = Clock()
    app = window(clock)
    model = app._side.model
    model.update(1, "", "read", "done", now=clock.t)
    model.update(1, "", "translate", "done", now=clock.t)  # (done)
    model.update(2, "", "read", "missed", now=clock.t)  # (gone by too fast: said apart, "turned too fast")
    model.update(3, "", "read", "done", now=clock.t)
    model.update(3, "", "translate", "failed", now=clock.t)  # (not done: said by its mark)
    model.update(4, "", "read", "done", now=clock.t)
    model.update(4, "", "translate", "waiting", now=clock.t)
    assert model.tally(clock.t).to_do == 1 and left(app) == "Left: 1 page"
    model.update(5, "", "read", "working", now=clock.t)
    model.show(5, clock.t)
    app.busy = True  # (its job reads it: its lines not known yet)
    assert left(app) == "Left: 2 pages"


def test_another_place_of_the_translator_is_measured_anew(english):
    model = SideModel()
    model.pace_at("gpu")
    for _ in range(sm.PACE_LINES_LEAST):
        model.pace.lines(1, 0.3)
    assert model.pace.line_s() == pytest.approx(0.3)
    model.pace_at("gpu")  # (the same place: kept)
    assert model.pace.line_s() == pytest.approx(0.3)
    model.pace_at("cpu")  # (another: nothing measured there yet)
    assert model.pace.line_s() is None and model.pace.where == "cpu"
    model.clear()  # (another book, another viewer window)
    assert model.pace.line_s() is None


def test_a_reading_is_timed_unless_a_turn_came_meanwhile_or_it_ran_beside_a_translation_behind():
    model = SideModel()
    model.update(1, "", "read", "working", now=10.0)
    model.show(1, 10.0)  # (the page on show's own reading: timed)
    model.update(1, "", "read", "done", now=10.8)
    assert list(model.pace.reads) == [pytest.approx(0.8)]
    model.update(2, "", "read", "working", now=11.0)  # (a page behind's ...
    model.update(3, "", "read", "working", now=11.0)
    model.show(3, 11.2)  # ... with a turn meanwhile: not timed)
    model.update(2, "", "read", "done", now=12.0)
    model.update(4, "", "translate", "working", now=12.0)
    model.update(5, "", "read", "working", now=12.1)  # (read ahead, beside a translation behind: not timed)
    model.update(5, "", "read", "done", now=14.0)
    model.update(4, "", "translate", "done", now=14.5)
    model.update(6, "", "read", "working", now=15.0)
    model.update(6, "", "read", "done", now=16.5)
    assert list(model.pace.reads) == [pytest.approx(0.8), pytest.approx(1.5)]
