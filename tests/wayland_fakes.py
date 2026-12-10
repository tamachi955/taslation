"""Stand-ins for what a Wayland session's parts answer, for the window-free tests of `taslation.capture.wayland`: a
compositor's side of the wire protocol (`FakeWire`, in the client's own process: no socket) and a session bus with
the ScreenCast portal on it (`FakeBus`, the other end of a socket pair, in a thread of its own). Nothing here starts a
program, opens a window or reaches a real compositor or bus."""

from __future__ import annotations

import os
import socket
import struct
import threading
from typing import Any, Callable

from taslation.capture.wayland import dbus, wire
from taslation.capture.wayland.wire import Args, u32, wstring

WIDTH, HEIGHT = 1280, 1024


def fixed(value: float) -> bytes:
    return struct.pack("<i", int(round(value * 256)))


class FakeWire(wire.Wire):
    """A compositor's side as the tests need it: the globals it offers (`offered`), every request kept with what its
    descriptors hold (`sent`), each new id checked to come next in order (a compositor refuses one that skips or
    repeats), and the events a request makes it send queued for the client's next read - a sync's answer, an
    output's facts and its xdg-output's, a configure for a layer surface committed without a picture, the buffer
    before let go, the output entered."""

    offered = {1: ("wl_compositor", 6), 2: ("wl_shm", 1), 3: ("zwlr_layer_shell_v1", 5), 4: ("wl_seat", 9),
               5: ("wl_output", 4), 6: ("wp_cursor_shape_manager_v1", 1), 7: ("zxdg_output_manager_v1", 3),
               8: ("wp_viewporter", 1)}
    output_facts = {"name": "HEADLESS-1", "at": (0, 0), "pixels": (WIDTH, HEIGHT), "scale": 1,
                    "logical": (WIDTH, HEIGHT)}
    last: "FakeWire"
    made: list["FakeWire"] = []

    def __init__(self, path: str | None = None, timeout: float = 5.0) -> None:
        self.sock = None
        self.next_id, self.inbox, self.handlers, self.errors, self.fds = 2, bytearray(), {}, [], []
        self.globals = dict(self.offered)
        self.registry = self.new_id()
        self.kinds = {1: "wl_display", self.registry: "wl_registry"}
        self.newest = self.registry
        self.sent: list[tuple[str, int, bytes, list[bytes]]] = []
        self.queue: list[tuple[int, int, bytes]] = []
        self.size, self.attached, self.mapped, self.serial = (0, 0), None, 0, 40
        self.roles: dict[int, int] = {}  # a layer surface -> its wl_surface
        self.role = self.surface = 0
        self.outputs: list[int] = []
        self.closed = False
        self.answer_configure = True
        FakeWire.last = self
        FakeWire.made.append(self)

    def _made(self, new: int, kind: str) -> None:
        assert new == self.newest + 1, f"{kind} {new} after {self.newest}"  # (in order, no gap)
        self.newest, self.kinds[new] = new, kind

    def event(self, obj: int, opcode: int, body: bytes = b"") -> None:
        self.queue.append((obj, opcode, body))

    def send(self, obj: int, opcode: int, args: bytes = b"", fds=()) -> None:
        if self.closed:
            raise wire.WireError("closed")
        kind, a = self.kinds.get(obj, "?"), Args(args)
        held = []
        for fd in fds:  # (what the compositor would map)
            os.lseek(fd, 0, os.SEEK_SET)
            held.append(os.read(fd, 1 << 23))
        self.sent.append((kind, opcode, args, held))
        if (kind, opcode) == ("wl_display", 0):  # sync
            new = a.u32()
            self._made(new, "wl_callback")
            self.event(new, 0, u32(0))
        elif (kind, opcode) == ("wl_registry", 0):  # bind
            _name, interface, _version, new = a.u32(), a.string(), a.u32(), a.u32()
            self._made(new, interface)
            if interface == "wl_seat":
                self.event(new, 0, u32(3))  # (a pointer and a keyboard)
            elif interface == "wl_output":
                self.outputs.append(new)
                f = self.output_facts
                self.event(new, 0, struct.pack("<iiiii", *f["at"], 300, 200, 0) + wstring("") + wstring("")
                           + struct.pack("<i", 0))  # geometry
                self.event(new, 1, u32(3) + struct.pack("<iii", *f["pixels"], 60000))  # mode (current, preferred)
                self.event(new, 3, struct.pack("<i", f["scale"]))  # scale
                self.event(new, 4, wstring(f["name"]))  # name
                self.event(new, 2)  # done
        elif (kind, opcode) == ("zxdg_output_manager_v1", 1):  # get_xdg_output(id, output)
            new = a.u32()
            self._made(new, "zxdg_output_v1")
            f = self.output_facts
            self.event(new, 0, struct.pack("<ii", *f["at"]))  # logical_position
            self.event(new, 1, struct.pack("<ii", *f["logical"]))  # logical_size
            self.event(new, 2)  # done
        elif kind == "wl_compositor":
            self._made(a.u32(), "wl_surface" if opcode == 0 else "wl_region")
        elif (kind, opcode) == ("wp_viewporter", 1):
            self._made(a.u32(), "wp_viewport")
        elif (kind, opcode) == ("zwlr_layer_shell_v1", 0):
            self.role, self.surface = a.u32(), a.u32()
            self.roles[self.role] = self.surface
            self._made(self.role, "zwlr_layer_surface_v1")
            self.attached, self.mapped = None, 0
        elif (kind, opcode) in (("wl_shm", 0), ("wl_shm_pool", 0)):
            self._made(a.u32(), "wl_shm_pool" if kind == "wl_shm" else "wl_buffer")
        elif kind == "wl_seat" and opcode in (0, 1):
            self._made(a.u32(), "wl_pointer" if opcode == 0 else "wl_keyboard")
        elif (kind, opcode) == ("wp_cursor_shape_manager_v1", 1):
            self._made(a.u32(), "wp_cursor_shape_device_v1")
        elif (kind, opcode) == ("zwlr_layer_surface_v1", 0):  # set_size
            self.size = (a.u32(), a.u32())
        elif (kind, opcode) == ("wl_surface", 1):  # attach
            self.attached = a.u32()
        elif (kind, opcode) == ("wl_surface", 6):  # commit
            self._commit(obj)

    def _commit(self, surface: int) -> None:
        if surface != self.surface:
            return
        if self.attached is None and not self.mapped:  # (no picture yet: the compositor's configure)
            if self.answer_configure:
                self.serial += 1
                size = (self.size[0] or WIDTH, self.size[1] or HEIGHT)
                self.event(self.role, 0, u32(self.serial) + u32(size[0]) + u32(size[1]))
        elif self.attached is not None:
            if not self.mapped:
                self.event(self.surface, 0, u32(self.outputs[0] if self.outputs else 0))  # enter
            elif self.mapped != self.attached:
                self.event(self.mapped, 0)  # (the picture before let go: wl_buffer.release)
            self.mapped = self.attached
        self.attached = None

    def pump(self, timeout: float) -> None:
        if self.closed:
            raise wire.WireError("closed")
        queue, self.queue = self.queue, []
        for obj, opcode, body in queue:
            handler = self.handlers.get(obj)
            if handler is not None:
                handler(opcode, Args(body, self.fds))
        self._close_fds()

    def dispatch(self) -> None:
        self.pump(0)

    def fileno(self) -> int:
        return -1 if self.closed else 99

    def close(self) -> None:
        self.closed = True
        self._close_fds()

    def requests(self, *skip: str) -> list[tuple[str, int]]:
        return [(kind, opcode) for kind, opcode, _a, _f in self.sent if kind not in ("wl_display", "wl_registry")
                and kind not in skip]

    def args_of(self, kind: str, opcode: int) -> list[tuple[bytes, list[bytes]]]:
        return [(a, f) for k, o, a, f in self.sent if (k, o) == (kind, opcode)]

    def id_of(self, kind: str) -> int:
        return max(i for i, k in self.kinds.items() if k == kind)


# ------------------------------------------------------------------ a session bus with the ScreenCast portal on it
PORTAL = "org.freedesktop.portal.Desktop"
PORTAL_PATH = "/org/freedesktop/portal/desktop"
SCREENCAST = "org.freedesktop.portal.ScreenCast"


class FakeBus:
    """The other end of a socket pair as a session bus and the portal answer it, in a thread of its own: the
    authentication (EXTERNAL, descriptors agreed), Hello, AddMatch, the ScreenCast portal's properties and its
    CreateSession / SelectSources / Start (each answered by a Response signal on the request's path, as the portal
    does after its dialog) and OpenPipeWireRemote (a descriptor sent beside the answer). `calls` keeps every method
    call as (interface, member, body); `responses` gives the code and results each request is answered with;
    `close_session` sends the session's Closed signal."""

    def __init__(self, source_types: int = 3, cursor_modes: int = 7, version: int = 5) -> None:
        self.sock: socket.socket | None = None  # (the newest connection's end: the signals go there)
        self.sockets: list[socket.socket] = []
        self.properties = {"AvailableSourceTypes": ("u", source_types), "AvailableCursorModes": ("u", cursor_modes),
                           "version": ("u", version)}
        self.calls: list[tuple[str, str, Any]] = []
        self.responses: dict[str, tuple[int, dict[str, tuple[str, Any]]]] = {
            "CreateSession": (0, {}), "SelectSources": (0, {}),
            "Start": (0, {"streams": ("a(ua{sv})", [(42, {"size": ("(ii)", (WIDTH, HEIGHT)),
                                                          "source_type": ("u", 2)})]),
                          "restore_token": ("s", "token-2")})}
        self.answer = True  # False: a request is never answered (a dialog no one answers)
        self.remote_fd: int | None = None  # what OpenPipeWireRemote sends (a pipe's end of the test's)
        self.session = ""
        self.serial = 1000
        self.auth: list[bytes] = []
        self.lock = threading.Lock()

    def connect(self) -> socket.socket:
        """A new connection: the client's end, its other end served by a thread of its own."""
        client, served = socket.socketpair()
        self.sock = served
        self.sockets += [client, served]
        threading.Thread(target=self._serve, args=(served,), daemon=True).start()
        return client

    def _serve(self, sock: socket.socket) -> None:
        buffer = bytearray()

        def line() -> bytes:
            nonlocal buffer
            while b"\r\n" not in buffer:
                data = sock.recv(4096)
                if not data:
                    raise EOFError
                buffer += data
            said, _, rest = bytes(buffer).partition(b"\r\n")
            buffer = bytearray(rest)
            return said

        try:
            first = sock.recv(1)
            assert first == b"\0"
            buffer += first[1:]
            while True:
                said = line()
                self.auth.append(said)
                if said.startswith(b"AUTH EXTERNAL"):
                    sock.sendall(b"OK 0123456789abcdef0123456789abcdef\r\n")
                elif said == b"NEGOTIATE_UNIX_FD":
                    sock.sendall(b"AGREE_UNIX_FD\r\n")
                elif said == b"BEGIN":
                    break
            reader = dbus.Reader()
            reader.inbox += buffer
            while True:
                for msg in reader.messages():
                    with self.lock:
                        self._handle(msg, sock)
                data = sock.recv(1 << 16)  # (the client sends no descriptor)
                if not data:
                    return
                reader.inbox += data
        except (EOFError, OSError):
            return

    def _send(self, sock: socket.socket, msg: dbus.Message, fds: list[int] | None = None) -> None:
        data = msg.encode()
        if fds:
            sock.sendmsg([data], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, struct.pack(f"{len(fds)}i", *fds))])
        else:
            sock.sendall(data)

    def _reply(self, call: dbus.Message, signature: str = "", body: tuple = (), fds: list[int] | None = None) -> None:
        self.serial += 1
        self._send(self._to, dbus.Message(dbus.METHOD_RETURN, self.serial, reply_serial=call.serial,
                                          destination=":1.7", signature=signature, body=body,
                                          unix_fds=len(fds or ())), fds)

    def _error(self, call: dbus.Message, name: str, text: str) -> None:
        self.serial += 1
        self._send(self._to, dbus.Message(dbus.ERROR, self.serial, reply_serial=call.serial, error_name=name,
                                          destination=":1.7", signature="s", body=(text,)))

    def signal(self, path: str, interface: str, member: str, signature: str, body: tuple,
               sock: socket.socket | None = None) -> None:
        """A signal to the connection *sock* (the newest where None)."""
        self.serial += 1
        self._send(sock or self.sock, dbus.Message(dbus.SIGNAL, self.serial, path=path, interface=interface,
                                                   member=member, sender=":1.2", signature=signature, body=body))

    _to: socket.socket

    def _handle(self, call: dbus.Message, sock: socket.socket) -> None:
        self._to = sock
        if call.kind != dbus.METHOD_CALL:
            return
        self.calls.append((call.interface, call.member, call.body))
        if call.member == "Hello":
            self._reply(call, "s", (":1.7",))
        elif call.member == "AddMatch" or call.member == "RemoveMatch":
            self._reply(call)
        elif call.interface == "org.freedesktop.DBus.Properties" and call.member == "Get":
            found = self.properties.get(call.body[1])
            if found is None:
                self._error(call, "org.freedesktop.DBus.Error.InvalidArgs", "no such property")
            else:
                self._reply(call, "v", (found,))
        elif call.interface == SCREENCAST and call.member in ("CreateSession", "SelectSources", "Start"):
            options = call.body[-1]
            token = options["handle_token"][1]
            handle = f"/org/freedesktop/portal/desktop/request/1_7/{token}"
            self._reply(call, "o", (handle,))
            if call.member == "CreateSession":
                self.session = f"/org/freedesktop/portal/desktop/session/1_7/{options['session_handle_token'][1]}"
            if not self.answer:
                return
            code, results = self.responses[call.member]
            if call.member == "CreateSession" and code == 0:
                results = dict(results, session_handle=("s", self.session))
            self.signal(handle, "org.freedesktop.portal.Request", "Response", "ua{sv}", (code, results), sock)
        elif call.interface == SCREENCAST and call.member == "OpenPipeWireRemote":
            if self.remote_fd is None:
                self._error(call, "org.freedesktop.portal.Error.Failed", "no remote")
            else:
                self._reply(call, "h", (0,), fds=[self.remote_fd])
        elif call.interface in ("org.freedesktop.portal.Session", "org.freedesktop.portal.Request") \
                and call.member == "Close":
            self._reply(call)
        else:
            self._error(call, "org.freedesktop.DBus.Error.UnknownMethod", f"no {call.member}")

    def close_session(self) -> None:
        self.signal(self.session, "org.freedesktop.portal.Session", "Closed", "a{sv}", ({},))

    def close(self) -> None:
        for s in self.sockets:
            try:
                s.close()
            except OSError:
                pass


def wait(predicate: Callable[[], Any], timeout: float = 5.0) -> Any:
    import time

    end = time.monotonic() + timeout
    while time.monotonic() < end:
        found = predicate()
        if found:
            return found
        time.sleep(0.01)
    return predicate()
