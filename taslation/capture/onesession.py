"""What the `stream` services of X11 and macOS (`capture.x11.stream`, `capture.macos.stream`) share beside Windows'
classes and its way of keeping and counting the frames (`wgc.Frame`, `wgc.Held`, `wgc._Session`): a session of theirs
(`Session`: its thread woken at once, a frame asked of it anew and waited for as its first is) and the functions of
their module over the one session that runs at a time, for the viewer in use (`OneSession`: a session for another
window closes it; `close` at a change of viewer and at exit).

Windows' `capture.wgc` keeps its own functions: its `restart` and `set_update_ms` start a session over, where these ask
the running one, and most of its readers take the module's lock."""

from __future__ import annotations

import time
from types import ModuleType

from . import wgc
from .frames import JOIN_S, START_WAIT_S, Frame, Held


class Session(wgc._Session):
    """A session of X11's or macOS's (see the module): the system's class gives `wake` (its thread made to look at
    once) and `again` (a frame asked for anew: noted in `_wanted`, its thread woken), which `latest` waits for as for
    the session's first frame."""

    join_s = JOIN_S  # how long `close` waits for the session's thread, when it waits
    _wanted: tuple[float, int] | None = None  # (when the last frame asked for anew was, and the count then: `again`)

    def wake(self) -> None:
        """The thread made to look at once (a new update interval, a frame asked for, Stop)."""
        raise NotImplementedError

    def latest(self, timeout: float) -> Frame | None:
        """The newest frame; the one asked for (the session's first, or `again`'s) not come yet: waited for until
        *timeout* after it was asked for (never again later: an unchanged window gives none, and every look would
        wait)."""
        with self._changed:
            since, after = self._wanted if self._wanted is not None else (self.started, self._first - 1)
            left = since + timeout - time.monotonic()
            if left > 0 and self._seq <= after and not self.ended:
                self._changed.wait_for(lambda: self._seq > after or self.ended, left)
            return self._frame

    def close(self, wait: bool = False) -> None:
        self._stop.set()
        self.wake()
        if wait:
            self._thread.join(self.join_s)


class OneSession:
    """The functions of the system's module *system* over its one session (see the module), Windows' `capture.wgc`'s
    names: the module binds each to its own name (``latest = _one.latest``), the one `taslation.capture` and the other
    modules of the window's part ask for. What they read and set of the system's is its module's, looked up there at
    each call - its session class `_Session`, its test `_available` (which says why not in `_why`), `ROUTE`,
    `FALLBACK` (the desktop's own way to a window's pixels) and RETRY_S, and the module's state: `_lock`, `_session`,
    `_restarted` and `_update_ms` (which the session's thread reads there) -, so that the module's own code and a test
    standing one of them in there find the same."""

    def __init__(self, system: ModuleType):
        self._m = system

    def session_for(self, hwnd: int) -> Session | None:
        """`wgc._session_for` here: the running session of *hwnd*, started when needed (any other window's closes); None
        when there can be none, or the last one ended less than RETRY_S ago; a session of the same window started again
        goes on from the count of the one that ended."""
        m = self._m
        with m._lock:
            session = m._session
            seq = 0
            if session is not None and session.hwnd == hwnd:
                if session.ended_at is None:
                    return session
                if time.monotonic() - session.ended_at < m.RETRY_S:
                    return None
                seq = session.seq
            if session is not None:
                session.close()
                m._session = None
            if not m._available():
                return None
            m._session = m._Session(hwnd, seq)
            return m._session

    def latest(self, hwnd: int, timeout: float = START_WAIT_S) -> Frame | None:
        """The newest frame of the window *hwnd*, however old (a frame comes only when the window draws). A session is
        started when there is none; it is given until *timeout* after its start to take its first frame. None: no frame
        to be had (the desktop takes the window's pixels its own way, FALLBACK)."""
        session = self.session_for(hwnd)
        return session.latest(timeout) if session is not None else None

    def restart(self, hwnd: int, size: tuple[int, int]) -> bool:
        """A frame of the window *hwnd* asked anew of its running session (`_Session.again`), its frames not being of
        the size *size* the window has now, width and height of its bounds (resized), its count going on; `latest`
        waits for it. Once for every size, as Windows' `wgc.restart`. Whether it was asked for."""
        m = self._m
        with m._lock:
            session = m._session
            if session is None or session.hwnd != hwnd or session.ended or m._restarted == (hwnd, tuple(size)):
                return False
            m._restarted = (hwnd, (int(size[0]), int(size[1])))
        session.again()
        return True

    def fitted(self, hwnd: int, size: tuple[int, int]) -> None:
        """A frame of the window *hwnd* fitted its size *size*: a size a frame was asked anew for that is another one
        may be asked for again (`restart`), as Windows' `wgc.fitted`."""
        m = self._m
        with m._lock:
            if m._restarted is not None and m._restarted[0] == hwnd and m._restarted[1] != tuple(size):
                m._restarted = None

    def _running(self, hwnd: int, with_frame: bool = False) -> Session | None:
        session = self._m._session  # (read once: the module's lock is not needed for a reference)
        if session is None or session.hwnd != hwnd or session.ended or (with_frame and not session.has_frame):
            return None
        return session

    def count(self, hwnd: int) -> int | None:
        """As `wgc.count`: how many frames the session of the window *hwnd* has taken so far, in memory; None when no
        session of it runs that has taken a frame."""
        session = self._running(hwnd, with_frame=True)
        return session.seq if session is not None else None

    def same_count(self, hwnd: int) -> int | None:
        """As `wgc.same_count`: how many of them held the very bytes of the frame before; None as `count`."""
        session = self._running(hwnd, with_frame=True)
        return session.same if session is not None else None

    def changed_at(self, hwnd: int) -> float | None:
        """As `wgc.changed_at`: when the newest frame of bytes of its own came; None for none but the first, or no
        session."""
        session = self._running(hwnd)
        return session.changed_at if session is not None else None

    def arrived(self, hwnd: int, seq: int) -> float | None:
        """As `wgc.arrived`: when the frame *seq* of the running session of the window *hwnd* came, in memory."""
        session = self._running(hwnd)
        return session.arrived(int(seq)) if session is not None else None

    def live(self, hwnd: int) -> bool:
        """Whether a session of the window *hwnd* runs and has taken a frame."""
        return self._running(hwnd, with_frame=True) is not None

    def close(self, hwnd: int | None = None, wait: bool = False) -> None:
        """End the session of the window *hwnd*, or the one there is. *wait*: until its thread has ended it."""
        m = self._m
        with m._lock:
            session = m._session
            if session is None or (hwnd is not None and session.hwnd != hwnd):
                return
            m._session = None
        session.close(wait)

    def peek(self, hwnd: int) -> Frame | None:
        """The newest frame of the running session of the window *hwnd*, if there is one; nothing started or waited
        for."""
        session = self._running(hwnd)
        return session.peek() if session is not None else None

    def secure(self, hwnd: int) -> Held | None:
        """As `wgc.secure`: the newest frame of the running session of the window *hwnd* by reference, with when it came
        and the newest change; None when no session of it runs or it has taken no frame."""
        session = self._running(hwnd)
        return session.secure() if session is not None else None

    def last_change(self, hwnd: int) -> tuple[int, float | None] | None:
        """As `wgc.last_change`: the count of the newest frame of bytes of its own and when it came; None as `count`."""
        session = self._running(hwnd, with_frame=True)
        if session is None:
            return None
        with session._changed:
            return session.change_seq, session.change_at

    def set_update_ms(self, ms: int) -> bool:
        """The least time between two frames of a session from now on (MIN_UPDATE_MS; FAST_UPDATE_MS while the
        lettering lies over the viewer); a running session takes it up at once (`_Session.wake`), and none is started
        over for it, so False: whether one was."""
        m = self._m
        ms = max(1, int(ms))
        with m._lock:
            if ms == m._update_ms:
                return False
            m._update_ms = ms
            session = m._session
        if session is not None:
            session.wake()
        return False

    def update_ms(self) -> int:
        return self._m._update_ms

    def route(self) -> str:
        """Which way to a window's pixels is in use, for `taslation doctor`: ROUTE, or FALLBACK and why."""
        m = self._m
        with m._lock:
            ok = m._available()
        return m.ROUTE if ok else f"{m.FALLBACK} ({m._why})"
