"""Whether the system is set light or dark, off Windows (`taslation.osys.appearance`): macOS's appearance through
CoreFoundation's preferences (stood in), the freedesktop.org settings portal over the session's D-Bus (jeepney stood
in), the hints of a Linux desktop without it (files written here, the environment given), the answer kept and asked
again in the background - never waited for but the first time, briefly. Runs on every system; nothing of this
computer's desktop is read (the environment and the files are the test's own)."""

from __future__ import annotations

import sys
import threading
import time
import types

import pytest

from taslation import osys
from taslation.osys import appearance, macos
from taslation.osys.appearance import HINT, NONE, PORTAL, Watch, hint_dark, linux_reading, portal_scheme


# ------------------------------------------------------------------ the hints
def _write(path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_the_hints_of_a_desktop_without_the_portal(tmp_path):
    env = {"HOME": str(tmp_path / "home")}
    assert hint_dark(env) is None  # (nothing there: nothing told)
    assert hint_dark({**env, "GTK_THEME": "Adwaita:dark"}) is True
    assert hint_dark({**env, "GTK_THEME": "Adwaita"}) is False
    gtk3 = tmp_path / "home" / ".config" / "gtk-3.0" / "settings.ini"
    _write(gtk3, "[Settings]\ngtk-theme-name=Arc-Dark\ngtk-font-name=Cantarell 11\n")
    assert hint_dark(env) is True
    _write(gtk3, "[Settings]\ngtk-theme-name=Arc\n")
    assert hint_dark(env) is False
    _write(gtk3, "[Settings]\ngtk-theme-name=Arc\ngtk-application-prefer-dark-theme=1\n")
    assert hint_dark(env) is True
    _write(gtk3, "[Settings]\ngtk-application-prefer-dark-theme=false\n")
    assert hint_dark(env) is False
    gtk4 = tmp_path / "home" / ".config" / "gtk-4.0" / "settings.ini"
    _write(gtk4, "[Settings]\ngtk-application-prefer-dark-theme=true\n")
    assert hint_dark(env) is True  # (GTK 4's first)
    gtk3.unlink()
    gtk4.unlink()
    kde = tmp_path / "home" / ".config" / "kdeglobals"
    _write(kde, "[General]\nColorScheme=BreezeDark\nName[de]=Breeze Dunkel\n\n"
                "[Colors:Window]\nBackgroundNormal=32,35,38\n")
    assert hint_dark(env) is True
    _write(kde, "[Colors:Window]\nBackgroundNormal=239,240,241\n")
    assert hint_dark(env) is False  # (no scheme named: the windows' ground, lighter than middle grey)
    _write(kde, "[Colors:Window]\nBackgroundNormal=49,54,59\n")
    assert hint_dark(env) is True
    _write(kde, "not an ini file at all %(x)s\n")
    assert hint_dark(env) is None
    other = tmp_path / "elsewhere"
    _write(other / "gtk-3.0" / "settings.ini", "[Settings]\ngtk-theme-name=Yaru-dark\n")
    assert hint_dark({**env, "XDG_CONFIG_HOME": str(other)}) is True  # (the configuration's home as the desktop says)


# ------------------------------------------------------------------ the portal and the order of the readings
def test_the_portal_first_then_the_hints():
    def ask(value):
        return lambda: value

    def hints(value):
        return lambda: value

    assert linux_reading(ask(1), hints(False)) == (True, PORTAL)
    assert linux_reading(ask(2), hints(True)) == (False, PORTAL)  # (the portal's preference before any hint)
    assert linux_reading(ask(0), hints(None)) == (False, PORTAL)  # (no preference: light, read all the same)
    assert linux_reading(ask(0), hints(True)) == (True, PORTAL)  # (... unless a hint says dark)
    assert linux_reading(ask(None), hints(True)) == (True, HINT)
    assert linux_reading(ask(None), hints(False)) == (False, HINT)
    assert linux_reading(ask(None), hints(None)) == (None, NONE)  # (nothing told: Light and Dark alone)


class FakeBus:
    """jeepney as `portal_scheme` asks it, stood in: the session's bus, the portal's answers by method (a value, or an
    exception the reply's unwrapping raises), the messages sent and the connection closed."""

    def __init__(self, answers: dict, opens: bool = True, unwrapped: bool = False, bounded: bool = True) -> None:
        self.answers, self.opens, self.unwrapped, self.bounded = answers, opens, unwrapped, bounded
        self.sent: list[tuple] = []
        self.opened: list[dict] = []
        self.closed = 0

    def modules(self) -> dict[str, types.ModuleType]:
        bus = self
        jeepney = types.ModuleType("jeepney")
        jeepney.DBusAddress = lambda path, bus_name, interface: ("address", path, bus_name, interface)
        jeepney.new_method_call = lambda address, method, signature, body: (address, method, signature, body)
        wrappers = types.ModuleType("jeepney.wrappers")

        def unwrap_msg(reply):
            if isinstance(reply.body, Exception):
                raise reply.body
            return reply.body

        wrappers.unwrap_msg = unwrap_msg
        io = types.ModuleType("jeepney.io")
        blocking = types.ModuleType("jeepney.io.blocking")

        class Connection:
            def send_and_get_reply(self, message, timeout=None):
                bus.sent.append((message[1], message[2], message[3], timeout))
                answer = bus.answers.get(message[1], RuntimeError("org.freedesktop.DBus.Error.UnknownMethod"))
                if bus.unwrapped:
                    if isinstance(answer, Exception):
                        raise answer
                    return answer
                return types.SimpleNamespace(header="header", body=answer)

            def close(self):
                bus.closed += 1

        def open_dbus_connection(bus="SESSION", **kw):
            if kw and not self.bounded:  # (a jeepney before 0.7: no bound of the handshake)
                raise TypeError("open_dbus_connection() got an unexpected keyword argument 'auth_timeout'")
            self.opened.append(kw)
            if not self.opens:
                raise KeyError("DBUS_SESSION_BUS_ADDRESS")
            assert bus == "SESSION"
            return Connection()

        blocking.open_dbus_connection = open_dbus_connection
        return {"jeepney": jeepney, "jeepney.wrappers": wrappers, "jeepney.io": io, "jeepney.io.blocking": blocking}


def _with(monkeypatch, bus: FakeBus) -> None:
    for name, module in bus.modules().items():
        monkeypatch.setitem(sys.modules, name, module)


def test_the_portal_is_asked_readone_then_read(monkeypatch):
    """``ReadOne`` (the portal's version 2) gives the value in one variant; an older portal knows only ``Read``,
    which gives it in a variant within a variant; one question each, with its timeout, the connection closed after."""
    bus = FakeBus({"ReadOne": (("u", 1),)})
    _with(monkeypatch, bus)
    assert portal_scheme(0.3) == 1 and bus.closed == 1 and bus.opened == [{"auth_timeout": 0.3}]
    assert bus.sent == [("ReadOne", "ss", ("org.freedesktop.appearance", "color-scheme"), 0.3)]
    bus = FakeBus({"Read": (("v", ("u", 2)),)}, bounded=False)
    _with(monkeypatch, bus)
    assert portal_scheme() == 2 and [s[0] for s in bus.sent] == ["ReadOne", "Read"] and bus.closed == 1
    assert bus.opened == [{}]  # (an older jeepney: opened without the bound)
    bus = FakeBus({"ReadOne": (("u", 0),)}, unwrapped=True)  # (a jeepney that unwraps the reply itself)
    _with(monkeypatch, bus)
    assert portal_scheme() == 0
    bus = FakeBus({"ReadOne": RuntimeError("org.freedesktop.portal.Error.NotFound")})  # (no such setting)
    _with(monkeypatch, bus)
    assert portal_scheme() is None and bus.closed == 1
    bus = FakeBus({"ReadOne": (("s", "dark"),)})  # (not a number: nothing told)
    _with(monkeypatch, bus)
    assert portal_scheme() is None
    _with(monkeypatch, FakeBus({}, opens=False))  # (no session bus)
    assert portal_scheme() is None
    monkeypatch.setitem(sys.modules, "jeepney", None)  # (jeepney not installed: an ImportError)
    assert portal_scheme() is None


# ------------------------------------------------------------------ the answer kept
def test_the_answer_is_kept_and_asked_again_in_the_background(monkeypatch):
    """The first look waits for the first answer (FIRST_WAIT_S at the most); later looks take the last one at once,
    a new question started in the background - one at a time - once it is FRESH_S old; a reading that fails tells
    nothing."""
    clock = [100.0]
    answers = [(True, PORTAL)]
    asked = threading.Event()
    held = threading.Event()
    held.set()
    count = [0]

    def read():
        count[0] += 1
        asked.set()
        held.wait(5.0)
        answer = answers[0]
        if isinstance(answer, Exception):
            raise answer
        return answer

    watch = Watch(read, fresh_s=2.0, first_wait_s=2.0, clock=lambda: clock[0])
    first = watch.reading()
    assert first.dark is True and first.source == PORTAL and first.at == 100.0 and count == [1]
    clock[0] = 101.0
    assert watch.reading() is first and count == [1]  # (fresh: no question)
    clock[0] = 102.5
    held.clear()  # (the next question hangs until let go)
    answers[0] = (False, PORTAL)
    asked.clear()
    assert watch.reading() is first  # (the last answer at once, the question in the background)
    assert asked.wait(10.0) and count == [2]
    assert watch.reading() is first and count == [2]  # (one question at a time)
    held.set()
    end = time.monotonic() + 10.0
    while watch.reading().dark is not False and time.monotonic() < end:
        time.sleep(0.01)
    assert watch.reading().dark is False and watch.reading().at == 102.5
    clock[0] = 110.0
    answers[0] = OSError("the bus went")
    watch.reading()
    end = time.monotonic() + 10.0
    while watch.reading().source != NONE and time.monotonic() < end:
        time.sleep(0.01)
    assert watch.reading().dark is None and watch.reading().source == NONE


def test_only_the_first_look_waits_and_a_late_first_answer_is_taken_when_it_comes():
    let_go = threading.Event()
    waits: list[float | None] = []

    class Done(threading.Event):
        def wait(self, timeout=None):
            waits.append(timeout)
            return super().wait(timeout)

    watch = Watch(lambda: (let_go.wait(10.0), (True, PORTAL))[1], first_wait_s=0.05)
    watch._done = Done()
    assert watch.reading() is None and waits == [0.05]
    assert watch.reading() is None and waits == [0.05]  # (no second wait while the first question is under way)
    let_go.set()
    end = time.monotonic() + 10.0
    while watch.reading() is None and time.monotonic() < end:
        time.sleep(0.01)
    assert watch.reading().dark is True and waits == [0.05]


# ------------------------------------------------------------------ by system
def test_each_system_reads_its_own(monkeypatch):
    monkeypatch.setattr(macos, "interface_dark", lambda: True)
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.MACOS)
    assert appearance.dark() is True and appearance.readable()
    monkeypatch.setattr(macos, "interface_dark", lambda: None)  # (CoreFoundation not there)
    assert appearance.dark() is None and not appearance.readable()
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.LINUX)
    monkeypatch.setattr(appearance, "_watch", Watch(lambda: (False, HINT)))
    assert appearance.dark() is False and appearance.readable()
    monkeypatch.setattr(appearance, "_watch", Watch(lambda: (None, NONE)))
    assert appearance.dark() is None and not appearance.readable()
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.WINDOWS)  # (Windows: read in `ui.theme`)
    assert appearance.dark() is None
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.OTHER)
    monkeypatch.setattr(sys, "platform", "sunos5")
    assert appearance.dark() is None
    monkeypatch.setattr(sys, "platform", "freebsd14")  # (a BSD: an X11 desktop's, as on Linux)
    assert appearance.dark() is None and appearance._x11_system()


@pytest.mark.parametrize("style, dark", [("Dark", True), ("dark", True), (None, False), ("Light", False)])
def test_the_macs_appearance_is_its_global_preference(monkeypatch, style, dark):
    """``AppleInterfaceStyle`` in the preferences of any application, read again from the system first: "Dark" while
    the Mac is dark, none while it is light; every value copied let go of."""
    done: list = []
    released: list = []

    class Preferences:
        def CFPreferencesAppSynchronize(self, app):
            done.append(("sync", app))
            return 1

        def CFPreferencesCopyAppValue(self, key, app):
            done.append(("copy", key, app))
            return ("string", style) if style is not None else None

    monkeypatch.setattr(macos, "_cf", lambda: object())
    monkeypatch.setattr(macos, "_declare", lambda group, path, declare: Preferences() if group == "preferences"
                        else None)
    monkeypatch.setattr(macos, "constant", lambda lib, name: {"kCFPreferencesAnyApplication": "any"}[name])
    monkeypatch.setattr(macos, "cf_string", lambda text: ("key", text))
    monkeypatch.setattr(macos, "release", lambda ref: released.append(ref) if ref else None)
    monkeypatch.setattr(macos, "_is", lambda ref, kind: kind == "String" and ref[0] == "string")
    monkeypatch.setattr(macos, "text_of", lambda ref: ref[1])
    assert macos.interface_dark() is dark
    assert done == [("sync", "any"), ("copy", ("key", "AppleInterfaceStyle"), "any")]
    assert ("key", "AppleInterfaceStyle") in released and (style is None or ("string", style) in released)
    monkeypatch.setattr(macos, "_cf", lambda: None)  # (no CoreFoundation: not read)
    assert macos.interface_dark() is None
