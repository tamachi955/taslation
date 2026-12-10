"""The viewer's window shared with TASlation in a Wayland session: xdg-desktop-portal's ScreenCast interface on the
session bus (`dbus`), the one way a Wayland program is given another program's pixels.

* What is asked: a session of one source, a window (the portal offers no window: `Refused` "no-window-source"), the
  pointer left out of its frames (cursor mode Hidden where the portal has it), kept across starts where the portal
  can (persist mode 2, from its version 4). The person chooses the window in the desktop's own dialog; TASlation
  sends no key and no click to it, and waits for the person's answer as long as the dialog is open (ASK_S at most,
  or until told to stop).
* The answer: the stream's PipeWire node, its size and place where the portal tells them (`Shared`), and a
  descriptor of a PipeWire connection that reaches that stream alone (OpenPipeWireRemote): the frames are read on it
  (`stream`). Each pipeline after the first is given a connection of its own (`remote`: OpenPipeWireRemote asked
  again on the same session), as one connection is not taken up again by a second client.
* The restore token: where the portal gives one, it is kept in the state folder (`TOKEN_FILE`, readable and writable
  by the user alone, replaced at each start that gives one, dropped at a start that gives none or fails), and given
  back at the next start, which then needs no dialog where the desktop allows it. `forget_token` drops it: the next
  start asks the person again.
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
ASK_S = 600.0  # how long the portal's dialog may stay open before the request is closed
CALL_S = 25.0  # how long a call waits for its answer (the dialog is waited for apart: ASK_S)
TOKEN_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.")
# why a share was not had (`Refused.why`), each said to the person in its own words (`capture.wayland.texts`)
NO_PORTAL, NO_WINDOW_SOURCE, DECLINED, FAILED, NO_REMOTE = (
    "no-portal", "no-window-source", "declined", "failed", "no-remote")


class Refused(Exception):
    """No window shared: *why* is one of NO_PORTAL, NO_WINDOW_SOURCE, DECLINED, FAILED, NO_REMOTE; *detail* says more
    for the log (a D-Bus error's name, a response's code), never a window's title."""

    def __init__(self, why: str, detail: str = "") -> None:
        super().__init__(f"{why}: {detail}" if detail else why)
        self.why, self.detail = why, detail


@dataclass
class Shared:
    """A window shared: its PipeWire node, the descriptor of the PipeWire connection that reaches it (the holder's;
    -1 for none: the session's own PipeWire daemon), its size and place in the compositor's logical coordinates where
    the portal tells them, and whether the start was a restored one (no dialog)."""

    node: int
    fd: int = -1
    size: tuple[int, int] | None = None
    position: tuple[int, int] | None = None
    restored: bool = False


# ------------------------------------------------------------------ the restore token
def token_path(state_dir: Path | str) -> Path:
    return Path(state_dir) / TOKEN_FILE


def load_token(state_dir: Path | str | None) -> str:
    """The restore token kept, "" for none (or one that is not a token: a file of another's making is not given to the
    portal)."""
    if state_dir is None:
        return ""
    try:
        text = token_path(state_dir).read_text("ascii").strip()
    except (OSError, UnicodeDecodeError):
        return ""
    return text if 0 < len(text) <= 256 and set(text) <= TOKEN_CHARS else ""


def save_token(state_dir: Path | str | None, token: str) -> bool:
    """*token* kept in place of the one before, readable and writable by the user alone (written to a new file of mode
    0600 and moved over the old one); "" drops it. Whether it is so."""
    if state_dir is None:
        return False
    if not token or not set(token) <= TOKEN_CHARS or len(token) > 256:
        return forget_token(state_dir)
    path = token_path(state_dir)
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


def forget_token(state_dir: Path | str | None) -> bool:
    """The restore token dropped: the next share asks the person again. Whether none is kept now."""
    if state_dir is None:
        return True
    try:
        token_path(state_dir).unlink()
    except FileNotFoundError:
        return True
    except OSError:
        return False
    return True


# ------------------------------------------------------------------ the portal
class ScreenCast:
    """One share of a window through the portal (see the module): `start` asks for it - with the token kept in
    *state_dir*, where there is one - and gives what was shared, `closed` says whether it has ended, `close` ends it.
    *bus* makes the session bus's connection (`dbus.Bus`; a test's stand-in). Used by one thread at a time."""

    def __init__(self, state_dir: Path | str | None = None, bus: Callable[[], dbus.Bus] = dbus.Bus) -> None:
        self.state_dir = state_dir
        self._make_bus = bus
        self.bus: dbus.Bus | None = None
        self.session = ""
        self.shared: Shared | None = None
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
        if not facts["sources"] & SOURCE_WINDOW:
            raise Refused(NO_WINDOW_SOURCE, f"source types {facts['sources']}")
        kept = load_token(self.state_dir) if facts["version"] >= 4 else ""
        try:
            shared = self._start(facts, kept, stop)
        except Refused:
            forget_token(self.state_dir)  # (a token given to a start that failed is spent, or was the cause)
            self.close()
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
        options: dict[str, Any] = {"types": ("u", SOURCE_WINDOW), "multiple": ("b", False)}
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
        streams = list(results.get("streams") or [])
        if not streams:
            raise Refused(FAILED, "Start gave no stream")
        node, props = streams[0]
        props = {k: v[1] for k, v in dict(props).items()}
        if props.get("source_type", SOURCE_WINDOW) not in (SOURCE_WINDOW, 0):
            raise Refused(NO_WINDOW_SOURCE, f"the stream's source type {props.get('source_type')}")
        save_token(self.state_dir, str(results.get("restore_token") or ""))
        fd = self._open_remote()
        size, position = props.get("size"), props.get("position")
        return Shared(int(node), fd, tuple(size) if size else None, tuple(position) if position else None,
                      restored=bool(kept))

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
