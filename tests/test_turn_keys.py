"""The parts of the following of the page turns by the reader's keys (``follow_turns = "keys"``, `ui.turnfollow`) that
need no window: what the hooks' callback makes of a key or a wheel tick (`capture.turnkeys.TurnKeys.on_input`, a plain
function of what Windows said: no hook is installed here, conftest's `no_real_input_hooks`), the gate a page job of it
waits at answering from the capture in memory (`pipeline.PageGate.still`), the wake of the Tk thread (`Waker`: one
event for any number of wakes), the setting, and the backlog's side: a page turned past with no job on it caught for
good from the frame the turn secured (`backlog.catch_frame`), a page job of the following whose frame was never
confirmed never caught on sight, and the turn's facts in its ``turned_past`` line."""
from __future__ import annotations

import threading
import time
from types import SimpleNamespace

import pytest
from helpers import EN_TEXTS
from test_backlog import Turning, _drain, _events, _job, _pipeline

from taslation import backlog as backlog_mod
from taslation.backlog import Backlog, Tracking, catch_frame
from taslation.capture import turnkeys
from taslation.capture.turnkeys import TURN_VKS, TURNS_KEPT, TurnKeys
from taslation.config import ConfigError, Settings
from taslation.pipeline import PageGate
from taslation.ui import turnfollow

RIGHT, SPACE, LETTER_A, SHIFT = 0x27, 0x20, 0x41, 0x10


def _keys(held=None, now=100.0):
    """A `TurnKeys` whose capture's newest frame is *held* (a `wgc.Held` stand-in), the wakes counted."""
    woken = []
    keys = TurnKeys(secure=lambda: held, wake=lambda: woken.append(1), clock=lambda: now)
    return keys, woken


# ------------------------------------------------------------------ the hooks' callback
def test_a_turn_key_with_the_viewer_in_front_secures_the_newest_frame_and_wakes_the_window():
    held = SimpleNamespace(frame=object(), at=99.9, change=12, change_at=99.75, nbytes=4)
    keys, woken = _keys(held)
    turn = keys.on_input("key", RIGHT, True)
    assert turn is not None and (turn.by, turn.key, turn.at) == ("key", "right", 100.0)
    assert turn.held is held and turn.still_ms == 250.0  # (the picture had stood still 250 ms by then)
    assert woken == [1] and keys.due() and keys.take() == [turn] and not keys.due() and keys.take() == []
    assert keys.counters()["turns"] == 1


def test_what_is_no_turn_is_left_as_it_came():
    keys, woken = _keys(SimpleNamespace(change=1, change_at=99.0))
    assert keys.on_input("key", LETTER_A, True) is None  # (not a turn key: nothing kept of which key it was)
    assert keys.on_input("key", SHIFT, True) is None
    assert keys.on_input("key", RIGHT, False) is None  # (the viewer not in front: a key typed into another window)
    assert keys.on_input("key", RIGHT, True, modifiers=True) is None  # (Ctrl, Alt or a Windows key: another command)
    assert keys.on_input("wheel", 0, True) is None and keys.on_input("wheel", -120, False) is None
    assert keys.on_input("wheel", -120, True, modifiers=True) is None  # (Ctrl + wheel: zoom)
    assert keys.on_input("click", 1, True) is None
    assert woken == [] and not keys.due()
    assert keys.counters()["not_front"] == 1 and keys.counters()["turns"] == 0


def test_the_wheel_over_the_viewer_turns_either_way_and_every_turn_key_is_one():
    keys, _woken = _keys(None)
    assert keys.on_input("wheel", -120, True).key == "down" and keys.on_input("wheel", 240, True).key == "up"
    for vk, name in TURN_VKS.items():
        turn = keys.on_input("key", vk, True)
        assert turn is not None and turn.key == name and turn.held is None and turn.still_ms is None
    assert len(keys.take()) == 2 + len(TURN_VKS)


def test_the_callback_never_raises_and_keeps_a_bounded_queue():
    def broken():
        raise RuntimeError("no capture")

    keys = TurnKeys(secure=broken, wake=lambda: None, clock=lambda: 1.0)
    assert keys.on_input("key", RIGHT, True) is None  # (never in the way of a key)
    keys = TurnKeys(secure=lambda: None, wake=lambda: 1 / 0, clock=lambda: 1.0)
    assert keys.on_input("key", RIGHT, True) is None
    keys, _woken = _keys(None)
    for _i in range(TURNS_KEPT + 10):  # (a key held down repeats; the window took none of them)
        keys.on_input("key", SPACE, True)
    assert len(keys.take()) == TURNS_KEPT


def test_what_the_callback_costs_is_counted():
    keys, _woken = _keys(None)
    keys.timed(0.2, True)
    keys.timed(0.05, False)
    keys.timed(0.4, True)
    c = keys.counters()
    assert c["calls"] == 3 and c["call_ms_max"] == 0.4 and c["turn_ms_max"] == 0.4
    assert c["call_ms_mean"] == round(0.65 / 3, 4) and c["turn_ms_mean"] == 0.3
    assert c["call_ms_total"] == 0.65 and c["turn_ms_total"] == 0.6


def test_a_click_on_the_viewer_is_a_turn_input_its_frame_secured_as_the_button_went_down():
    held = SimpleNamespace(frame=object(), at=99.9, change=12, change_at=99.75, nbytes=4)
    keys, woken = _keys(held)
    keys.on_press(500, 400, True, now=100.0)
    assert woken == [] and not keys.due()  # (the press alone is no input yet)
    turn = keys.on_release(503, 397, True, now=100.12)  # (within DRAG_PX either way)
    assert turn is not None and (turn.by, turn.key, turn.at) == ("click", "left", 100.12)
    assert turn.held is held and turn.still_ms == 250.0  # (the page on show as the button went down)
    assert woken == [1] and keys.take() == [turn] and keys.counters()["clicks"] == 1


def test_a_drag_a_click_with_a_modifier_and_a_click_off_the_viewer_are_no_turn():
    keys, woken = _keys(SimpleNamespace(change=1, change_at=99.0))
    keys.on_press(500, 400, True)
    assert keys.on_release(500 + turnkeys.DRAG_PX + 1, 400, True) is None  # (a drag: out of scope)
    keys.on_press(500, 400, True)
    assert keys.on_release(500, 400, True, modifiers=True) is None  # (Ctrl or a Windows key: another command)
    keys.on_press(500, 400, False)
    assert keys.on_release(500, 400, True) is None  # (pressed off the viewer: TASlation's window while editing)
    keys.on_press(500, 400, True)
    assert keys.on_release(500, 400, False) is None  # (let go off it)
    assert keys.on_release(500, 400, True) is None  # (a release with no press seen: the hooks installed between)
    assert woken == [] and not keys.due() and keys.counters()["drags"] == 1 and keys.counters()["clicks"] == 0

    def broken():
        raise RuntimeError("no capture")

    keys = TurnKeys(secure=broken, wake=lambda: None, clock=lambda: 1.0)
    keys.on_press(500, 400, True)  # (never in the way of the mouse)
    assert keys.on_release(500, 400, True) is None


def test_a_move_of_the_mouse_is_no_message_the_callback_looks_at():
    """(a move comes some hundred times a second while the mouse moves: one look-up in a frozenset, then the call on
    to the next hook)"""
    wm_mousemove = 0x0200
    assert wm_mousemove not in turnkeys.MOUSE_SEEN and isinstance(turnkeys.MOUSE_SEEN, frozenset)
    assert turnkeys.MOUSE_SEEN == {0x0201, 0x0202, 0x0204, 0x0207, 0x020A, 0x020E}  # (buttons down, left up, wheels)


def test_no_test_installs_the_hooks():
    hooks = turnkeys.Hooks(lambda: True)
    assert hooks.start() is False and hooks._thread is None  # (conftest: their thread never starts here)


# ------------------------------------------------------------------ the gate
def test_a_gate_of_the_following_asks_the_capture_in_memory_and_needs_no_look():
    gate = PageGate()
    gate.still = lambda: True
    began = time.monotonic()
    assert gate.on_show(limit=2.0) and time.monotonic() - began < 0.5  # (at once: no look of the window's)
    assert gate.state == "pending"  # (a confirmation is the settle timer's, or a turn's)


def test_a_gate_whose_picture_changed_waits_for_the_window_and_one_that_fails_says_not_known():
    for still in (lambda: False, lambda: 1 / 0):
        gate = PageGate()
        gate.still = still
        assert gate.on_show(limit=0.1) is False and gate.state == "dropped"  # (closed after the limit, as ever)
    gate = PageGate()
    gate.still = lambda: False
    threading.Timer(0.05, gate.drop).start()  # (the window found another picture: it dropped the job)
    assert gate.on_show(limit=2.0) is False
    gate = PageGate()
    asked = []
    gate.still = lambda: asked.append(1) or len(asked) > 3  # (the change was the very picture: found so a step later)
    assert gate.on_show(limit=2.0) and len(asked) == 4


# ------------------------------------------------------------------ the wake
def test_the_waker_wakes_the_tk_thread_once_for_many_wakes():
    sent = []
    gone = threading.Event()

    class Widget:
        def event_generate(self, sequence, when=None):
            assert when == "tail"
            gone.wait(0.2)  # (the Tk thread busy a moment: the wakes meanwhile come to one more event)
            sent.append(sequence)

    waker = turnfollow.Waker(Widget())
    try:
        for _i in range(50):
            waker.wake()
        deadline = time.monotonic() + 3
        while len(sent) < 1 and time.monotonic() < deadline:
            time.sleep(0.01)
        gone.set()
        time.sleep(0.1)
        assert waker.wakes == 50 and 1 <= len(sent) <= 2 and set(sent) == {turnfollow.WAKE_EVENT}
    finally:
        waker.stop()


def test_a_wake_that_cannot_reach_the_tk_thread_is_taken_by_the_event_pump():
    woken = []
    keys, _w = _keys(None)
    window = SimpleNamespace(_turn_state=SimpleNamespace(on=True, keys=keys, hwnd=0, seen_change=0, counts={}),
                             _turns_wake=lambda: woken.append(1))
    turnfollow.pump(window)
    assert woken == []  # (nothing due)
    keys.on_input("key", RIGHT, True)
    turnfollow.pump(window)
    assert woken == [1] and window._turn_state.counts["pumped"] == 1
    window._turn_state.on = False
    turnfollow.pump(window)
    assert woken == [1]
    turnfollow.pump(SimpleNamespace())  # (a window that does not follow the turns)


# ------------------------------------------------------------------ the setting
def test_the_setting(tmp_path):
    assert Settings().follow_turns == "keys"
    for value in ("keys", "frames"):
        Settings(follow_turns=value).validate()
    with pytest.raises(ConfigError, match="follow_turns"):
        Settings(follow_turns="clicks").validate()
    path = tmp_path / "taslation.toml"
    path.write_text('follow_turns = "frames"\n', encoding="utf-8")
    assert Settings.from_toml(path).follow_turns == "frames"
    mixin = turnfollow.TurnFollowMixin
    assert mixin._turns_wanted(SimpleNamespace(settings=Settings()))
    assert not mixin._turns_wanted(SimpleNamespace(settings=Settings(follow_turns="frames")))


# ------------------------------------------------------------------ the backlog
def _window(p, b, post):
    return SimpleNamespace(pipeline=p, _backlog=b, _post=post)


def test_a_page_flipped_past_with_no_job_is_caught_for_good_from_its_secured_frame(settings, sample_page,
                                                                                   monkeypatch):
    lines = []
    monkeypatch.setattr(backlog_mod.analysis, "turned_past", lambda *a, **k: lines.append((a, k)))
    posted, post = _events()
    b = Backlog(post)
    p = _pipeline(settings, Turning(EN_TEXTS, answer=0))
    window = _window(p, b, post)
    assert catch_frame(window, sample_page, 7, {"by": "key", "still_ms": 320.0, "key": "right"}, 450.0) == "caught"
    assert len(b.entries) == 1 and b.entries[0].raw is not None and not b.entries[0].provisional
    (args, more), = lines
    assert args[:3] == ("sealed", "", 450.0) and more["direct"] and more["by"] == "key" and more["still_ms"] == 320.0
    assert more["units"] >= 1 and more["screen"] == 1
    assert ("read", "waiting") in [(d["stage"], d["state"]) for k, d in posted if k == "page_stage"]
    from taslation.translate import DictTranslator

    p.translator = DictTranslator(EN_TEXTS)
    done = _drain(p, b)
    assert done[0] == "read" and "translate" in done and not b.entries  # (read and translated behind the reader)
    assert p.cache.pages and p.cache.pages[0].bubbles
    # flipped past twice: the page the backlog holds or did is not caught again
    b2 = Backlog(post)
    window = _window(p, b2, post)
    assert catch_frame(window, sample_page, 7) == "caught" and catch_frame(window, sample_page, 7) == "caught_before"
    assert len(b2.entries) == 1


def test_a_frame_is_not_caught_where_the_backlog_may_not_work(settings, sample_page, monkeypatch):
    monkeypatch.setattr(backlog_mod.analysis, "turned_past", lambda *a, **k: None)
    posted, post = _events()
    p = _pipeline(settings, Turning(EN_TEXTS))
    assert catch_frame(SimpleNamespace(), sample_page, 7) == "no_backlog"
    assert catch_frame(SimpleNamespace(pipeline=p, _post=post), sample_page, 7) == "no_backlog"  # (none made yet)
    measuring = SimpleNamespace(pipeline=SimpleNamespace(measuring=True, measure_stores=None), _post=post,
                                _backlog=Backlog(post))
    assert catch_frame(measuring, sample_page, 7) == "measuring"
    blank = SimpleNamespace(pipeline=SimpleNamespace(units_of=lambda rgb: [], settings=settings), _post=post,
                            _backlog=Backlog(post))
    assert catch_frame(blank, sample_page, 7) == "no_units"
    broken = SimpleNamespace(pipeline=SimpleNamespace(units_of=lambda rgb: 1 / 0, settings=settings), _post=post,
                             _backlog=Backlog(post))
    assert catch_frame(broken, sample_page, 7) == "no_units"


def test_a_page_job_of_the_following_whose_frame_was_never_confirmed_is_never_caught_on_sight(settings, sample_page,
                                                                                                 monkeypatch):
    lines = []
    monkeypatch.setattr(backlog_mod.analysis, "turned_past", lambda *a, **k: lines.append((a, k)))
    assert settings.catch_on_sight
    posted, post = _events()
    b = Backlog(post)
    gate = PageGate()
    gate.follows = "keys"
    gate.seen(time.monotonic())
    gate.shown_since -= 0.5  # (on show half a second: held by the viewer, as the frames' following would catch it)
    p = _pipeline(settings, Turning(EN_TEXTS, answer=1, drop=gate))
    tracking = Tracking(b, p, sample_page, gate, 7)
    tracking.turn_facts = {"by": "wheel", "key": "down", "still_ms": 40.0, "refused": "moving", "held": object()}
    _job(p, b, sample_page, gate, tracking=tracking)
    assert not b.entries and not b.pending
    (args, more), = lines
    assert args[0] is False and more["sight_why"] == "keys"
    assert more["by"] == "wheel" and more["refused"] == "moving" and more["still_ms"] == 40.0
    assert more["held"] is False  # (the line's own: of the turn's facts only TURN_FACTS, names and numbers alone)
    assert backlog_mod._sight_why(gate, settings) == "keys"


# ------------------------------------------------------------------ the analysis summary
def test_the_summary_tells_the_turns_followed_and_what_the_following_cost():
    from taslation import analysis

    lines = [{"type": "turn", "by": "key", "still_ms": 300.0, "wait_ms": 40.0, "held_kb": 2700, "outcome": "job",
              "t": 1000},
             {"type": "turn", "by": "wheel", "still_ms": 30.0, "wait_ms": 20.0, "held_kb": 2700, "outcome": "moving",
              "t": 5000},
             {"type": "turned_past", "direct": True, "caught": "sealed", "why": "none", "t": 6000},
             {"type": "turned_past", "direct": True, "caught": False, "why": "caps", "t": 7000},
             {"type": "follow", "by": "keys", "wakes": 12, "looks": 10, "captures": 10, "compares": 9, "pictures": 4,
              "started": 3, "confirmed": 2, "confirmed_by_turn": 1, "dropped": 1, "keys_calls": 5, "keys_turns": 2,
              "keys_call_ms_max": 0.3, "keys_call_ms_mean": 0.05, "hook_installs": 3, "came_sharper": 2,
              "sharper_apart": 1, "sharper": 1, "inputs": 2, "facts_thumb": 10, "facts_thumb_ms": 30.0,
              "facts_detail": 2, "facts_detail_ms": 10.0, "learnt_soft": 1, "opener_next": 5, "opener_settled": 1,
              "opener_looked": 2, "t": 121000}]
    text = "\n".join(analysis.follow_lines(lines))
    assert ("picture facts worked out on the Tk thread: looks 0 (0 ms), thumbnails 10 (30 ms), details 2 (10 ms), "
            "crispness 0 (0 ms), page units 0 (0 ms); 40 ms in all, 4.0 ms a picture taken (10), 20.0 ms a turn "
            "input (2)") in text
    assert "turns followed by the keys: 2 (by key 1, wheel 1); the page left: job 1, moving 1" in text
    assert "caught straight from a turn's frame (no job on the page): 1 of 2; not: caps 1" in text
    assert "over 2.0 min" in text and "captures 10 (5.0/min)" in text and "the longest 0.3 ms" in text
    assert ("the page come sharper 2 (further apart on the thumbnail 1, read anew after its confirmation 1)"
            in text)
    assert ("the viewer's one fact: draws a page soft first (turned 0; pictures looked at before a confirmation 0); a "
            "page's first picture held: started at its next picture 5, once settled 1, its next ones looked at by "
            "their detail 2") in text
    assert "\n".join(analysis.summary_lines(lines)).count("turns followed by the keys") == 1
    assert analysis.follow_lines([{"type": "page"}]) == []
