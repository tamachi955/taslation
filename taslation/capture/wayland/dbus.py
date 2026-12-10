"""A D-Bus client of TASlation's own on the session bus, in pure Python (the standard library alone), for the ScreenCast
portal (`portal`): the bus's socket reached, the process authenticated as its own user, method calls and their
answers, the signals asked for, and descriptors passed beside the messages - the portal's OpenPipeWireRemote answers
with one.

Why not a package: GLib's binding (PyGObject) is a system package a virtual environment does not see, and building it
with pip needs a compiler and GLib's headers; ``jeepney``, which the Secret Service's package brings, has no blocking
connection that takes a descriptor from a message on every version the project allows. The protocol's part used here
is small and fixed (the D-Bus specification: the wire format, little-endian, and the EXTERNAL authentication).

* The bus's address is $DBUS_SESSION_BUS_ADDRESS, else the user's bus in $XDG_RUNTIME_DIR (``bus``); of its
  transports only Unix sockets are taken (``unix:path=``, ``unix:abstract=``): no TCP, nothing of the network, no
  program started to find a bus (`addresses`).
* The process says who it is by its user id (EXTERNAL: the bus checks it against the socket's peer credentials),
  asks that descriptors may pass (NEGOTIATE_UNIX_FD), then says Hello and has its unique name.
* Values are Python's own: integers, bool, float, str (also an object path and a signature), list (an array), dict
  (an array of dict entries), tuple (a struct), and (signature, value) for a variant; a descriptor is an index into
  the message's `Message.fds`, which the receiver takes and closes.
* A connection is used by one thread at a time; signals that come while it waits for an answer are kept for
  `Bus.wait_signal`."""

from __future__ import annotations

import os
import select
import socket
import struct
import time
from collections import deque
from typing import Any, Callable, Iterator, Mapping
from urllib.parse import unquote

METHOD_CALL, METHOD_RETURN, ERROR, SIGNAL = 1, 2, 3, 4
NO_REPLY_EXPECTED = 0x1
BUS_NAME, BUS_PATH = "org.freedesktop.DBus", "/org/freedesktop/DBus"
# the header's fields (the D-Bus specification): their codes and signatures
FIELDS = {"path": (1, "o"), "interface": (2, "s"), "member": (3, "s"), "error_name": (4, "s"),
          "reply_serial": (5, "u"), "destination": (6, "s"), "sender": (7, "s"), "signature": (8, "g"),
          "unix_fds": (9, "u")}
FIELD_NAMES = {code: name for name, (code, _sig) in FIELDS.items()}
ALIGN = {"y": 1, "b": 4, "n": 2, "q": 2, "i": 4, "u": 4, "x": 8, "t": 8, "d": 8, "s": 4, "o": 4, "g": 1, "a": 4,
         "(": 8, "{": 8, "v": 1, "h": 4}
FIXED = {"y": "B", "n": "h", "q": "H", "i": "i", "u": "I", "x": "q", "t": "Q", "d": "d", "h": "I"}
MAX_MESSAGE = 1 << 27  # the specification's bound on a message's length
READ_FDS = 16  # descriptors one read takes beside its bytes


class DBusError(OSError):
    """No bus to reach, a connection it closed or refused, an answer that did not come in time, or an error the called
    service answered with (`name`: its D-Bus error name, "" for the others)."""

    def __init__(self, text: str, name: str = "") -> None:
        super().__init__(text)
        self.name = name


# ------------------------------------------------------------------ the bus's address
def addresses(environ: Mapping[str, str] | None = None) -> list[str | bytes]:
    """The session bus's Unix sockets to try, in order: each ``unix:path=`` (a path) and ``unix:abstract=`` (Linux's
    abstract name, a leading NUL) of $DBUS_SESSION_BUS_ADDRESS, else the user's bus, $XDG_RUNTIME_DIR/bus; every
    other transport is left out (see the module)."""
    environ = os.environ if environ is None else environ
    said = environ.get("DBUS_SESSION_BUS_ADDRESS", "")
    if not said:
        runtime = environ.get("XDG_RUNTIME_DIR", "")
        said = f"unix:path={runtime}/bus" if runtime else ""
    found: list[str | bytes] = []
    for one in said.split(";"):
        transport, _, rest = one.partition(":")
        if transport != "unix":
            continue
        keys = dict(part.partition("=")[::2] for part in rest.split(",") if "=" in part)
        if keys.get("path"):
            found.append(unquote(keys["path"]))
        elif keys.get("abstract"):
            found.append(b"\0" + unquote(keys["abstract"]).encode())
    return found


# ------------------------------------------------------------------ the wire format
def split_signature(signature: str) -> list[str]:
    """The complete types of *signature*, in order ("a{sv}u" -> ["a{sv}", "u"])."""
    out, at = [], 0
    while at < len(signature):
        end = _type_end(signature, at)
        out.append(signature[at:end])
        at = end
    return out


def _type_end(signature: str, at: int) -> int:
    code = signature[at]
    if code == "a":
        return _type_end(signature, at + 1)
    if code in "({":
        close, depth, i = ")" if code == "(" else "}", 0, at
        while i < len(signature):
            if signature[i] in "({":
                depth += 1
            elif signature[i] in ")}":
                depth -= 1
                if depth == 0:
                    if signature[i] != close:
                        raise ValueError(f"a signature's brackets do not match: {signature!r}")
                    return i + 1
            i += 1
        raise ValueError(f"a signature's bracket is not closed: {signature!r}")
    if code not in ALIGN:
        raise ValueError(f"no type {code!r} in {signature!r}")
    return at + 1


class Writer:
    """Values put in the wire format into `data`, each aligned from the start of the message's body or header."""

    def __init__(self) -> None:
        self.data = bytearray()

    def align(self, n: int) -> None:
        self.data += b"\0" * (-len(self.data) % n)

    def put(self, signature: str, value: Any) -> None:
        code = signature[0]
        self.align(ALIGN[code])
        if code in FIXED:
            self.data += struct.pack("<" + FIXED[code], value)
        elif code == "b":
            self.data += struct.pack("<I", 1 if value else 0)
        elif code in "so":
            raw = str(value).encode("utf-8")
            self.data += struct.pack("<I", len(raw)) + raw + b"\0"
        elif code == "g":
            raw = str(value).encode("ascii")
            self.data += struct.pack("<B", len(raw)) + raw + b"\0"
        elif code == "v":
            inner, held = value
            self.put("g", inner)
            self.put(inner, held)
        elif code == "(":
            for part, item in zip(split_signature(signature[1:-1]), value, strict=True):
                self.put(part, item)
        elif code == "{":
            key, item = split_signature(signature[1:-1])
            self.put(key, value[0])
            self.put(item, value[1])
        elif code == "a":
            element = signature[1:]
            self.data += b"\0\0\0\0"
            at = len(self.data)
            self.align(ALIGN[element[0]])
            start = len(self.data)
            items = value.items() if element[0] == "{" else value
            for item in items:
                self.put(element, item)
            struct.pack_into("<I", self.data, at - 4, len(self.data) - start)
        else:
            raise ValueError(f"no type {code!r}")


class Reader:
    """Values read in the wire format from *data* from *at*; with no data, a stream's reader: bytes and descriptors
    added (`inbox`, `fds`) and whole messages taken (`messages`)."""

    def __init__(self, data: bytes = b"", at: int = 0) -> None:
        self.data, self.at = data, at
        self.inbox = bytearray()
        self.fds: list[int] = []

    def align(self, n: int) -> None:
        self.at += -self.at % n

    def get(self, signature: str) -> Any:
        code = signature[0]
        self.align(ALIGN[code])
        if code in FIXED:
            fmt = "<" + FIXED[code]
            value = struct.unpack_from(fmt, self.data, self.at)[0]
            self.at += struct.calcsize(fmt)
            return value
        if code == "b":
            value = struct.unpack_from("<I", self.data, self.at)[0]
            self.at += 4
            return bool(value)
        if code in "so":
            size = struct.unpack_from("<I", self.data, self.at)[0]
            raw = self.data[self.at + 4: self.at + 4 + size]
            self.at += 4 + size + 1
            return bytes(raw).decode("utf-8", "replace")
        if code == "g":
            size = self.data[self.at]
            raw = self.data[self.at + 1: self.at + 1 + size]
            self.at += 1 + size + 1
            return bytes(raw).decode("ascii", "replace")
        if code == "v":
            inner = self.get("g")
            return inner, self.get(inner)
        if code == "(":
            return tuple(self.get(part) for part in split_signature(signature[1:-1]))
        if code == "{":
            key, item = split_signature(signature[1:-1])
            return self.get(key), self.get(item)
        if code == "a":
            element = signature[1:]
            size = struct.unpack_from("<I", self.data, self.at)[0]
            self.at += 4
            self.align(ALIGN[element[0]])
            end = self.at + size
            items = []
            while self.at < end:
                items.append(self.get(element))
            return dict(items) if element[0] == "{" else items
        raise ValueError(f"no type {code!r}")

    def messages(self) -> Iterator["Message"]:
        """The whole messages in `inbox`, taken out of it, each with the descriptors it carries taken from `fds` in
        order."""
        while len(self.inbox) >= 16:
            if self.inbox[0:1] != b"l":
                raise DBusError("a message not in little-endian order (the bus sends a client's own order)")
            body_size, _serial, fields_size = struct.unpack_from("<III", self.inbox, 4)
            header_end = 16 + fields_size + (-(16 + fields_size) % 8)
            total = header_end + body_size
            if total > MAX_MESSAGE:
                raise DBusError(f"a message of {total} bytes")
            if len(self.inbox) < total:
                return
            raw = bytes(self.inbox[:total])
            del self.inbox[:total]
            msg = Message.decode(raw)
            msg.fds, self.fds = self.fds[: msg.unix_fds], self.fds[msg.unix_fds:]
            yield msg


class Message:
    """One D-Bus message: its kind (METHOD_CALL, METHOD_RETURN, ERROR, SIGNAL), serial and flags, the header's fields
    by name (`FIELDS`), its body as a tuple of values (`signature`'s types), and the descriptors it carried
    (`fds`: the receiver's to take and close)."""

    def __init__(self, kind: int, serial: int, flags: int = 0, body: tuple = (), **fields: Any) -> None:
        self.kind, self.serial, self.flags, self.body = kind, serial, flags, tuple(body)
        self.path = self.interface = self.member = self.error_name = None
        self.destination = self.sender = None
        self.reply_serial: int | None = None
        self.signature = ""
        self.unix_fds = 0
        self.fds: list[int] = []
        for name, value in fields.items():
            if name not in FIELDS:
                raise TypeError(f"no header field {name!r}")
            setattr(self, name, value)

    def encode(self) -> bytes:
        body = Writer()
        for part, value in zip(split_signature(self.signature), self.body, strict=True):
            body.put(part, value)
        fields = [(code, (sig, getattr(self, name))) for name, (code, sig) in FIELDS.items()
                  if getattr(self, name) not in (None, "", 0) or (name == "reply_serial" and self.reply_serial)]
        header = Writer()
        header.data += struct.pack("<cBBBII", b"l", self.kind, self.flags, 1, len(body.data), self.serial)
        header.put("a(yv)", fields)
        header.align(8)
        return bytes(header.data + body.data)

    @classmethod
    def decode(cls, raw: bytes) -> "Message":
        _endian, kind, flags, _version, _body_size, serial = struct.unpack_from("<cBBBII", raw)
        reader = Reader(raw, 12)
        fields = {FIELD_NAMES[code]: value for code, (_sig, value) in reader.get("a(yv)") if code in FIELD_NAMES}
        reader.align(8)
        msg = cls(kind, serial, flags, **fields)
        if msg.signature:
            msg.body = tuple(reader.get(part) for part in split_signature(msg.signature))
        return msg

    def close_fds(self) -> None:
        for fd in self.fds:
            try:
                os.close(fd)
            except OSError:
                pass
        self.fds = []


# ------------------------------------------------------------------ a connection
class Bus:
    """A connection to the session bus (see the module); *connect*, a stand-in for the socket's making (a test's).
    DBusError where no bus answers or it refuses this process."""

    def __init__(self, environ: Mapping[str, str] | None = None, timeout: float = 5.0,
                 connect: Callable[[], socket.socket] | None = None) -> None:
        self.serial = 0
        self.signals: deque[Message] = deque(maxlen=256)
        self.reader = Reader()
        self.fd_passing = False
        self.sock = connect() if connect is not None else self._connect(environ, timeout)
        try:
            self.sock.settimeout(timeout)
            self._authenticate()
            self.sock.settimeout(None)
            self.sock.setblocking(False)
            self.unique_name = str(self.call(BUS_NAME, BUS_PATH, BUS_NAME, "Hello", timeout=timeout)[0])
        except BaseException:
            self.close()
            raise

    @staticmethod
    def _connect(environ: Mapping[str, str] | None, timeout: float) -> socket.socket:
        found = addresses(environ)
        if not found or not hasattr(socket, "AF_UNIX"):
            raise DBusError("no session bus: DBUS_SESSION_BUS_ADDRESS names no Unix socket")
        last = ""
        for address in found:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            try:
                sock.connect(address)
                return sock
            except OSError as e:
                last = type(e).__name__
                sock.close()
        raise DBusError(f"no session bus answers ({last})")

    def _line(self) -> bytes:
        while b"\r\n" not in self.reader.inbox:
            data = self.sock.recv(4096)
            if not data:
                raise DBusError("the session bus closed the connection while authenticating")
            self.reader.inbox += data
            if len(self.reader.inbox) > 16384:
                raise DBusError("the session bus's answer to the authentication is too long")
        line, _, rest = bytes(self.reader.inbox).partition(b"\r\n")
        self.reader.inbox = bytearray(rest)
        return line

    def _authenticate(self) -> None:
        uid = str(getattr(os, "getuid", lambda: 0)()).encode().hex()
        try:
            self.sock.sendall(b"\0AUTH EXTERNAL " + uid.encode() + b"\r\n")
            said = self._line()
            if not said.startswith(b"OK "):
                raise DBusError("the session bus refused this process's authentication")
            if hasattr(socket, "SCM_RIGHTS"):
                self.sock.sendall(b"NEGOTIATE_UNIX_FD\r\n")
                self.fd_passing = self._line() == b"AGREE_UNIX_FD"
            self.sock.sendall(b"BEGIN\r\n")
        except OSError as e:
            if isinstance(e, DBusError):
                raise
            raise DBusError(f"the session bus did not answer the authentication ({type(e).__name__})") from None

    # (the socket)
    def _send(self, msg: Message) -> None:
        data = msg.encode()
        try:
            view = memoryview(data)
            while view:
                select.select([], [self.sock], [], 5.0)
                sent = self.sock.send(view)
                view = view[sent:]
        except OSError as e:
            raise DBusError(f"the session bus's connection failed ({type(e).__name__})") from None

    def _read(self, timeout: float) -> list[Message]:
        """The messages that came within *timeout* seconds (none waited for beyond the first read)."""
        try:
            if not select.select([self.sock], [], [], max(0.0, timeout))[0]:
                return []
            if hasattr(self.sock, "recvmsg") and hasattr(socket, "SCM_RIGHTS"):
                data, ancillary, _flags, _address = self.sock.recvmsg(1 << 16, socket.CMSG_SPACE(READ_FDS * 4))
                for level, kind, payload in ancillary:
                    if level == socket.SOL_SOCKET and kind == socket.SCM_RIGHTS:
                        count = len(payload) // 4
                        self.reader.fds.extend(struct.unpack(f"{count}i", payload[: count * 4]))
            else:
                data = self.sock.recv(1 << 16)
        except BlockingIOError:
            return []
        except OSError as e:
            raise DBusError(f"the session bus's connection failed ({type(e).__name__})") from None
        if not data:
            raise DBusError("the session bus closed the connection")
        self.reader.inbox += data
        return list(self.reader.messages())

    def fileno(self) -> int:
        try:
            return self.sock.fileno()
        except OSError:
            return -1

    # (calls and signals)
    def call(self, destination: str, path: str, interface: str, member: str, signature: str = "", body: tuple = (),
             timeout: float = 25.0, fds: tuple[int, ...] = ()) -> tuple:
        """The method's answer, its body (descriptors in it: indexes into `last_fds`, the caller's to close); DBusError
        for an error it answered with, or none within *timeout* seconds. *fds* are sent beside the call."""
        self.serial += 1
        serial = self.serial
        msg = Message(METHOD_CALL, serial, path=path, interface=interface, member=member, destination=destination,
                      signature=signature, body=body, unix_fds=len(fds))
        if fds:
            data = msg.encode()
            try:
                self.sock.sendmsg([data], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, struct.pack(f"{len(fds)}i", *fds))])
            except OSError as e:
                raise DBusError(f"the session bus's connection failed ({type(e).__name__})") from None
        else:
            self._send(msg)
        end = time.monotonic() + timeout
        answer: Message | None = None
        while answer is None:
            left = end - time.monotonic()
            if left <= 0:
                raise DBusError(f"no answer to {interface}.{member} within {timeout:g} s")
            for got in self._read(left):  # (every message of the read taken: a signal after the answer is kept too)
                if answer is None and got.kind in (METHOD_RETURN, ERROR) and got.reply_serial == serial:
                    answer = got
                elif got.kind == SIGNAL:
                    self.signals.append(got)
                else:
                    got.close_fds()
        self.last_fds = answer.fds
        if answer.kind == ERROR:
            answer.close_fds()
            self.last_fds = []
            text = str(answer.body[0]) if answer.body and isinstance(answer.body[0], str) else ""
            raise DBusError(f"{answer.error_name}: {text}".rstrip(": "), str(answer.error_name or ""))
        return answer.body

    last_fds: list[int] = []

    def get_property(self, destination: str, path: str, interface: str, name: str, timeout: float = 10.0) -> Any:
        """A property's value (the variant's value)."""
        _sig, value = self.call(destination, path, "org.freedesktop.DBus.Properties", "Get", "ss", (interface, name),
                                timeout)[0]
        return value

    def add_match(self, rule: str) -> None:
        """Signals of *rule* (a match rule: type='signal',interface=...,member=...,path=...) sent to this
        connection."""
        self.call(BUS_NAME, BUS_PATH, BUS_NAME, "AddMatch", "s", (rule,), timeout=10.0)

    def remove_match(self, rule: str) -> None:
        try:
            self.call(BUS_NAME, BUS_PATH, BUS_NAME, "RemoveMatch", "s", (rule,), timeout=5.0)
        except DBusError:
            pass

    def wait_signal(self, wanted: Callable[[Message], bool], timeout: float,
                    stop: Callable[[], bool] | None = None) -> Message | None:
        """The first signal kept or coming that *wanted* takes (taken out of those kept), waited for up to *timeout*
        seconds - or until *stop* says so, asked every 0.1 s -; None where none came."""
        end = time.monotonic() + timeout
        while True:
            for msg in list(self.signals):
                if wanted(msg):
                    self.signals.remove(msg)
                    return msg
            left = end - time.monotonic()
            if left <= 0 or (stop is not None and stop()):
                return None
            for got in self._read(min(left, 0.1)):
                if got.kind == SIGNAL:
                    self.signals.append(got)
                else:
                    got.close_fds()

    def poll(self) -> None:
        """What the bus has sent so far read, without waiting: its signals kept for `wait_signal`."""
        for got in self._read(0):
            if got.kind == SIGNAL:
                self.signals.append(got)
            else:
                got.close_fds()

    def close(self) -> None:
        for msg in self.signals:
            msg.close_fds()
        self.signals.clear()
        for fd in self.reader.fds:
            try:
                os.close(fd)
            except OSError:
                pass
        self.reader.fds = []
        try:
            self.sock.close()
        except (OSError, AttributeError):
            pass
