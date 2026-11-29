"""The following of the page turns by the reader's keys (``follow_turns = "keys"``, `ui.turnfollow`) in the window:
nothing captured while the viewer stands still (the frames' following captures every auto_interval_ms and counts its
frames every FRAME_STEP_MS); a new picture started at once on its first frame, its job asking as soon as it is read
with no look (its gate asks the capture in memory), kept after the same fixed time as ever; a turn key leaving the page
only once the viewer has drawn another picture - its job confirmed by the turn and cancelled as a turned page, a page
with no job caught for good from the frame the turn secured, nothing for a picture still moving or a key the viewer
ignored -; a confirmed job giving way to a picture of another page with no turn after LEFT_PAGE_MS, never while the
button is held in the viewer nor before the viewer answered its release; a sharper picture of the page read anew,
after the confirmation too, and no answer to a turn - on a page of fine tones as well, whose soft picture lies further
from it on the thumbnail than another page -, nor a mark the viewer lays over the page, nor a look at the same picture;
another tab in front: nothing pending nor retried, the job on its first frame dropped, a confirmed one going on. Parts
of the App are borrowed onto the stand-in of tests/test_follow.py, its worker is tests/test_early_start.py's, time is
a fake clock; the capture's frames, changes and the frame a turn secures are the test's (`wgc` stood in for)."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from PIL import Image, ImageDraw
from test_early_start import KEEP_S, READ_S, Worker, _viewer_in_front
from test_follow import VIEWER, Clock, Window, _page, _toned

from taslation import backlog as backlog_mod
from taslation import devmeasure
from taslation.capture.turnkeys import TurnKeys
from taslation.pagekeys import Profiles
from taslation.pipeline import PageGate
from taslation.ui import jobs, live, turnfollow, viewers
from taslation.ui.constants import EVENTS_IDLE_MS
from taslation.ui.live import LEFT_PAGE_MS

RIGHT = 0x27
# the pages a sharper picture of the page is tried on: tests/test_follow.py's, whose soft picture lies within "another
# page" of the sharp one on the thumbnail, and the same with fine tones, whose soft picture lies further (the tones
# sampled lighter or darker: the stand-in's pages with tones on GitHub's runners)
PAGES = [pytest.param(_page, id="plain"), pytest.param(_toned, id="toned")]


def _marked(picture: Image.Image) -> Image.Image:
    """*picture* with a small grey mark laid over it (a viewer's notice over its page): no further than another page
    on the thumbnail, nor the same picture, nor sharper."""
    out = picture.copy()
    ImageDraw.Draw(out).rectangle((400, 330, 520, 390), fill=(150, 150, 150))
    return out


class KeysWindow(turnfollow.TurnFollowMixin, Window):
    """tests/test_follow.py's window with the following of the turns."""


class KeysWorker(Worker):
    """tests/test_early_start.py's worker, its gate answered as `PageGate.on_show` answers a gate of the following of
    the turns: at once from the capture in memory (`PageGate.still`), no look of the window's needed."""

    def _tick(self, job):
        gate = job.gate
        if (gate is not None and gate.state == "pending" and gate.still is not None and job.asked is None
                and self.clock.now - job.start + 1e-9 >= READ_S and gate.still()):
            gate.seen(self.clock.now)
        super()._tick(job)


class Pool:
    """The catches of frames with no job (`backlog.catch_frame`) run at once."""

    def submit(self, fn):
        fn()

    def shutdown(self, wait=True):
        pass


@pytest.fixture
def keys(hidden_root, monkeypatch, tmp_path):
    """A window following the viewer's turns by the keys, the viewer in front; the frames are the test's (`show`:
    each wakes the window as the capture's change listener does), and so are the turn keys (`press`); each gate
    records when it was confirmed and dropped, each catch of a frame with no job is recorded."""
    clock = Clock()
    first = _page(1)
    viewer = SimpleNamespace(frames=[(0.0, first)], captures=[], counted=[0], live=[True])
    names: dict[int, str] = {id(first): "1"}
    caught: list[tuple[str, dict]] = []

    class Gate(PageGate):
        def __init__(self, *args):
            super().__init__(*args)
            self.confirmed_at, self.dropped_at = None, None
            self.shown_since = clock.now

        def confirm(self):
            ok = super().confirm()
            if ok and self.confirmed_at is None:
                self.confirmed_at = clock.now
                self.open_until = clock.now + self.open_for
            return ok

        def drop(self):
            super().drop()
            if self.state == "dropped" and self.dropped_at is None:
                self.dropped_at = clock.now

    def current():
        """The capture's newest frame: its change count (one for each picture), when it came, the picture."""
        index = max(i for i, (since, _f) in enumerate(viewer.frames) if clock.now >= since)
        return index + 1, viewer.frames[index][0], viewer.frames[index][1]

    def capture_window(hwnd, client_only=True, allow_screen_fallback=True):
        viewer.captures.append(clock.now)
        return current()[2]

    def secure(hwnd):
        change, since, picture = current()
        return SimpleNamespace(frame=picture, at=since, change=change, change_at=since, nbytes=960 * 720 * 4)

    fake_wgc = SimpleNamespace(last_change=lambda hwnd: current()[:2], secure=secure, route=lambda: "WGC",
                               ROUTE="WGC", add_change_listener=lambda listener: None,
                               remove_change_listener=lambda listener: None, live=lambda hwnd: viewer.live[0],
                               RETRY_S=5.0)
    fake_time = SimpleNamespace(monotonic=clock.monotonic)
    monkeypatch.setattr(live, "PageGate", Gate)
    monkeypatch.setattr(turnfollow, "PageGate", Gate)
    for module in (live, jobs, turnfollow):
        monkeypatch.setattr(module, "time", fake_time)
    monkeypatch.setattr(live, "capture_window", capture_window)
    _viewer_in_front(monkeypatch, clock, lambda: viewer.frames)
    counted = live.frame_count

    def count(hwnd):
        viewer.counted[0] += 1
        return counted(hwnd)

    monkeypatch.setattr(live, "frame_count", count)
    monkeypatch.setattr(turnfollow, "wgc", fake_wgc)
    monkeypatch.setattr(turnfollow, "captured_frame", lambda hwnd: SimpleNamespace(change=current()[0]))
    monkeypatch.setattr(turnfollow, "frame_image", lambda hwnd, frame: frame)
    monkeypatch.setattr(turnfollow, "window_exists", lambda hwnd: True)
    monkeypatch.setattr(devmeasure, "root_of", lambda hwnd: hwnd)
    monkeypatch.setattr(backlog_mod, "catch_frame",
                        lambda window, image, hwnd, facts=None, shown_ms=None:
                        caught.append((names.get(id(image), "?"), dict(facts or {}))) or "caught")

    def make(ask_s=None, follow=True):
        """The window and its worker, page 1 taken and done (*ask_s*: the model's answer for the pages after it);
        *follow* False: the frames' following, as before."""
        w = (KeysWindow if follow else Window)(hidden_root, clock, owner="viewer")
        w.settings.early_start = True
        w.settings.follow_turns = "keys" if follow else "frames"
        w._starts_book = lambda image: False
        w._enlarge_asked = VIEWER.hwnd
        w.profiles = Profiles(tmp_path / "profiles.json")
        w._jobs = worker = KeysWorker(w, clock, lambda image: names.get(id(image), "?"), True)
        if follow:
            w._turn_state = turnfollow.TurnState(TurnKeys(secure=w._turns_secure, clock=clock.monotonic))
            w._turns_watch(VIEWER.hwnd)
            w._turn_state.catcher = Pool()
        w.start()
        clock.run(3)
        assert worker.kept == ["1"]
        worker.ask_s = ask_s  # (the model's answer for the pages after the first)
        return w, worker

    def show(w, *frames, run=3.0):
        """The viewer shows *frames* - (delay, name, picture) - from 0.3 s on, each waking *w* as it comes; the clock
        run for *run* s. When the first of them came."""
        turned = clock.now + 0.3
        for delay, name, picture in frames:
            names[id(picture)] = name
            viewer.frames.append((turned + delay, picture))
            if isinstance(w, KeysWindow):
                clock.after(round(1000 * (turned + delay - clock.now)), w._turns_wake)
        clock.run(run)
        return turned

    def press(w, at, key=RIGHT, by="key"):
        """A turn key (or a wheel tick) at the clock's *at*, as the hooks' callback takes it."""
        def down():
            w._turn_state.keys.on_input(by, key if by == "key" else -120, True)
            w._turns_wake()

        clock.after(round(1000 * (at - clock.now)), down)

    return SimpleNamespace(clock=clock, viewer=viewer, make=make, show=show, press=press, caught=caught, names=names)


def _counts(w):
    return w._turn_state.counts


# ------------------------------------------------------------------ standing still
def test_nothing_is_captured_or_counted_while_the_viewer_stands_still(keys):
    w, _worker = keys.make()
    v = keys.viewer
    looks, counted = len(v.captures), v.counted[0]
    keys.clock.run(60)
    assert len(v.captures) == looks and v.counted[0] == counted  # (no look, no frame count, no compare)
    assert _counts(w).get("looks", 0) == 1  # (the one look at the start)
    frames, _worker = keys.make(follow=False)  # as before: a capture every auto_interval_ms, counts every 15 ms
    v.captures.clear()
    counted = v.counted[0]
    keys.clock.run(60)
    assert 84 <= len(v.captures) <= 87 and v.counted[0] - counted > 3000


def test_a_capture_session_that_ended_is_started_again_by_a_look_every_retry_at_most(keys):
    w, _worker = keys.make()
    v = keys.viewer
    looks = len(v.captures)
    v.live[0] = False  # (the system closed the session: no frame comes, nothing would wake the window)
    keys.clock.run(12)
    assert len(v.captures) - looks == 3 and _counts(w)["revives"] == 3  # (at once, then every RETRY_S: 0, 5, 10 s)
    v.live[0] = True
    looks = len(v.captures)
    keys.clock.run(12)
    assert len(v.captures) == looks  # (it runs again: nothing more)


# ------------------------------------------------------------------ a new picture
def test_a_new_picture_starts_at_once_asks_as_soon_as_it_is_read_and_is_kept_after_the_fixed_time(keys):
    w, worker = keys.make()
    came = keys.show(w, (0.0, "2", _page(2)))
    job = worker.one("2")
    assert job.start == pytest.approx(came)  # (on its first frame: no settle wait, no look first)
    assert job.asked == pytest.approx(came + READ_S, abs=0.011)  # (its gate answered from the capture in memory)
    assert job.gate.confirmed_at == pytest.approx(came + KEEP_S, abs=0.002) and worker.kept == ["1", "2"]
    assert _counts(w)["looks"] == 2 and _counts(w)["pictures"] == 2  # (one capture for the changed frame)
    built = w._turns_counters()  # (the picture facts worked out on the Tk thread: each picture's once, timed)
    assert built["facts_thumb"] >= 2 and built["facts_detail"] >= 2 and built["facts_thumb_ms"] > 0


def test_a_picture_that_changes_before_the_fixed_time_drops_its_job_and_starts_again(keys):
    w, worker = keys.make()
    came = keys.show(w, (0.0, "2s", _page(2, soft=3)), (0.4, "2", _page(2)))
    soft, sharp = worker.one("2s"), worker.one("2")
    assert soft.gate.dropped_at == pytest.approx(came + 0.4) and soft.discarded
    assert sharp.start == pytest.approx(came + 0.4, abs=0.04)
    assert sharp.gate.confirmed_at == pytest.approx(came + 0.4 + KEEP_S, abs=0.002)
    assert worker.kept == ["1", "2"]


@pytest.mark.parametrize("page", PAGES)
def test_a_sharper_picture_after_the_confirmation_is_read_anew_what_the_soft_job_stored_dropped_first(keys, page):
    w, worker = keys.make()
    came = keys.show(w, (0.0, "2s", page(2, soft=3)), (1.2, "2", page(2)))
    soft, sharp = worker.one("2s"), worker.one("2")
    assert soft.gate.confirmed_at == pytest.approx(came + KEEP_S, abs=0.002) and soft.how == "done"
    # (a changed frame no input announced, a sharper picture of the page: read anew from it, the soft job's units
    # dropped from the cache before it - and the viewer known to draw a page soft first from now on)
    assert sharp.start == pytest.approx(came + 1.2, abs=0.011) and sharp.gate.confirmed
    assert worker.kept == ["1", "2s", "2"] and _counts(w)["sharper"] == 1 and _counts(w)["came_sharper"] == 1
    assert _counts(w).get("sharper_apart", 0) == (1 if page is _toned else 0)
    assert [u.fingerprint for r in w.pipeline.forgotten for u in r.units] == ["2s"]
    assert w._draws_soft_first()


@pytest.mark.parametrize("page", PAGES)
def test_a_sharper_picture_while_the_confirmed_soft_job_runs_takes_its_confirmation_back(keys, page):
    """(the translator slow: the soft job asks still when the sharp picture comes - its confirmation taken back, its
    answer let go, the sharp picture read once the worker is free of it)"""
    w, worker = keys.make(ask_s=3.0)
    came = keys.show(w, (0.0, "2s", page(2, soft=3)), (1.2, "2", page(2)), run=6.0)
    soft, sharp = worker.one("2s"), worker.one("2")
    assert soft.gate.confirmed_at is not None and soft.gate.state == "dropped" and soft.discarded  # (nothing lasts)
    assert soft.cancel.is_set() and sharp.start >= came + 1.2 and sharp.how == "done"
    assert worker.kept == ["1", "2"] and w.pipeline.forgotten == []  # (nothing of the soft job to drop)
    assert _counts(w).get("left_by_frames", 0) == 0  # (not cancelled as a page turned past: caught from soft)


@pytest.mark.parametrize("page", PAGES)
def test_once_a_page_came_sharper_the_soft_picture_of_the_next_is_not_read(keys, page):
    w, worker = keys.make()
    keys.show(w, (0.0, "2s", page(2, soft=3)), (0.3, "2", page(2)))  # (the viewer draws a page soft first)
    keys.show(w, (0.0, "3s", page(3, soft=3)), (0.3, "3", page(3)))
    assert worker.of("3s") == [] and worker.one("3").gate.confirmed and worker.kept == ["1", "2", "3"]


def test_a_page_only_lighter_is_no_sharper_picture_of_it(keys):
    """(a viewer that dims its page under its bars: alike in shape, more detail, but no crisper)"""
    w, worker = keys.make()
    two = _toned(2)
    dim = Image.blend(two, Image.new("RGB", two.size, "black"), 0.4)
    keys.show(w, (0.0, "2d", dim), (1.2, "2", two))
    assert _counts(w).get("sharper", 0) == 0 and _counts(w).get("sharper_apart", 0) == 0
    assert not w._draws_soft_first() and worker.one("2").gate.confirmed


# ------------------------------------------------------------------ a turn
def test_a_turn_key_confirms_the_page_it_leaves_and_cancels_its_job_as_a_turned_page(keys):
    w, worker = keys.make(ask_s=3.0)
    came = keys.clock.now + 0.3
    keys.press(w, came + 0.3)  # (page 2 on show 0.3 s, its job reading or asking: not confirmed yet)
    keys.show(w, (0.0, "2", _page(2)), (0.33, "3", _page(3)))
    two, three = worker.one("2"), worker.one("3")
    assert two.gate.confirmed_at == pytest.approx(came + 0.33)  # (by the turn: the very picture the job reads)
    assert two.cancel.is_set() and getattr(two.cancel, "keeps_answered", False)  # (turned away from: `turn_away`)
    assert two.cancel.turn_facts["by"] == "key" and two.cancel.turn_facts["still_ms"] == pytest.approx(300.0)
    assert three.start >= came + 0.33 and _counts(w)["left_job"] == 1 and _counts(w)["confirmed_by_turn"] == 1


@pytest.mark.parametrize("page", PAGES)
def test_the_page_s_own_sharper_picture_is_no_answer_to_a_turn_and_its_soft_job_is_never_confirmed_by_it(keys, page):
    w, worker = keys.make(ask_s=3.0)
    came = keys.clock.now + 0.3
    keys.press(w, came + 0.3)  # (the reader turns while page 2 is still soft)
    keys.show(w, (0.0, "2s", page(2, soft=3)), (0.33, "2", page(2)), (0.5, "3", page(3)))
    soft, sharp = worker.one("2s"), worker.one("2")
    assert soft.gate.confirmed_at is None and soft.gate.dropped_at == pytest.approx(came + 0.33)
    assert sharp.gate.confirmed_at == pytest.approx(came + 0.5)  # (by the turn, at the next page: the page it left)
    assert sharp.cancel.is_set() and _counts(w)["left_job"] == 1 and _counts(w)["confirmed_by_turn"] == 1


@pytest.mark.parametrize("page", PAGES)
def test_a_turn_over_a_soft_page_done_and_held_never_shows_it_at_the_page_s_sharper_picture(keys, page):
    """(c-a-b on GitHub's runners, scenario b's ['b', 34]: page 34's soft picture read with nothing found, its page done
    and held for its confirmation; the next key pressed before the viewer drew the page sharp; its sharp picture, its
    tones sampled lighter or darker on the soft one, was taken for the viewer's answer to the key - the soft job was
    confirmed by the turn and its empty page shown)"""
    w, worker = keys.make()
    worker.asks = False  # (nothing to ask: the page is done as soon as it is read)
    came = keys.clock.now + 0.3
    keys.press(w, came + READ_S + 0.04)  # (the soft page done, held: the reader turns)
    keys.show(w, (0.0, "2s", page(2, soft=3)), (READ_S + 0.06, "2", page(2)), (READ_S + 0.3, "3", page(3)))
    soft, sharp = worker.one("2s"), worker.one("2")
    assert soft.shown is not None and soft.gate.confirmed_at is None  # (done, never confirmed: by no turn)
    assert soft.gate.dropped_at == pytest.approx(came + READ_S + 0.06) and soft.discarded
    assert w.last_result is not soft.result and "2s" not in worker.kept  # (never shown, nothing of it kept)
    assert sharp.start >= came + READ_S + 0.06 and w._draws_soft_first()  # (the viewer draws a page soft first)
    # (the next page the turn's answer: the page it left is the sharp picture's, its job confirmed by the turn)
    assert sharp.gate.confirmed_at == pytest.approx(came + READ_S + 0.3) and _counts(w)["confirmed_by_turn"] == 1


def test_looks_at_the_same_picture_never_confirm_nor_show_a_page_held_with_a_turn_waiting(keys):
    """(a look asked for - TASlation's panes or lettering drawn, the viewer back in front - captures the picture on
    show again: the same picture, nothing confirmed, nothing shown; the page's sharper picture then is that page)"""
    w, worker = keys.make()
    worker.asks = False
    came = keys.clock.now + 0.3
    keys.press(w, came + READ_S + 0.04)
    keys.show(w, (0.0, "2s", _toned(2, soft=3)), run=0.3 + READ_S + 0.1)
    for _i in range(3):
        w._turns_look()  # (forced: the same picture captured again)
        keys.clock.run(0.02)
    soft = worker.one("2s")
    assert soft.shown is not None and soft.gate.state == "pending" and w.last_result is not soft.result
    assert w._turn_state.leave is not None and _counts(w)["same"] >= 3
    keys.show(w, (-0.3, "2", _toned(2)), (0.0, "3", _toned(3)))
    assert soft.gate.confirmed_at is None and w.last_result is not soft.result
    assert worker.one("2").gate.confirmed_at is not None and _counts(w).get("confirmed_by_turn", 0) == 1


def test_a_mark_the_viewer_lays_over_the_page_is_no_answer_to_a_turn(keys):
    """(a key the viewer does not turn for - the last page - and a notice it lays over the page instead: no further
    than another page on the thumbnail, nor sharper. The page is that page still: started anew on the new picture
    before its confirmation, the turn let go as one with no answer - not its job cancelled as a page turned past
    while the page stays on show)"""
    w, worker = keys.make(ask_s=1.0)
    came = keys.clock.now + 0.3
    two = _page(2)
    keys.press(w, came + 0.3)
    keys.show(w, (0.0, "2", two), (0.33, "2m", _marked(two)), run=5.0)
    first, marked = worker.one("2"), worker.one("2m")
    assert first.gate.confirmed_at is None and first.gate.dropped_at == pytest.approx(came + 0.33)
    assert getattr(first.cancel, "turn_facts", None) is None  # (no page turned past)
    assert marked.gate.confirmed_at == pytest.approx(came + 0.33 + KEEP_S, abs=0.05) and marked.how == "done"
    assert worker.kept == ["1", "2m"] and _counts(w)["left_no_change"] == 1
    assert _counts(w).get("left_job", 0) == 0 and _counts(w).get("confirmed_by_turn", 0) == 0


def test_a_turn_while_the_picture_still_moves_keeps_nothing_of_the_page_left(keys):
    w, worker = keys.make()
    came = keys.clock.now + 0.3
    keys.press(w, came + 0.02)  # (page 2's picture 20 ms old: a step of a slide)
    keys.show(w, (0.0, "2", _page(2)), (0.05, "3", _page(3)))
    two = worker.one("2")
    assert two.gate.dropped_at == pytest.approx(came + 0.05) and two.gate.confirmed_at is None
    assert _counts(w)["left_moving"] == 1 and worker.kept == ["1", "3"] and keys.caught == []


def test_a_key_the_viewer_ignores_leaves_the_page_as_it_is(keys):
    w, worker = keys.make()
    came = keys.clock.now + 0.3
    keys.press(w, came + 0.3)  # (the last page: the viewer draws nothing)
    keys.show(w, (0.0, "2", _page(2)), run=4.0)
    two = worker.one("2")
    assert not two.cancel.is_set() and two.gate.confirmed_at == pytest.approx(came + KEEP_S, abs=0.002)
    assert worker.kept == ["1", "2"] and _counts(w)["left_no_change"] == 1 and keys.caught == []


def test_keys_repeated_with_no_new_picture_between_leave_one_page(keys):
    w, worker = keys.make(ask_s=3.0)
    came = keys.clock.now + 0.3
    for dt in (0.3, 0.31, 0.32):
        keys.press(w, came + dt)
    keys.show(w, (0.0, "2", _page(2)), (0.35, "3", _page(3)))
    assert _counts(w)["inputs"] == 3 and _counts(w)["left_job"] == 1 and len(_counts(w)) > 0
    assert worker.one("2").cancel.turn_facts["inputs"] == 3


def test_a_page_flipped_past_with_no_job_on_it_is_caught_for_good_from_the_frame_the_turn_secured(keys):
    w, worker = keys.make()
    w.ready = False  # (the models busy elsewhere: the page waits for them, no job on it)
    came = keys.clock.now + 0.3
    keys.press(w, came + 0.4, by="wheel")
    keys.show(w, (0.0, "2", _page(2)), (0.45, "3", _page(3)))
    assert worker.of("2") == [] and keys.caught == [("2", keys.caught[0][1])]
    facts = keys.caught[0][1]
    assert facts["by"] == "wheel" and facts["key"] == "down" and facts["still_ms"] == pytest.approx(400.0)
    assert _counts(w)["left_direct"] == 1


def test_a_page_done_is_left_with_nothing_more_to_do(keys):
    w, worker = keys.make()
    came = keys.clock.now + 0.3
    keys.press(w, came + 1.5)  # (page 2 read, asked, kept and on show by then)
    keys.show(w, (0.0, "2", _page(2)), (1.55, "3", _page(3)))
    assert worker.kept == ["1", "2", "3"] and _counts(w)["left_done"] == 1 and keys.caught == []


# ------------------------------------------------------------------ with no turn
def test_a_confirmed_job_gives_way_to_another_page_with_no_turn_once_it_has_stayed(keys):
    w, worker = keys.make(ask_s=3.0)
    came = keys.show(w, (0.0, "2", _page(2)), (1.0, "3", _page(3)), run=1.5)
    two = worker.one("2")
    assert two.gate.confirmed and two.cancel.is_set()
    assert two.cancel_seen == pytest.approx(came + 1.0 + LEFT_PAGE_MS / 1000, abs=0.011)
    assert _counts(w)["left_by_frames"] == 1
    keys.clock.run(2)
    assert worker.one("3").gate.confirmed


def test_back_on_the_job_s_page_before_left_page_ms_the_job_goes_on(keys):
    w, worker = keys.make(ask_s=3.0)
    page = _page(2)
    keys.show(w, (0.0, "2", page), (1.0, "3", _page(3)), (1.05, "2", page), run=4.0)
    two = worker.one("2")
    assert not two.cancel.is_set() and two.how == "done" and worker.of("3") == []
    assert _counts(w).get("left_by_frames", 0) == 0


# ------------------------------------------------------------------ the button held in the viewer
@pytest.mark.parametrize("answer_s", [0.3, 0.8])
def test_a_page_dragged_and_let_go_keeps_its_job_until_the_viewer_answered_the_release(keys, monkeypatch, answer_s):
    """A viewer that slides its page along with the pointer while the button is held (the stand-in's scenario "s"):
    the frames of the drag are no page left - the confirmed job of the page goes on past LEFT_PAGE_MS, none is started
    on them -, nor is the frame left as it was held once the button is up, until the viewer has answered; the page
    snapped back is the job's page still."""
    held = [False]
    monkeypatch.setattr(live.overlay, "button_down", lambda: held[0])
    w, worker = keys.make(ask_s=2.5)  # (page 2's job runs on through the drag)
    two = _page(2)
    keys.show(w, (0.0, "2", two), run=0.3 + 0.9)
    job = worker.one("2")
    assert job.gate.confirmed and job.how is None
    held[0] = True
    keys.show(w, (0.0, "slid", _page(50)), (0.1, "slid", _page(51)), run=0.75)  # (held well past LEFT_PAGE_MS)
    assert not job.cancel.is_set()
    held[0] = False  # let go short of the edge: the frame stays as it was held until the viewer draws the page back
    keys.show(w, (answer_s - 0.3, "2", two), run=answer_s - 0.01)
    assert not job.cancel.is_set() and job.how is None, answer_s
    keys.clock.run(4)
    assert job.how == "done" and [j.name for j in worker.jobs] == ["1", "2"] and worker.kept == ["1", "2"]
    assert _counts(w).get("left_by_frames", 0) == 0


def test_a_picture_let_go_with_no_answer_from_the_viewer_yet_is_not_read(keys, monkeypatch):
    """The frame a drag left as it was is not started once the button is up before the viewer has answered the
    release (here 0.8 s later, the page snapped back): nothing is asked for a frame of the slide."""
    held = [False]
    monkeypatch.setattr(live.overlay, "button_down", lambda: held[0])
    w, worker = keys.make()
    two = _page(2)
    keys.show(w, (0.0, "2", two), run=0.3 + 1.5)  # (page 2 read, asked and kept)
    held[0] = True
    keys.show(w, (0.0, "slid", _page(50)), run=0.3 + 1.5)  # (dragged, then held still)
    held[0] = False
    keys.show(w, (0.5, "2", two), run=3.0)
    assert [j.name for j in worker.jobs] == ["1", "2"] and worker.kept == ["1", "2"]


def test_a_picture_let_go_and_never_answered_is_the_page_once_release_answer_ms_has_passed(keys, monkeypatch):
    held = [False]
    monkeypatch.setattr(live.overlay, "button_down", lambda: held[0])
    w, worker = keys.make()
    keys.show(w, (0.0, "2", _page(2)), run=0.3 + 1.5)
    held[0] = True
    keys.show(w, (0.0, "slid", _page(50)), run=0.3 + 1.5)
    held[0] = False
    let_go = keys.clock.now
    keys.clock.run(live.RELEASE_ANSWER_MS / 1000 - 0.15)
    assert worker.of("slid") == []
    keys.clock.run(2)
    slid = worker.one("slid")  # (a viewer that keeps the page where it was dragged: it is the page at rest then)
    assert slid.start - let_go < live.RELEASE_ANSWER_MS / 1000 + 0.11 and slid.gate.confirmed


# ------------------------------------------------------------------ what a driver waits out
def test_the_following_tells_a_driver_what_is_still_to_come(keys):
    w, _worker = keys.make()
    assert not w._turns_pending()
    keys.viewer.frames.append((keys.clock.now, _page(2)))  # (a changed frame, not handled yet)
    assert w._turns_pending()
    w._turns_wake()
    assert w._turns_pending()  # (its picture not settled: its timer armed)
    keys.clock.run(KEEP_S + 0.05)
    assert not w._turns_pending()


def test_the_viewer_showing_another_tab_leaves_nothing_pending_nor_retried_and_the_book_s_tab_back_is_read(keys):
    """(the stand-in's tab0 on GitHub's runners: the window waiting on another tab until the end was never at rest for
    the tool - the changed frames of that tab were never handled - and the event pump woke it for them at every
    tick, some 11 times a second)"""
    w, worker = keys.make()
    clock = keys.clock

    def pump_tick():  # (the window's event pump: `JobsMixin._poll_events`)
        turnfollow.pump(w)
        clock.after(EVENTS_IDLE_MS, pump_tick)

    pump_tick()
    looks, wakes = len(keys.viewer.captures), _counts(w).get("wakes", 0)
    w.in_front = False  # (the browser shows another tab than the book's: nothing of it is read)
    keys.show(w, (0.0, "o", _page(7)), (0.5, "o2", _page(8)), run=60.0)
    assert not w._turns_pending()
    assert len(keys.viewer.captures) == looks and worker.kept == ["1"]
    assert _counts(w).get("wakes", 0) - wakes == 2 and _counts(w).get("pumped", 0) == 0  # (one wake a frame: no more)
    assert _counts(w)["passed"] == 2
    w.in_front = True  # (the book's tab back: it draws its page)
    came = keys.show(w, (0.0, "2", _page(2)))
    job = worker.one("2")
    assert job.start == pytest.approx(came, abs=0.011) and job.gate.confirmed and worker.kept == ["1", "2"]
    assert not w._turns_pending()


def test_another_tab_come_drops_the_job_on_its_first_frame_and_a_confirmed_job_goes_on(keys):
    """(the stand-in's tab0: the browser drew the tab come before its title said so, that frame was read as the
    chosen tab's page and its job confirmed by the timer - the page's areas learnt of another tab -, where the frames'
    following drops it with the follow, `ui.live._end_follow`)"""
    w, worker = keys.make(ask_s=3.0)
    w._pick_wait = lambda kind: None  # (no pick on trial)
    w._tab_moved_out = lambda: None
    came = keys.show(w, (0.0, "o", _page(7)), run=0.5)  # (the other tab's first frame, its title not come yet)
    job = worker.one("o")
    assert job.start == pytest.approx(came, abs=0.011) and job.gate.state == "pending"
    w.in_front = False
    viewers.ViewerMixin._tab_seen(w, "other")  # (its title come)
    assert job.gate.dropped_at == pytest.approx(came + 0.2, abs=0.011)
    keys.clock.run(10)
    assert job.gate.confirmed_at is None and worker.kept == ["1"] and not w._turns_pending()
    assert _counts(w)["away"] == 1
    w.in_front = True  # (the chosen tab back: its page)
    viewers.ViewerMixin._tab_seen(w, "book")
    came = keys.show(w, (0.0, "2", _page(2)), run=1.5)
    page = worker.one("2")
    assert page.gate.confirmed_at == pytest.approx(came + KEEP_S, abs=0.002)
    w.in_front = False
    viewers.ViewerMixin._tab_seen(w, "other")  # (another tab once its page's frame was confirmed: the job goes on)
    keys.clock.run(10)
    assert worker.kept == ["1", "2"] and _counts(w)["away"] == 1
