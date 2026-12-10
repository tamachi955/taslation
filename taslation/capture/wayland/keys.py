"""The page turns in a Wayland session - the `keys` service of `taslation.capture` there (Windows': `capture.turnkeys`,
X11's: `capture.x11.keys`). A Wayland program sees no key, wheel or click of another program's: none of the reader's
turn inputs can be taken first. What it sees is the shared window's frames (`stream`), and a turn shows there as the
picture changing after it has stood still - so the turns are told by the frames (`Hooks`, the keeper):

* the frame on show is held by reference at each change of the picture (`stream.secure`: nothing copied), so that at
  the next change the frame before it is still there - what a turn key secures on Windows the moment it is pressed;
* a change that comes after the picture has stood still for STILL_MS at least is a turn, told as a key's would be
  (`TurnKeys.on_frame`: the frame held, how long it stood), on the capture's thread, before the Tk thread looks at the
  new picture; changes that follow one another closer than that (a turn's animation, a page drawn in steps) are the
  same turn's.

The following of the turns (`ui.turnfollow`) then works as it does with keys: the page left is the held frame's, the
new picture its answer. What it cannot tell apart is a turn from a change the viewer makes by itself after standing
still (a page drawn sharp after its soft picture, an animation of the viewer's): those are taken as turns whose page
is the same (`ui.turnfollow`'s own judgement of a picture against the page left). Nothing is sent to the viewer and
nothing is grabbed."""

from __future__ import annotations

import threading
import time
from typing import Any, Callable

from ..turns import TURN_VKS, TURNS_KEPT, Turn, TurnKeys  # noqa: F401 (the same in a Wayland session)
from . import desktop, stream

STILL_MS = 50.0  # a picture that stood still this long before it changed: the change is a turn (`Hooks`)


def foreground_root() -> int:
    """The window in front for the following of the turns (`desktop.foreground_window`)."""
    return desktop.foreground_window()


def root_of(hwnd: int) -> int:
    """The program's window *hwnd* belongs to (`desktop.program_window`; *hwnd* itself where none is told)."""
    return desktop.program_window(hwnd) or int(hwnd or 0)


class Hooks:
    """The keeper (see the module), named and used as the other systems' hooks are (`capture.turnkeys.Hooks`): from
    `start` until `stop`, each change of the shared window's picture is looked at on the capture's thread, and one that
    comes after the picture stood still for STILL_MS goes to *turns* (`TurnKeys.on_frame`) with the frame held before
    it. *wanted* and *viewer_root* are the other systems' (the viewer in front: not known here, the window followed:
    the shared one, `desktop.SHARED_WINDOW`)."""

    def __init__(self, wanted: Callable[[], bool], viewer_root: Callable[[], int] | None = None,
                 turns: TurnKeys | None = None, clock: Callable[[], float] = time.monotonic) -> None:
        self.wanted = wanted
        self.viewer_root = viewer_root or (lambda: 0)
        self.turns = turns
        self.clock = clock
        self.recorder: Any = None
        self.hooked = False
        self.installs = 0
        self.notices = 0
        self.refused = 0
        self.on = 0  # the window followed (0: none)
        self.frame_turns = 0  # the changes taken for turns
        self.joined = 0  # the changes closer than STILL_MS to the one before: the same turn's
        self._held: Any = None  # the frame on show, held by reference since its change (`stream.secure`)
        self._lock = threading.Lock()

    def start(self) -> bool:
        """The keeper started: told of each change of the picture (`stream.add_change_listener`). True."""
        if self.hooked:
            return False
        stream.add_change_listener(self._changed, first=True)  # (the turn queued before the window is woken)
        self.hooked = True
        self.installs += 1
        self.refresh()
        return True

    def refresh(self) -> None:
        """(any thread) The window followed looked at again: its frame on show held anew."""
        self.notices += 1
        with self._lock:
            self.on = desktop.SHARED_WINDOW
            self._held = stream.secure(self.on)

    def stop(self) -> None:
        """The keeper stopped and its frame let go."""
        if self.hooked:
            stream.remove_change_listener(self._changed)
        self.hooked = False
        with self._lock:
            self._held = None

    def _changed(self, hwnd: int, seq: int) -> None:
        """(the capture's thread) A change of the picture: a turn where the picture before it had stood still for
        STILL_MS (see the module); the new frame held in its place. Only a few attribute reads and a queue's append:
        never in the way of the capture."""
        if int(hwnd) != desktop.SHARED_WINDOW:
            return
        try:
            now = self.clock()
            new = stream.secure(hwnd)
            with self._lock:
                before, self._held = self._held, new
            turns = self.turns
            if before is None or turns is None:
                return
            change_at = getattr(before, "change_at", None)
            still = 1000.0 * (now - change_at) if isinstance(change_at, (int, float)) else None
            if still is not None and still < STILL_MS:
                self.joined += 1
                return
            self.frame_turns += 1
            turns.on_frame(before, round(still, 1) if still is not None else None, now)
        except Exception:  # noqa: BLE001 - never in the way of the capture
            pass
