"""A turn input and its queue to the Tk thread - the same on every system: Windows' low-level hooks
(`capture.turnkeys`), X11's grabs (`capture.x11.keys`) and macOS's event tap (`capture.macos.keys`) import these, and
Windows' module hands them on under its names (``turnkeys.TurnKeys is turns.TurnKeys``).

The keys that turn a page are named by Windows' virtual-key codes (`TURN_VKS`: each system's keys are put in them);
`TurnKeys` is the body of each system's callback as a plain function of what the system said - a key down, a wheel
tick, the left button pressed and let go - which secures the capture's newest frame by reference, stamps the turn
(`Turn`) and queues it for the Tk thread with a wake (an event set, never a call into Tk), and counts what it cost.
The hooks themselves - when they are installed, what they hold and pass on - are each system's own."""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Any, Callable

# the keys that turn a page in the viewers TASlation reads in, by their virtual-key codes (the names are developer
# measuring's, `devmeasure.KEY_NAMES`)
TURN_VKS: dict[int, str] = {0x25: "left", 0x27: "right", 0x26: "up", 0x28: "down", 0x20: "space", 0x21: "page_up",
                            0x22: "page_down", 0x24: "home", 0x23: "end"}
DRAG_PX = 4  # a left button let go further than this from where it went down (either way) is a drag, no click
#              (Windows' own drag rectangle, SM_CXDRAG and SM_CYDRAG, is 4 px each way by default)
TURNS_KEPT = 64  # turns waiting for the Tk thread at most (a key held down repeats some 30 times a second)


@dataclass(frozen=True)
class Turn:
    """A turn input (`TurnKeys.on_input`, `on_release`, `on_frame`): *by* "key", "wheel", "click" or "frame" (a Wayland
    session's: the picture changed after standing still), *key* the key's name (`TURN_VKS`), the wheel's way ("up",
    "down"), the button ("left") or "change" (a frame's), *at* the callback's moment (`time.monotonic`;
    a click's: its release), *held* the capture's newest frame of the viewer then (a click's: as it was pressed)
    by reference (`wgc.Held`; None: no frame to be had), *still_ms* how long its picture had stood still by then - the
    ms from the newest frame of bytes of its own to the input (None: not known)."""

    by: str
    key: str
    at: float
    held: Any = None
    still_ms: float | None = None


class TurnKeys:
    """The turn inputs for the following of the turns: `on_input` is the body of the hooks' callback for a key down
    and a wheel tick, a plain function of what Windows said (testable with fakes); a turn is queued for the Tk thread
    (`take`), *on_turn*(turn) called (the GPU's wake: it only sets an event) and *wake*() called (it only sets an
    event). *secure*() gives the capture's newest frame of the viewer (`wgc.secure` of the viewer chosen).
    ``viewer_root`` is the viewer's top-level window, set by the Tk thread."""

    def __init__(self, secure: Callable[[], Any] | None = None, wake: Callable[[], None] | None = None,
                 clock: Callable[[], float] = time.monotonic, on_turn: Callable[[Turn], None] | None = None):
        self.secure = secure or (lambda: None)
        self.wake = wake or (lambda: None)
        # (each turn as it is queued, on the hooks' thread: the GPU's wake, `gpuwake.GpuWake.ask_turn` - which only
        # sets an event; None: nothing)
        self.on_turn = on_turn
        self.clock = clock
        self.viewer_root = 0
        self._turns: deque[Turn] = deque(maxlen=TURNS_KEPT)
        self._lock = threading.Lock()
        # (the measurements: `counters`)
        self.calls = 0  # the callback's calls for a turn key down or a wheel tick (`timed`)
        self.turns = 0  # turns
        self.not_front = 0  # turn keys pressed while the viewer was not the window in front
        self.call_ms_total = 0.0
        self.call_ms_max = 0.0
        self.turn_calls = 0  # ... of them for a turn
        self.turn_ms_total = 0.0
        self.turn_ms_max = 0.0
        self.clicks = 0  # turns by a click
        self.drags = 0  # left presses over the viewer let go further than DRAG_PX: no click
        self._press: tuple[int, int, float, Any, float | None] | None = None  # (a left press over the viewer)

    def _held(self, at: float) -> tuple[Any, float | None]:
        """The capture's newest frame by reference, and how long its picture had stood still by *at* (ms; None: not
        known)."""
        held = self.secure()
        change_at = getattr(held, "change_at", None)
        return held, (round(1000.0 * (at - change_at), 1) if isinstance(change_at, (int, float)) else None)

    def _queue(self, turn: Turn) -> Turn:
        with self._lock:
            self._turns.append(turn)
            self.turns += 1
        on_turn = self.on_turn
        if on_turn is not None:
            try:
                on_turn(turn)  # (the GPU woken at the turn: an event set, the earliest moment the page is known to go)
            except Exception:  # noqa: BLE001 - never in the way of a key
                pass
        self.wake()
        return turn

    def on_press(self, x: int, y: int, at_viewer: bool, now: float | None = None) -> None:
        """The left button down at (*x*, *y*) on the screen; *at_viewer*: the pointer over the viewer's window (in
        Reader mode the lettering's window is click-through: the viewer under it). The capture's newest frame is
        secured by reference (the page on show as the press began: the one a click leaves), held until the button is
        let go (`on_release`). Never raises."""
        try:
            self._press = None
            if at_viewer:
                at = self.clock() if now is None else float(now)
                held, still = self._held(at)
                self._press = (int(x), int(y), at, held, still)
        except Exception:  # noqa: BLE001 - never in the way of the mouse
            self._press = None

    def on_release(self, x: int, y: int, at_viewer: bool, now: float | None = None,
                   modifiers: bool = False) -> Turn | None:
        """The left button let go at (*x*, *y*): a CLICK on the viewer - pressed and let go over it, within DRAG_PX of
        where it went down, no Ctrl, Alt or Windows key held (*modifiers*) - is a turn input like a key (`Turn` by
        "click", *at* the release - when a viewer turns for a click -, *held* and *still_ms* the press's), a boundary
        only if the viewer draws another picture after it (`ui.turnfollow`); a drag (a page some viewers slide along
        with the pointer) is none, nor is a click with Ctrl or a Windows key held. The frame the press held let go
        either way. Never raises."""
        try:
            press, self._press = self._press, None
            if press is None or not at_viewer or modifiers:
                return None
            if abs(int(x) - press[0]) > DRAG_PX or abs(int(y) - press[1]) > DRAG_PX:
                self.drags += 1
                return None
            at = self.clock() if now is None else float(now)
            self.clicks += 1
            return self._queue(Turn("click", "left", at, press[3], press[4]))
        except Exception:  # noqa: BLE001 - never in the way of the mouse
            return None

    def on_input(self, kind: str, code: int, at_viewer: bool, now: float | None = None,
                 modifiers: bool = False) -> Turn | None:
        """A key down (*kind* "key", *code* its virtual-key code) or a wheel tick (*kind* "wheel", *code* its delta,
        120 a tick) as the hook saw it: *at_viewer* - for a key, the viewer's window is the foreground window; for the
        wheel, the pointer is over it -; *modifiers*: a key that makes it another command was held (Ctrl, Alt or a
        Windows key for a key; Ctrl for the wheel). The turn it is, queued and woken for, or None (nothing kept of a
        key that is no turn key). Never raises."""
        try:
            if kind == "key":
                name = TURN_VKS.get(int(code))
                if name is None:
                    return None
                if not at_viewer:
                    self.not_front += 1
                    return None
            elif kind == "wheel":
                if not at_viewer or not int(code):
                    return None
                name = "up" if int(code) > 0 else "down"
            else:
                return None
            if modifiers:
                return None
            at = self.clock() if now is None else float(now)
            held, still = self._held(at)
            return self._queue(Turn(kind, name, at, held, still))
        except Exception:  # noqa: BLE001 - never in the way of a key
            return None

    def on_frame(self, held: Any, still_ms: float | None, now: float | None = None) -> Turn | None:
        """A turn told by the viewer's frames alone (a Wayland session: no key, wheel or click of the viewer's is ever
        seen, `capture.wayland.keys`): the picture changed after standing still - *held* the frame it showed until
        then (by reference), *still_ms* how long it had stood - as a key would have told it just before; queued and
        woken for as a key's turn (`Turn` by "frame"). Never raises."""
        try:
            at = self.clock() if now is None else float(now)
            return self._queue(Turn("frame", "change", at, held, still_ms))
        except Exception:  # noqa: BLE001 - never in the way of the capture
            return None

    def due(self) -> bool:
        """Whether turns wait for the Tk thread (any thread: a look, no lock)."""
        return bool(self._turns)

    def take(self) -> list[Turn]:
        """(the Tk thread) The turns queued since the last take, oldest first."""
        with self._lock:
            turns = list(self._turns)
            self._turns.clear()
        return turns

    def timed(self, ms: float, turn: bool) -> None:
        """The callback took *ms* for one event (*turn*: it was a turn)."""
        self.calls += 1
        self.call_ms_total += ms
        self.call_ms_max = max(self.call_ms_max, ms)
        if turn:
            self.turn_calls += 1
            self.turn_ms_total += ms
            self.turn_ms_max = max(self.turn_ms_max, ms)

    def counters(self) -> dict[str, float]:
        """What the callback has done and cost so far (the analysis log's numbers: `ui.measure`)."""
        calls, turns = self.calls, self.turn_calls
        return {"calls": calls, "turns": self.turns, "not_front": self.not_front, "clicks": self.clicks,
                "drags": self.drags,
                "call_ms_total": round(self.call_ms_total, 3), "turn_ms_total": round(self.turn_ms_total, 3),
                "call_ms_max": round(self.call_ms_max, 3),
                "call_ms_mean": round(self.call_ms_total / calls, 4) if calls else 0.0,
                "turn_ms_max": round(self.turn_ms_max, 3),
                "turn_ms_mean": round(self.turn_ms_total / turns, 4) if turns else 0.0}
