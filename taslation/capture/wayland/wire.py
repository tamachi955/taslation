"""A Wayland client of TASlation's own, in pure Python: the wire protocol spoken on the compositor's socket with the
standard library alone - no toolkit, no binding of libwayland -, for what the window's part asks of a Wayland session
itself (`capture.wayland`): the globals the compositor offers - whether it has the layer shell decides which kind of
see-through surface the layer uses (`shell.overlay_kind`) -, its outputs with their places and sizes in the
compositor's logical coordinates (`outputs`), and the connections of the layer's surfaces (`shell.LayerOverlay`).

* A connection is a Unix socket: $WAYLAND_DISPLAY where it is a path, else that name in $XDG_RUNTIME_DIR
  (`socket_path`); nothing else is reached, nothing of the network.
* A message is the object's id, its size and opcode, then its arguments as 32-bit words (a string and an array with
  their length, padded to a word); a descriptor argument travels beside the bytes (SCM_RIGHTS), in the messages' order
  (`Args.fd`), and a request's descriptors are the compositor's own copies once it is sent (`Wire.send`).
* Events are read as they come (`Wire.pump`, `Wire.dispatch`) and handed to each object's handler; `Wire.roundtrip`
  waits until the compositor has handled every request sent before it (wl_display.sync). A protocol error the
  compositor sends is kept (`Wire.errors`) and said when it closes the connection (`WireError`).

A connection is used by one thread at a time: the layer's thread for its surfaces, the caller's for a question."""

from __future__ import annotations

import array
import os
import select
import socket
import struct
import time
from dataclasses import dataclass
from typing import Callable, Mapping

DISPLAY = 1  # wl_display's id: the object every connection begins with
READ_FDS = 28  # descriptors one read takes beside its bytes (libwayland's own bound)
# wl_output's transforms that turn the output a quarter (90, 270 and their flipped ones): its mode's width is its height
QUARTER_TURNS = (1, 3, 5, 7)


class WireError(OSError):
    """No compositor to reach, a connection it closed (with its protocol error, where it sent one), no answer in
    time."""


def socket_path(environ: Mapping[str, str] | None = None) -> str:
    """The compositor's socket: $WAYLAND_DISPLAY where it is a path, else that name ("wayland-0" where it is not set,
    as libwayland takes it) in $XDG_RUNTIME_DIR; "" without a runtime folder."""
    environ = os.environ if environ is None else environ
    name = environ.get("WAYLAND_DISPLAY") or "wayland-0"
    if name.startswith("/"):
        return name
    runtime = environ.get("XDG_RUNTIME_DIR", "")
    return f"{runtime.rstrip('/')}/{name}" if runtime else ""


# ------------------------------------------------------------------ the wire's words
def u32(value: int) -> bytes:
    return struct.pack("<I", int(value) & 0xFFFFFFFF)


def i32(value: int) -> bytes:
    return struct.pack("<i", int(value))


def fixed(value: float) -> bytes:
    """A wl_fixed argument (signed 24.8)."""
    return struct.pack("<i", int(round(float(value) * 256)))


def wstring(text: str | None) -> bytes:
    """A string argument: its length with the NUL, the bytes, the NUL, padded to 32 bits; None is the null string."""
    if text is None:
        return u32(0)
    data = text.encode("utf-8") + b"\0"
    return u32(len(data)) + data + b"\0" * (-len(data) % 4)


def message(obj: int, opcode: int, args: bytes = b"") -> bytes:
    """A request: the object's id, then the size (with the header's 8 bytes) in the upper 16 bits and the opcode in
    the lower, then the arguments."""
    return struct.pack("<II", obj, ((8 + len(args)) << 16) | opcode) + args


def split_messages(buffer: bytearray) -> list[tuple[int, int, bytes]]:
    """The whole messages at the start of *buffer*, taken out of it: (object id, opcode, arguments)."""
    out = []
    while len(buffer) >= 8:
        obj, word = struct.unpack_from("<II", buffer)
        size, opcode = word >> 16, word & 0xFFFF
        if size < 8:
            raise WireError(f"a message of {size} bytes")
        if len(buffer) < size:
            break
        out.append((obj, opcode, bytes(buffer[8:size])))
        del buffer[:size]
    return out


class Args:
    """An event's arguments, read in their order; *fds*: the descriptors received and not yet taken (`fd`)."""

    def __init__(self, body: bytes, fds: list[int] | None = None) -> None:
        self.body, self.at = body, 0
        self.fds = fds if fds is not None else []

    def u32(self) -> int:
        value = struct.unpack_from("<I", self.body, self.at)[0]
        self.at += 4
        return value

    def i32(self) -> int:
        value = struct.unpack_from("<i", self.body, self.at)[0]
        self.at += 4
        return value

    def fixed(self) -> float:
        """A wl_fixed argument (signed 24.8)."""
        return self.i32() / 256.0

    def string(self) -> str | None:
        size = self.u32()
        if size == 0:
            return None
        raw = self.body[self.at: self.at + size - 1]
        self.at += size + (-size % 4)
        return raw.decode("utf-8", "replace")

    def array(self) -> bytes:
        size = self.u32()
        raw = self.body[self.at: self.at + size]
        self.at += size + (-size % 4)
        return raw

    def fd(self) -> int:
        """The descriptor the event carried - sent beside its bytes, which have no room for it, in the events' order -,
        now the handler's to close; -1 where none came. A handler of an event that carries one takes it."""
        return self.fds.pop(0) if self.fds else -1


Handler = Callable[[int, Args], None]


class Wire:
    """One connection to the compositor (see the module): the registry's globals read as it is made (`globals`: name ->
    (interface, version)), objects bound by name (`bind`), new ids in order (`new_id`), events handed to each object's
    handler (`handlers`). WireError where there is no compositor to reach at *path* (`socket_path` where None)."""

    def __init__(self, path: str | None = None, timeout: float = 5.0) -> None:
        path = socket_path() if path is None else path
        if not path:
            raise WireError("no Wayland compositor's socket: XDG_RUNTIME_DIR is not set")
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            self.sock.settimeout(timeout)
            self.sock.connect(path)
        except OSError as e:
            self.sock.close()
            raise WireError(f"no Wayland compositor answers at {path} ({type(e).__name__})") from None
        self.next_id = 2  # (1 is wl_display)
        self.inbox = bytearray()
        self.handlers: dict[int, Handler] = {}
        self.errors: list[str] = []
        self.globals: dict[int, tuple[str, int]] = {}
        self.fds: list[int] = []  # descriptors received and not yet taken by an event's handler (`Args.fd`)
        self.registry = self.new_id()
        self.handlers[self.registry] = self._registry_event
        try:
            self.send(DISPLAY, 1, u32(self.registry))  # wl_display.get_registry
            self.roundtrip(timeout)
        except BaseException:
            self.close()
            raise

    def new_id(self) -> int:
        self.next_id += 1
        return self.next_id - 1

    def send(self, obj: int, opcode: int, args: bytes = b"", fds: tuple[int, ...] | list[int] = ()) -> None:
        """A request; *fds*, its descriptor arguments (which take no room in its bytes), sent beside it (SCM_RIGHTS):
        the compositor has descriptors of its own of them once it is sent, and the caller closes its own."""
        data = message(obj, opcode, args)
        try:
            if fds:
                self.sock.sendmsg([data], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, array.array("i", fds).tobytes())])
            else:
                self.sock.sendall(data)
        except OSError as e:
            raise WireError(f"the compositor's connection failed ({type(e).__name__})" + self._said()) from None

    def _said(self) -> str:
        return f": {self.errors[-1]}" if self.errors else ""

    def _registry_event(self, opcode: int, args: Args) -> None:
        if opcode == 0:  # global(name, interface, version)
            name = args.u32()
            interface = args.string() or ""
            self.globals[name] = (interface, args.u32())
        elif opcode == 1:  # global_remove(name)
            self.globals.pop(args.u32(), None)

    def pump(self, timeout: float) -> None:
        """What the compositor has sent, waited for up to *timeout* seconds, read and handed on."""
        try:
            ready = select.select([self.sock], [], [], max(0.0, timeout))[0]
            if not ready:
                return
            data, ancillary, _flags, _address = self.sock.recvmsg(1 << 16, socket.CMSG_SPACE(READ_FDS * 4))
        except OSError as e:
            raise WireError(f"the compositor's connection failed ({type(e).__name__})" + self._said()) from None
        for level, kind, payload in ancillary:  # (kept for the handler of the event that carries it)
            if level == socket.SOL_SOCKET and kind == socket.SCM_RIGHTS:
                fds = array.array("i")
                fds.frombytes(payload[: len(payload) - len(payload) % fds.itemsize])
                self.fds.extend(fds)
        if not data:
            raise WireError("the compositor closed the connection" + self._said())
        self.inbox += data
        for obj, opcode, body in split_messages(self.inbox):
            if obj == DISPLAY:
                args = Args(body)
                if opcode == 0:  # wl_display.error(object, code, message)
                    self.errors.append(f"object {args.u32()} error {args.u32()}: {args.string()}")
                elif opcode == 1:  # wl_display.delete_id(id): the id may be used again (this client never does)
                    self.handlers.pop(args.u32(), None)
                continue
            handler = self.handlers.get(obj)
            if handler is not None:
                handler(opcode, Args(body, self.fds))
        if not self.inbox:  # (every whole message handled: a descriptor no handler took is closed)
            self._close_fds()

    def _close_fds(self) -> None:
        for fd in self.fds:
            try:
                os.close(fd)
            except OSError:
                pass
        self.fds.clear()

    def dispatch(self) -> None:
        """Every event the compositor has sent so far read and handed on, without waiting for more."""
        while select.select([self.sock], [], [], 0)[0]:
            self.pump(0)

    def roundtrip(self, timeout: float = 5.0) -> None:
        """Every request sent so far handled by the compositor and its events read (wl_display.sync); WireError where
        no answer came within *timeout* seconds."""
        callback, done = self.new_id(), []
        self.handlers[callback] = lambda _opcode, _args: done.append(True)
        self.send(DISPLAY, 0, u32(callback))
        end = time.monotonic() + timeout
        try:
            while not done:
                left = end - time.monotonic()
                if left <= 0:
                    raise WireError("the compositor did not answer in time" + self._said())
                self.pump(left)
        finally:
            self.handlers.pop(callback, None)

    def find(self, interface: str) -> tuple[int, int] | None:
        """(name, version) of the first global of *interface*; None where the compositor has none."""
        for name, (found, version) in sorted(self.globals.items()):
            if found == interface:
                return name, version
        return None

    def bind(self, name: int, interface: str, version: int, handler: Handler | None = None) -> int:
        """The global *name* bound as *interface* at *version*: the new object's id (its events to *handler*)."""
        new = self.new_id()
        if handler is not None:
            self.handlers[new] = handler
        self.send(self.registry, 0, u32(name) + wstring(interface) + u32(version) + u32(new))  # wl_registry.bind
        return new

    def fileno(self) -> int:
        """The connection's descriptor, for a wait on it with others; -1 once closed."""
        try:
            return self.sock.fileno()
        except OSError:
            return -1

    def close(self) -> None:
        self._close_fds()
        try:
            self.sock.close()
        except OSError:
            pass


# ------------------------------------------------------------------ what the compositor offers
def offered(path: str | None = None, timeout: float = 5.0) -> dict[str, int]:
    """The interfaces of the globals the compositor offers, each with its version (the highest where it offers
    several); WireError where none answers."""
    wire = Wire(path, timeout)
    try:
        found: dict[str, int] = {}
        for interface, version in wire.globals.values():
            found[interface] = max(version, found.get(interface, 0))
        return found
    finally:
        wire.close()


@dataclass
class Output:
    """An output as the compositor tells it: its name (wl_output's own from its version 4, else "output N"), its place
    and size in the compositor's logical coordinates (xdg-output's where the compositor has it, else its place and
    its mode's pixels divided by its scale), its current mode's pixels, its integer scale and its transform; *proxy*,
    its wl_output on the connection that read it (a layer surface names its output by it)."""

    name: str
    x: int = 0
    y: int = 0
    width: int = 0
    height: int = 0
    pixels: tuple[int, int] = (0, 0)
    scale: int = 1
    transform: int = 0
    proxy: int = 0

    @property
    def box(self) -> tuple[int, int, int, int]:
        """(left, top, right, bottom) in the compositor's logical coordinates."""
        return self.x, self.y, self.x + self.width, self.y + self.height


def read_outputs(wire: Wire) -> list[Output]:
    """The compositor's outputs, as *wire* binds them now (each `Output.proxy` stays bound on it), in the order of
    their globals: wl_output's facts, and xdg-output's logical place and size where the compositor offers
    zxdg_output_manager_v1."""
    found: list[Output] = []
    by_proxy: dict[int, Output] = {}
    logical: dict[int, dict[str, tuple[int, int]]] = {}

    def output_event(proxy: int) -> Handler:
        def handle(opcode: int, args: Args) -> None:
            out = by_proxy[proxy]
            if opcode == 0:  # geometry(x, y, mm width, mm height, subpixel, make, model, transform)
                out.x, out.y = args.i32(), args.i32()
                args.i32(), args.i32(), args.i32()
                args.string(), args.string()
                out.transform = args.i32()
            elif opcode == 1:  # mode(flags, width, height, refresh)
                flags, width, height = args.u32(), args.i32(), args.i32()
                if flags & 1:  # (the current mode)
                    out.pixels = (width, height)
            elif opcode == 3:  # scale(factor)
                out.scale = max(1, args.i32())
            elif opcode == 4:  # name (version 4)
                out.name = args.string() or out.name
        return handle

    def xdg_event(proxy: int) -> Handler:
        def handle(opcode: int, args: Args) -> None:
            if opcode == 0:  # logical_position(x, y)
                logical[proxy]["at"] = (args.i32(), args.i32())
            elif opcode == 1:  # logical_size(width, height)
                logical[proxy]["size"] = (args.i32(), args.i32())
            elif opcode == 3 and by_proxy[proxy].name.startswith("output "):  # name (xdg-output 2)
                by_proxy[proxy].name = args.string() or by_proxy[proxy].name
        return handle

    for name, (interface, version) in sorted(wire.globals.items()):
        if interface == "wl_output":
            proxy = wire.new_id()
            out = Output(f"output {len(found) + 1}", proxy=proxy)
            by_proxy[proxy] = out
            found.append(out)
            wire.handlers[proxy] = output_event(proxy)
            wire.send(wire.registry, 0, u32(name) + wstring("wl_output") + u32(min(version, 4)) + u32(proxy))
    manager = wire.find("zxdg_output_manager_v1")
    if manager is not None:
        bound = wire.bind(manager[0], "zxdg_output_manager_v1", min(manager[1], 3))
        for out in found:
            xdg = wire.new_id()
            logical[out.proxy] = {}
            wire.handlers[xdg] = xdg_event(out.proxy)
            wire.send(bound, 1, u32(xdg) + u32(out.proxy))  # get_xdg_output(id, output)
    wire.roundtrip()
    for out in found:
        width, height = out.pixels
        if out.transform in QUARTER_TURNS:
            width, height = height, width
        out.width, out.height = width // out.scale, height // out.scale
        said = logical.get(out.proxy, {})
        if "at" in said:
            out.x, out.y = said["at"]
        if "size" in said:
            out.width, out.height = said["size"]
    return found


def outputs(path: str | None = None, timeout: float = 5.0) -> list[Output]:
    """The compositor's outputs (`read_outputs`) on a connection of their own, closed after it; WireError where none
    answers. Their `Output.proxy` is of no use after it."""
    wire = Wire(path, timeout)
    try:
        return read_outputs(wire)
    finally:
        wire.close()
