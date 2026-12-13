"""The viewer's window shared with TASlation in a Wayland session: xdg-desktop-portal's ScreenCast interface on the
session bus (`dbus`), the one way a Wayland program is given another program's pixels.

* What is asked: a session whose source is the viewer's window (the portal offers no window: `Refused`
  "no-window-source") - and, in the same dialog, the screen it is on where the portal can share both and tells each
  stream's kind (its source types, its version 3 on: `types` window and monitor, `multiple`), so that a viewer in a
  window that does not fill the screen is found on it (`place`, `screen`) -, the pointer left out of its frames
  (cursor mode Hidden where the portal has it), kept across starts where the portal can (persist mode 2, from its
  version 4). The person chooses in the desktop's own dialog; TASlation sends no key and no click to it, and waits for
  the person's answer as long as the dialog is open (ASK_S at most, or until told to stop).
* The answer: the window stream's PipeWire node, its size and place where the portal tells them (`Shared`), the
  screen's stream where one was chosen too (`Shared.screen`; the streams sorted by their `source_type`, the first
  window's and the first screen's taken), and a descriptor of a PipeWire connection that reaches the session's
  streams alone (OpenPipeWireRemote): the frames are read on it (`stream`). Each pipeline after the first is given a
  connection of its own (`remote`: OpenPipeWireRemote asked again on the same session), as one connection is not
  taken up again by a second client. A screen chosen without a window is no share (`Refused` "screen-only"): the
  window stream is the one source of what is read.
* The screen alone (*screen* True): a session of its own whose source is a screen (the portal offers none: `Refused`
  "no-screen-source"), asked only by the person's own act where the viewer's window was shared without one
  (`screen.ask`), with a restore token of its own (`SCREEN_TOKEN_FILE`).
* The restore token: where the portal gives one, it is kept in the state folder (`TOKEN_FILE`, `SCREEN_TOKEN_FILE`
  for the screen's own session; readable and writable by the user alone, replaced at each start that gives one,
  dropped at a start that gives none or fails), and given back at the next start, which then needs no dialog where
  the desktop allows it. `forget_token` drops them all: the next start asks the person again.
* Sharing ends when the person stops it in the desktop's own way, or the window goes: the portal's Session.Closed
  (`closed`); TASlation never starts a new share by itself after that (`stream`: a way to share again).

Only the session bus is used: no file but the token's, nothing of the network."""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from . import dbus

PORTAL, PORTAL_PATH = "org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop"
SCREENCAST = "org.freedesktop.portal.ScreenCast"
REQUEST, SESSION = "org.freedesktop.portal.Request", "org.freedesktop.portal.Session"
SOURCE_MONITOR, SOURCE_WINDOW = 1, 2  # the portal's source types (a bit each)
CURSOR_HIDDEN = 1  # the portal's cursor modes: Hidden 1, Embedded 2, Metadata 4
PERSIST_KEPT = 2  # persist mode: kept until the person revokes it (the portal's version 4 on)
RESPONSE_OK, RESPONSE_CANCELLED = 0, 1  # a request's Response: 0 done, 1 cancelled by the person, 2 another end
TOKEN_FILE = "wayland-share.token"
SCREEN_TOKEN_FILE = "wayland-screen.token"  # (the screen's own session's: `ScreenCast(screen=True)`)
TOKEN_FILES = (TOKEN_FILE, SCREEN_TOKEN_FILE)
BOTH_FROM = 3  # the portal's version from which each stream tells its kind (`source_type`): one dialog for both
ASK_S = 600.0  # how long the portal's dialog may stay open before the request is closed
CALL_S = 25.0  # how long a call waits for its answer (the dialog is waited for apart: ASK_S)
TOKEN_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.")
# why a share was not had (`Refused.why`), each said to the person in its own words (`capture.wayland.desktop`)
NO_PORTAL, NO_WINDOW_SOURCE, DECLINED, FAILED, NO_REMOTE = (
    "no-portal", "no-window-source", "declined", "failed", "no-remote")
SCREEN_ONLY, NO_SCREEN_SOURCE = "screen-only", "no-screen-source"


class Refused(Exception):
    """No window shared: *why* is one of NO_PORTAL, NO_WINDOW_SOURCE, DECLINED, FAILED, NO_REMOTE, SCREEN_ONLY (a
    screen chosen without a window), NO_SCREEN_SOURCE (the screen's own session: no screen to share); *detail* says
    more for the log (a D-Bus error's name, a response's code), never a window's title."""

    def __init__(self, why: str, detail: str = "") -> None:
        super().__init__(f"{why}: {detail}" if detail else why)
        self.why, self.detail = why, detail


@dataclass
class Screen:
    """A screen shared beside the window, in the same session: its stream's PipeWire node, its size and place in the
    compositor's logical coordinates where the portal tells them."""

    node: int
    size: tuple[int, int] | None = None
    position: tuple[int, int] | None = None


@dataclass
class Shared:
    """A window shared (the screen's own session: a screen): its PipeWire node, the descriptor of the PipeWire
    connection that reaches it (the holder's; -1 for none: the session's own PipeWire daemon), its size and place in
    the compositor's logical coordinates where the portal tells them, whether the start was a restored one (no
    dialog); the screen shared with it in the same dialog (*screen*, None for none), whether the portal can share a
    screen (*screens*: its source types) and how many windows were chosen (*windows*: the first is read)."""

    node: int
    fd: int = -1
    size: tuple[int, int] | None = None
    position: tuple[int, int] | None = None
    restored: bool = False
    screen: Screen | None = None
    screens: bool = False
    windows: int = 1


# ------------------------------------------------------------------ the restore token
def token_path(state_dir: Path | str, name: str = TOKEN_FILE) -> Path:
    return Path(state_dir) / name


def load_token(state_dir: Path | str | None, name: str = TOKEN_FILE) -> str:
    """The restore token kept (*name*: the window's share's, or the screen's own session's), "" for none (or one that
    is not a token: a file of another's making is not given to the portal)."""
    if state_dir is None:
        return ""
    try:
        text = token_path(state_dir, name).read_text("ascii").strip()
    except (OSError, UnicodeDecodeError):
        return ""
    return text if 0 < len(text) <= 256 and set(text) <= TOKEN_CHARS else ""


def save_token(state_dir: Path | str | None, token: str, name: str = TOKEN_FILE) -> bool:
    """*token* kept in place of the one before, readable and writable by the user alone (written to a new file of mode
    0600 and moved over the old one); "" drops it. Whether it is so."""
    if state_dir is None:
        return False
    if not token or not set(token) <= TOKEN_CHARS or len(token) > 256:
        return forget_token(state_dir, name)
    path = token_path(state_dir, name)
    part = path.with_name(f"{path.name}.{secrets.token_hex(4)}.part")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(fd, "w", encoding="ascii") as f:
            f.write(token + "\n")
        os.replace(part, path)
        return True
    except OSError:
        try:
            part.unlink()
        except OSError:
            pass
        return False


def forget_token(state_dir: Path | str | None, name: str | None = None) -> bool:
    """The restore token *name* dropped - every one kept (the window's share's and the screen's own session's) where
    None -: the next share asks the person again. Whether none of them is kept now."""
    if state_dir is None:
        return True
    gone = True
    for one in (name,) if name else TOKEN_FILES:
        try:
            token_path(state_dir, one).unlink()
        except FileNotFoundError:
            continue
        except OSError:
            gone = False
    return gone


# ------------------------------------------------------------------ the streams of a start
def _pair(value: Any) -> tuple[int, int] | None:
    return (int(value[0]), int(value[1])) if value else None


def sort_streams(streams: list[tuple[int, dict[str, Any]]], told: bool
                 ) -> tuple[list[tuple[int, dict[str, Any]]], list[tuple[int, dict[str, Any]]]]:
    """A start's streams sorted by their kind (`source_type`): (the windows', the screens'), each in the portal's
    order. A stream that tells no kind is a window's where only a window was asked (*told* False: the portal before
    version 3), and is left out where both were (nothing tells what it is)."""
    windows, screens = [], []
    for node, props in streams:
        kind = int(props.get("source_type", 0) or 0)
        if kind == SOURCE_WINDOW or (kind == 0 and not told):
            windows.append((node, props))
        elif kind == SOURCE_MONITOR:
            screens.append((node, props))
    return windows, screens


def kinds_of(streams: list[tuple[int, dict[str, Any]]]) -> list[int]:
    return [int(props.get("source_type", 0) or 0) for _node, props in streams]


# ------------------------------------------------------------------ the portal
class ScreenCast:
    """One share of a window through the portal (see the module) - of a screen alone with *screen* -: `start` asks for
    it - with the token kept in *state_dir*, where there is one - and gives what was shared, `closed` says whether it
    has ended, `close` ends it. *bus* makes the session bus's connection (`dbus.Bus`; a test's stand-in). Used by one
    thread at a time."""

    def __init__(self, state_dir: Path | str | None = None, bus: Callable[[], dbus.Bus] = dbus.Bus,
                 screen: bool = False) -> None:
        self.state_dir = state_dir
        self.screen_only = bool(screen)
        self.token_file = SCREEN_TOKEN_FILE if screen else TOKEN_FILE
        self._make_bus = bus
        self.bus: dbus.Bus | None = None
        self.session = ""
        self.shared: Shared | None = None
        self.both = False  # (whether the dialog asks for the screen as well as the window: `stream.asking_both`)
        self.ended = False
        self._count = 0
        self._closed_rule = ""

    def _connect(self) -> dbus.Bus:
        if self.bus is None:
            try:
                self.bus = self._make_bus()
            except dbus.DBusError as e:
                raise Refused(NO_PORTAL, f"no session bus ({e})") from None
        return self.bus

    def facts(self) -> dict[str, int]:
        """The portal's ScreenCast as it says it is: {"version", "sources", "cursors"} (0 where it does not say);
        Refused(NO_PORTAL) where it is not on the bus."""
        bus = self._connect()
        found = {}
        for key, name in (("version", "version"), ("sources", "AvailableSourceTypes"),
                          ("cursors", "AvailableCursorModes")):
            try:
                found[key] = int(bus.get_property(PORTAL, PORTAL_PATH, SCREENCAST, name))
            except dbus.DBusError as e:
                if key == "version":
                    raise Refused(NO_PORTAL, e.name or str(e)) from None
                found[key] = 0
        return found

    def _token(self) -> str:
        self._count += 1
        return f"taslation{os.getpid()}_{self._count}_{secrets.token_hex(3)}"

    def _request(self, method: str, signature: str, args: tuple, options: dict[str, Any],
                 stop: Callable[[], bool] | None, wait_s: float) -> tuple[int, dict[str, Any]]:
        """A request of the portal's and its Response, awaited up to *wait_s* (the request closed where none came or
        *stop* said so: Refused(DECLINED)): (code, results)."""
        bus = self._connect()
        token = self._token()
        sender = bus.unique_name.lstrip(":").replace(".", "_")
        handle = f"{PORTAL_PATH}/request/{sender}/{token}"
        rule = f"type='signal',interface='{REQUEST}',member='Response',path='{handle}'"
        bus.add_match(rule)
        paths = {handle}
        try:
            try:
                returned = bus.call(PORTAL, PORTAL_PATH, SCREENCAST, method, signature,
                                    args + (dict(options, handle_token=("s", token)),), CALL_S)[0]
            except dbus.DBusError as e:
                raise Refused(FAILED, f"{method}: {e.name or e}") from None
            if returned != handle:  # (a portal before version 0.9 makes its own path: asked for too)
                bus.add_match(f"type='signal',interface='{REQUEST}',member='Response',path='{returned}'")
                paths.add(returned)
            got = bus.wait_signal(lambda m: m.interface == REQUEST and m.member == "Response" and m.path in paths,
                                  wait_s, stop)
            if got is None:
                try:
                    bus.call(PORTAL, returned, REQUEST, "Close", timeout=5.0)
                except dbus.DBusError:
                    pass
                raise Refused(DECLINED, f"{method}: no answer")
            code, results = got.body
            return int(code), {k: v[1] for k, v in dict(results).items()}
        finally:
            bus.remove_match(rule)

    def start(self, stop: Callable[[], bool] | None = None) -> Shared:
        """The window shared (see the module), or the one shared already while its session lasts; Refused where it
        is not. The restore token is replaced or dropped on the way (`save_token`, `forget_token`)."""
        if self.shared is not None and not self.closed():
            return self.shared
        self.close()
        self.ended = False
        facts = self.facts()
        if self.screen_only and not facts["sources"] & SOURCE_MONITOR:
            raise Refused(NO_SCREEN_SOURCE, f"source types {facts['sources']}")
        if not self.screen_only and not facts["sources"] & SOURCE_WINDOW:
            raise Refused(NO_WINDOW_SOURCE, f"source types {facts['sources']}")
        kept = load_token(self.state_dir, self.token_file) if facts["version"] >= 4 else ""
        try:
            shared = self._start(facts, kept, stop)
        except Refused:
            forget_token(self.state_dir, self.token_file)  # (a token given to a start that failed is spent, or was
            self.close()  # the cause)
            raise
        self.shared = shared
        return shared

    def _start(self, facts: dict[str, int], kept: str, stop: Callable[[], bool] | None) -> Shared:
        bus = self._connect()
        code, results = self._request("CreateSession", "a{sv}", (),
                                      {"session_handle_token": ("s", self._token())}, stop, CALL_S)
        if code != RESPONSE_OK or not results.get("session_handle"):
            raise Refused(FAILED, f"CreateSession answered {code}")
        self.session = str(results["session_handle"])
        self._closed_rule = f"type='signal',interface='{SESSION}',member='Closed',path='{self.session}'"
        bus.add_match(self._closed_rule)
        both = not self.screen_only and bool(facts["sources"] & SOURCE_MONITOR) and facts["version"] >= BOTH_FROM
        self.both = both
        if self.screen_only:
            options: dict[str, Any] = {"types": ("u", SOURCE_MONITOR), "multiple": ("b", False)}
        elif both:  # (one dialog: the window, and the screen it is on where the person chooses one too)
            options = {"types": ("u", SOURCE_WINDOW | SOURCE_MONITOR), "multiple": ("b", True)}
        else:
            options = {"types": ("u", SOURCE_WINDOW), "multiple": ("b", False)}
        if facts["cursors"] & CURSOR_HIDDEN:
            options["cursor_mode"] = ("u", CURSOR_HIDDEN)
        if facts["version"] >= 4:
            options["persist_mode"] = ("u", PERSIST_KEPT)
            if kept:
                options["restore_token"] = ("s", kept)
        code, _results = self._request("SelectSources", "oa{sv}", (self.session,), options, stop, CALL_S)
        if code != RESPONSE_OK:
            raise Refused(FAILED, f"SelectSources answered {code}")
        code, results = self._request("Start", "osa{sv}", (self.session, ""), {}, stop, ASK_S)
        if code == RESPONSE_CANCELLED:
            raise Refused(DECLINED, "the person cancelled")
        if code != RESPONSE_OK:
            raise Refused(FAILED, f"Start answered {code}")
        streams = [(int(node), {k: v[1] for k, v in dict(props).items()})
                   for node, props in list(results.get("streams") or [])]
        if not streams:
            raise Refused(FAILED, "Start gave no stream")
        windows, screens = sort_streams(streams, both or self.screen_only)
        if self.screen_only:  # (a stream that tells no kind is the screen asked for)
            windows = screens or [s for s in streams if not s[1].get("source_type")]
            screens = []
            if not windows:
                raise Refused(FAILED, f"no screen among the streams' source types {kinds_of(streams)}")
        elif not windows:
            if screens and both:
                raise Refused(SCREEN_ONLY, f"the streams' source types {kinds_of(streams)}")
            raise Refused(NO_WINDOW_SOURCE, f"the stream's source type {streams[0][1].get('source_type')}")
        save_token(self.state_dir, str(results.get("restore_token") or ""), self.token_file)
        fd = self._open_remote()
        node, props = windows[0]
        screen = None
        if screens:
            got, facts_of = screens[0]
            screen = Screen(got, _pair(facts_of.get("size")), _pair(facts_of.get("position")))
        return Shared(node, fd, _pair(props.get("size")), _pair(props.get("position")), restored=bool(kept),
                      screen=screen, screens=bool(facts["sources"] & SOURCE_MONITOR), windows=len(windows))

    def _open_remote(self) -> int:
        """A descriptor of a new PipeWire connection that reaches the session's stream alone (OpenPipeWireRemote);
        Refused(NO_REMOTE) where the portal gives none."""
        bus = self._connect()
        try:
            index = int(bus.call(PORTAL, PORTAL_PATH, SCREENCAST, "OpenPipeWireRemote", "oa{sv}", (self.session, {}),
                                 CALL_S)[0])
        except dbus.DBusError as e:
            raise Refused(NO_REMOTE, e.name or str(e)) from None
        fds, bus.last_fds = list(bus.last_fds), []
        fd = fds.pop(index) if 0 <= index < len(fds) else -1
        for other in fds:
            os.close(other)
        if fd < 0:
            raise Refused(NO_REMOTE, "no descriptor came with the answer")
        return fd

    def remote(self) -> int:
        """A new PipeWire connection to the share in use, for a pipeline after its first (see the module): the
        caller's to close. Refused(NO_REMOTE) where there is no share or the portal gives none."""
        if self.shared is None or self.closed():
            raise Refused(NO_REMOTE, "no share")
        return self._open_remote()

    def closed(self) -> bool:
        """Whether the share has ended: the portal said its session closed (the person stopped it, the window
        went), or the bus's connection broke. Read without waiting."""
        if self.ended:
            return True
        if self.bus is None or not self.session:
            return self.shared is None
        try:
            self.bus.poll()
            got = self.bus.wait_signal(lambda m: m.interface == SESSION and m.member == "Closed"
                                       and m.path == self.session, 0)
        except dbus.DBusError:
            got = True
        if got:
            self.ended = True
        return self.ended

    def close(self) -> None:
        """The share ended (the portal's session closed) and everything of it let go: the PipeWire connection's
        descriptor, the bus's connection. The token stays (`forget_token` drops it)."""
        shared, self.shared = self.shared, None
        if shared is not None and shared.fd >= 0:
            try:
                os.close(shared.fd)
            except OSError:
                pass
        bus, self.bus = self.bus, None
        if bus is not None:
            if self.session and not self.ended:
                try:
                    bus.call(PORTAL, self.session, SESSION, "Close", timeout=5.0)
                except dbus.DBusError:
                    pass
            bus.close()
        self.session = ""
