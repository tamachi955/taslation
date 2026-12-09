"""Whether the system is set light or dark, off Windows - for the dialogs' colours set to follow the system
(`ui.theme.system_dark`, `Settings.theme` "system"; Windows' own app mode is read there, from its registry). Only read:
nothing is set, nothing is shown, and the window never waits for an answer but once, briefly, at its start.

* macOS: the appearance of System Settings (Light, Dark, or Auto as it is now), the global preference
  ``AppleInterfaceStyle`` read through CoreFoundation in this process (`osys.macos.interface_dark`) - always there to
  be read on a Mac.
* Linux and the BSDs: what the desktop tells programs, in this order (`linux_reading`):

  1. the freedesktop.org settings portal's ``org.freedesktop.appearance`` ``color-scheme`` (1 prefer dark, 2 prefer
     light, 0 no preference), which GNOME (42 and later), KDE Plasma (5.24 and later) and the other desktops with an
     xdg-desktop-portal give from their own setting - asked over the session's D-Bus with ``jeepney``, the D-Bus of
     Python that the Secret Service's package brings on Linux already (`osys.keystore`: no other package, no program
     started), one question of at most ASK_TIMEOUT_S, ``ReadOne`` and, for a portal before its version 2, ``Read``;
  2. where the portal is not there or has no preference: the hints a desktop without one leaves - the ``GTK_THEME``
     variable ("Adwaita:dark"), GTK's own settings files (``gtk-application-prefer-dark-theme``, a theme whose name
     says dark: ``$XDG_CONFIG_HOME/gtk-4.0`` and ``gtk-3.0/settings.ini``) and KDE's ``kdeglobals`` (a colour scheme
     whose name says dark, else the windows' ground darker than middle grey);
  3. nothing of them: the system's light or dark cannot be read here, and the dialogs offer Light and Dark alone
     (`readable`; `ui.dialogs.settings.theme_choices`), saying so in the row's tip.

  The answer is kept (`dark`): asked again in the background - a thread of its own, one question at a time - once it
  is FRESH_S old, so that the window's looks (as it starts, when the setting is saved, every `ui.theme.SYSTEM_LOOK_MS`)
  get the last answer at once, and a change made in the desktop's settings shows within seconds. Only the very first
  question is waited for, FIRST_WAIT_S at the most, as the window starts and before it shows anything.
* Any other system: not read (`dark` None)."""

from __future__ import annotations

import configparser
import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping

from . import LINUX, MACOS

PORTAL_BUS = "org.freedesktop.portal.Desktop"
PORTAL_PATH = "/org/freedesktop/portal/desktop"
PORTAL_SETTINGS = "org.freedesktop.portal.Settings"
APPEARANCE, COLOR_SCHEME = "org.freedesktop.appearance", "color-scheme"
PREFER_DARK, PREFER_LIGHT = 1, 2  # the portal's color-scheme (0: no preference)
ASK_TIMEOUT_S = 0.5  # one question to the portal waits so long at the most (its connection's set-up as long again)
FIRST_WAIT_S = 0.25  # the window's first look waits so long at the most for the first answer
FRESH_S = 2.0  # an answer is asked again (in the background) once it is so old

PORTAL, HINT, NONE = "portal", "hint", ""  # what an answer came from (`Reading.source`)


@dataclass(frozen=True)
class Reading:
    """One answer of the system's: *dark* (None: not told), what it came from (*source*: `PORTAL`, `HINT`, `NONE` for
    nothing that could be read) and when (*at*: monotonic seconds)."""

    dark: bool | None
    source: str
    at: float


# ------------------------------------------------------------------ the hints (files and the environment: read here)
def _dark_name(name: str) -> bool:
    """Whether a theme's or a colour scheme's *name* says dark ("Adwaita-dark", "Adwaita:dark", "BreezeDark")."""
    return "dark" in name.lower()


def _config_home(env: Mapping[str, str]) -> Path:
    home = env.get("XDG_CONFIG_HOME", "").strip()
    return Path(home) if home else Path(env.get("HOME", str(Path.home()))) / ".config"


def _ini(path: Path) -> configparser.ConfigParser | None:
    """The ini file at *path* read loosely (no interpolation, keys as they are); None where it is not there or not
    one."""
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str  # type: ignore[assignment,method-assign]
    try:
        if not parser.read(path, encoding="utf-8"):
            return None
    except (configparser.Error, OSError, UnicodeDecodeError):
        return None
    return parser


def _true(value: str) -> bool:
    return value.strip().lower() in ("1", "true", "yes", "on")


def _kde_ground_dark(value: str) -> bool | None:
    """Whether KDE's colour "r,g,b" is darker than middle grey (its relative luminance below 0.5); None for none."""
    try:
        red, green, blue = (int(part) / 255.0 for part in value.split(",")[:3])
    except ValueError:
        return None
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue < 0.5


def hint_dark(env: Mapping[str, str] | None = None) -> bool | None:
    """What the hints of a desktop without the portal's answer say (see the module, 2): True dark, False light, None
    none there. ``GTK_THEME`` first (a program started under it is drawn so), then GTK 4's and GTK 3's settings, then
    KDE's ``kdeglobals``."""
    env = os.environ if env is None else env
    theme = env.get("GTK_THEME", "").strip()
    if theme:
        return _dark_name(theme)
    config = _config_home(env)
    for folder in ("gtk-4.0", "gtk-3.0"):
        parser = _ini(config / folder / "settings.ini")
        if parser is None or not parser.has_section("Settings"):
            continue
        section = parser["Settings"]
        prefer = section.get("gtk-application-prefer-dark-theme")
        name = section.get("gtk-theme-name", "")
        if prefer is not None and _true(prefer):
            return True
        if name.strip():
            return _dark_name(name)
        if prefer is not None:
            return False
    parser = _ini(config / "kdeglobals")
    if parser is not None:
        scheme = parser.get("General", "ColorScheme", fallback="").strip()
        if scheme:
            return _dark_name(scheme)
        ground = parser.get("Colors:Window", "BackgroundNormal", fallback="").strip()
        if ground:
            return _kde_ground_dark(ground)
    return None


# ------------------------------------------------------------------ the portal (the session's D-Bus, through jeepney)
def _plain(value: Any) -> Any:
    """A D-Bus variant as jeepney gives it - (signature, value), a variant within a variant for the portal's ``Read``
    - down to its value."""
    while isinstance(value, tuple) and len(value) == 2 and isinstance(value[0], str):
        value = value[1]
    return value


def portal_scheme(timeout: float = ASK_TIMEOUT_S) -> int | None:
    """The settings portal's ``color-scheme`` (`PREFER_DARK`, `PREFER_LIGHT`, 0), asked over the session's D-Bus
    (``ReadOne``, else ``Read``); None where jeepney is not installed, there is no session bus, no portal answers within
    *timeout*, or it has no such setting. Never raises."""
    try:
        from jeepney import DBusAddress, new_method_call
        from jeepney.io.blocking import open_dbus_connection
        from jeepney.wrappers import unwrap_msg
    except ImportError:
        return None
    portal = DBusAddress(PORTAL_PATH, bus_name=PORTAL_BUS, interface=PORTAL_SETTINGS)
    try:
        try:  # (the bus's own handshake bounded too, where this jeepney takes a bound: 0.7 and later)
            connection = open_dbus_connection(bus="SESSION", auth_timeout=timeout)
        except TypeError:
            connection = open_dbus_connection(bus="SESSION")
    except Exception:  # noqa: BLE001 - no session bus here (a console, a runner without one)
        return None
    try:
        for method in ("ReadOne", "Read"):
            try:
                reply = connection.send_and_get_reply(new_method_call(portal, method, "ss", (APPEARANCE, COLOR_SCHEME)),
                                                      timeout=timeout)
                # (a reply as it came, an error reply raising here - or, from a jeepney that unwraps, its body)
                body = unwrap_msg(reply) if hasattr(reply, "header") else reply
            except Exception:  # noqa: BLE001 - this method unknown (a portal before version 2), no portal, too slow
                continue
            value = _plain(body[0]) if body else None
            if isinstance(value, int) and not isinstance(value, bool):
                return value
        return None
    finally:
        try:
            connection.close()
        except Exception:  # noqa: BLE001
            pass


def linux_reading(ask: Callable[[], int | None] = portal_scheme,
                  hints: Callable[[], bool | None] = hint_dark) -> tuple[bool | None, str]:
    """(dark, source) on Linux and the BSDs, the portal first, then the hints (see the module): the portal's preference
    where it has one; its "no preference" light unless a hint says dark; with no portal, what the hints say; (None,
    `NONE`) where neither tells anything."""
    scheme = ask()
    if scheme in (PREFER_DARK, PREFER_LIGHT):
        return scheme == PREFER_DARK, PORTAL
    if scheme is not None:
        return bool(hints()), PORTAL
    hinted = hints()
    return (hinted, HINT) if hinted is not None else (None, NONE)


# ------------------------------------------------------------------ the answer kept, asked again in the background
class Watch:
    """The last answer of *read* (a `Reading`'s dark and source: `linux_reading`), asked again in the background - one
    thread at a time - once it is *fresh_s* old; the first one waited for *first_wait_s* at the most. *clock*: the
    tests'."""

    def __init__(self, read: Callable[[], tuple[bool | None, str]], fresh_s: float = FRESH_S,
                 first_wait_s: float = FIRST_WAIT_S, clock: Callable[[], float] = time.monotonic) -> None:
        self.read, self.fresh_s, self.first_wait_s, self.clock = read, fresh_s, first_wait_s, clock
        self._lock = threading.Lock()
        self._done = threading.Event()  # (the first answer came)
        self._waited = False  # (the first look waited: no later one waits, whatever the first question does)
        self._reading: Reading | None = None
        self._asking: threading.Thread | None = None

    def _ask(self) -> None:
        try:
            dark, source = self.read()
        except Exception:  # noqa: BLE001 - a reading that failed tells nothing
            dark, source = None, NONE
        with self._lock:
            self._reading = Reading(dark, source, self.clock())
            self._asking = None
        self._done.set()

    def _ask_again(self) -> None:
        """A question started in the background, unless one is under way (under the lock)."""
        if self._asking is None:
            self._asking = threading.Thread(target=self._ask, name="taslation-appearance", daemon=True)
            self._asking.start()

    def reading(self) -> Reading | None:
        """The last answer (None before the first came), a new question asked in the background once it is *fresh_s*
        old. Only the very first look waits for an answer, *first_wait_s* at the most; every later one takes what
        there is at once, even while that first question is still under way."""
        with self._lock:
            if self._reading is None or self.clock() - self._reading.at >= self.fresh_s:
                self._ask_again()
            wait, self._waited = not self._waited, True
        if wait:
            self._done.wait(self.first_wait_s)
        with self._lock:
            return self._reading


_watch: Watch | None = None
_watch_lock = threading.Lock()


def _linux_watch() -> Watch:
    global _watch
    with _watch_lock:
        if _watch is None:
            _watch = Watch(linux_reading)
        return _watch


def _family() -> str:
    """`osys.family`, looked up at each call (a test stands in for another system by patching it)."""
    from . import family

    return family()


def _x11_system() -> bool:
    import sys

    return _family() == LINUX or "bsd" in sys.platform


def dark() -> bool | None:
    """Whether the system is set dark (True), light (False), or None where it cannot be read here (see the module)."""
    if _family() == MACOS:
        from . import macos

        return macos.interface_dark()
    if _x11_system():
        reading = _linux_watch().reading()
        return None if reading is None else reading.dark
    return None


def readable() -> bool:
    """Whether the system's light or dark can be read here (`dark` tells one or the other): the dialogs offer to
    follow the system only then."""
    return dark() is not None


__all__ = ["Reading", "Watch", "dark", "hint_dark", "linux_reading", "portal_scheme", "readable"]
