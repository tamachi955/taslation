"""The session bus's own client (`capture.wayland.dbus`) and the ScreenCast portal's share (`capture.wayland.portal`),
against a bus and a portal of the tests' own on a socket pair (`wayland_fakes.FakeBus`): no bus, no portal, no
dialog, nothing shared."""

from __future__ import annotations

import os
import socket
import stat
import struct
import sys

import pytest

from taslation.capture.wayland import dbus, portal
from wayland_fakes import HEIGHT, WIDTH, FakeBus

FD_PASSING = hasattr(socket, "AF_UNIX") and hasattr(socket.socket, "sendmsg") and sys.platform != "win32"


def test_only_the_buses_unix_sockets_are_reached():
    said = {"DBUS_SESSION_BUS_ADDRESS": "tcp:host=example.org,port=1;unix:path=/run/user/1000/bus;"
                                        "unix:abstract=/tmp/dbus-x%41,guid=1;unixexec:path=/bin/sh;autolaunch:"}
    assert dbus.addresses(said) == ["/run/user/1000/bus", b"\0/tmp/dbus-xA"]
    assert dbus.addresses({"XDG_RUNTIME_DIR": "/run/user/7"}) == ["/run/user/7/bus"]
    assert dbus.addresses({"DBUS_SESSION_BUS_ADDRESS": "tcp:host=localhost,port=4"}) == []
    assert dbus.addresses({}) == []


def test_values_in_the_wire_format_and_back():
    assert dbus.split_signature("a{sv}ua(ii)s") == ["a{sv}", "u", "a(ii)", "s"]
    with pytest.raises(ValueError):
        dbus.split_signature("a{sv")
    writer = dbus.Writer()
    writer.put("y", 7)
    writer.put("a{sv}", {"types": ("u", 2), "multiple": ("b", False)})
    writer.put("o", "/org/x")
    writer.put("(iid)", (-1, 2, 0.5))
    writer.put("ax", [1, 2])
    writer.put("as", [])
    reader = dbus.Reader(bytes(writer.data))
    assert reader.get("y") == 7
    assert reader.get("a{sv}") == {"types": ("u", 2), "multiple": ("b", False)}
    assert (reader.get("o"), reader.get("(iid)"), reader.get("ax"), reader.get("as")) == \
        ("/org/x", (-1, 2, 0.5), [1, 2], [])
    # (the array's length after its own alignment, not counting the padding to its first entry's 8 bytes)
    assert writer.data[:1] == b"\x07" and struct.unpack_from("<I", writer.data, 4)[0] == 44
    msg = dbus.Message(dbus.METHOD_CALL, 9, path="/org/freedesktop/DBus", interface="org.freedesktop.DBus",
                       member="AddMatch", destination="org.freedesktop.DBus", signature="s", body=("type='signal'",))
    raw = msg.encode()
    assert raw[:4] == b"l\x01\x00\x01"  # (little-endian, a method call, no flags, version 1)
    stream = dbus.Reader()
    stream.inbox += raw + raw[:20]
    stream.fds = [5, 6]
    got = list(stream.messages())
    assert len(got) == 1 and len(stream.inbox) == 20  # (the half message waits)
    one = got[0]
    assert (one.kind, one.serial, one.member, one.destination, one.signature, one.body) == \
        (dbus.METHOD_CALL, 9, "AddMatch", "org.freedesktop.DBus", "s", ("type='signal'",))
    assert one.fds == [] and stream.fds == [5, 6]  # (a message with no descriptor takes none)


@pytest.fixture
def bus():
    found = FakeBus()
    yield found
    found.close()


def test_the_bus_authenticates_says_hello_and_answers_calls(bus):
    connection = dbus.Bus(connect=bus.connect)
    assert connection.unique_name == ":1.7"
    assert bus.auth[0].startswith(b"AUTH EXTERNAL ") and bus.auth[-1] == b"BEGIN"
    assert connection.fd_passing == hasattr(socket, "SCM_RIGHTS")
    assert connection.get_property(portal.PORTAL, portal.PORTAL_PATH, portal.SCREENCAST, "version") == 5
    with pytest.raises(dbus.DBusError) as e:
        connection.get_property(portal.PORTAL, portal.PORTAL_PATH, portal.SCREENCAST, "NoSuch")
    assert e.value.name == "org.freedesktop.DBus.Error.InvalidArgs"
    bus.signal("/a/b", "org.example.I", "Said", "s", ("hello",))
    got = connection.wait_signal(lambda m: m.member == "Said", 2.0)
    assert got is not None and got.body == ("hello",) and got.path == "/a/b"
    assert connection.wait_signal(lambda m: m.member == "Said", 0.05) is None
    connection.close()


def _screencast(tmp_path, bus) -> portal.ScreenCast:
    return portal.ScreenCast(tmp_path, bus=lambda: dbus.Bus(connect=bus.connect))


def test_a_window_shared_with_the_cursor_hidden_and_kept_for_the_next_start(tmp_path, bus):
    if not FD_PASSING:
        pytest.skip("descriptors pass beside a message on a Unix socket alone")
    pipe_r, pipe_w = os.pipe()
    bus.remote_fd = pipe_r
    portal.save_token(tmp_path, "token-1")
    share = _screencast(tmp_path, bus)
    got = share.start()
    assert (got.node, got.size, got.restored) == (42, (WIDTH, HEIGHT), True) and got.fd >= 0
    os.write(pipe_w, b"x")
    assert os.read(got.fd, 1) == b"x"  # (the portal's descriptor itself)
    calls = {member: body for _i, member, body in bus.calls}
    options = calls["SelectSources"][1]
    # (stage 2: the window and the screen it is on asked in one dialog - the portal offers both, version 5 -; the
    # answer a window alone: stage 1's share, the screen asked for only by the person's act)
    assert options["types"] == ("u", portal.SOURCE_WINDOW | portal.SOURCE_MONITOR)
    assert options["multiple"] == ("b", True) and got.screen is None and got.screens
    assert options["cursor_mode"] == ("u", portal.CURSOR_HIDDEN)
    assert options["persist_mode"] == ("u", portal.PERSIST_KEPT) and options["restore_token"] == ("s", "token-1")
    assert calls["Start"][1] == ""  # (no parent window)
    assert portal.load_token(tmp_path) == "token-2"  # (replaced by the start's own)
    if os.name == "posix":
        assert stat.S_IMODE(os.stat(portal.token_path(tmp_path)).st_mode) == 0o600
    assert share.start() is got and not share.closed()  # (the share in use)
    # a pipeline after the first: a connection of its own (OpenPipeWireRemote asked again), the caller's to close
    again = share.remote()
    assert again >= 0 and again != got.fd
    os.write(pipe_w, b"y")
    assert os.read(again, 1) == b"y"
    os.close(again)
    assert [m for _i, m, _b in bus.calls].count("OpenPipeWireRemote") == 2
    bus.close_session()
    from wayland_fakes import wait

    assert wait(share.closed)  # (the person stopped it: the portal's Closed)
    with pytest.raises(portal.Refused) as e:
        share.remote()  # (no share: no connection)
    assert e.value.why == portal.NO_REMOTE
    share.close()
    os.close(pipe_w)


def test_what_ends_a_share_before_it_begins_drops_the_token(tmp_path, bus):
    portal.save_token(tmp_path, "token-1")
    bus.responses["Start"] = (portal.RESPONSE_CANCELLED, {})
    share = _screencast(tmp_path, bus)
    with pytest.raises(portal.Refused) as e:
        share.start()
    assert e.value.why == portal.DECLINED and portal.load_token(tmp_path) == ""
    assert ("org.freedesktop.portal.Session", "Close") in [(i, m) for i, m, _b in bus.calls]  # (its session closed)
    bus.responses["Start"] = (2, {})
    with pytest.raises(portal.Refused) as e:
        share.start()
    assert e.value.why == portal.FAILED


def test_no_window_source_and_no_answer(tmp_path, monkeypatch):
    without = FakeBus(source_types=portal.SOURCE_MONITOR)
    try:
        with pytest.raises(portal.Refused) as e:
            _screencast(tmp_path, without).start()
        assert e.value.why == portal.NO_WINDOW_SOURCE
        assert [m for _i, m, _b in without.calls if m == "CreateSession"] == []  # (nothing asked of the person)
    finally:
        without.close()
    silent = FakeBus()
    silent.answer = False  # (a dialog no one answers)
    monkeypatch.setattr(portal, "CALL_S", 0.3)
    try:
        asked = []

        def stop() -> bool:
            asked.append(True)
            return len(asked) > 2

        with pytest.raises(portal.Refused) as e:
            _screencast(tmp_path, silent).start(stop=stop)
        assert e.value.why == portal.DECLINED
        assert ("org.freedesktop.portal.Request", "Close") in [(i, m) for i, m, _b in silent.calls]
    finally:
        silent.close()

    def no_bus() -> dbus.Bus:
        raise dbus.DBusError("no session bus")

    with pytest.raises(portal.Refused) as e:
        portal.ScreenCast(tmp_path, bus=no_bus).start()
    assert e.value.why == portal.NO_PORTAL


def test_the_restore_token_is_kept_for_the_user_alone_and_can_be_forgotten(tmp_path):
    assert portal.load_token(tmp_path) == "" and portal.forget_token(tmp_path)
    assert portal.save_token(tmp_path, "abc-123_X.y") and portal.load_token(tmp_path) == "abc-123_X.y"
    assert [p.name for p in tmp_path.iterdir()] == [portal.TOKEN_FILE]  # (no part file left)
    portal.token_path(tmp_path).write_text("not a token; rm -rf\n", "ascii")
    assert portal.load_token(tmp_path) == ""  # (a file of another's making is not given to the portal)
    assert portal.save_token(tmp_path, "") and not portal.token_path(tmp_path).exists()
    assert portal.save_token(tmp_path, "t") and portal.forget_token(tmp_path) and portal.load_token(tmp_path) == ""
    assert portal.load_token(None) == "" and not portal.save_token(None, "t") and portal.forget_token(None)
