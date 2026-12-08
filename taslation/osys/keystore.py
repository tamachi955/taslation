"""The key that seals the saved files with text of a book on the systems other than Windows (`taslation.protect`'s
second format: Windows has DPAPI and never asks here), kept by the system's secret store for this user.

The key: 32 random bytes (AES-256-GCM's), made once, at the first save of a user that has none, and stored in the
secret store as an item of TASlation's (`ATTRIBUTES`, the label `LABEL`), with its id (`key_id`: 8 bytes of SHA-256
over the key, in hex) as an attribute of the item. A sealed file names the id of the key that sealed it, and is opened
with the item of that id alone (`key_for`). Nothing is ever replaced or deleted here: when two TASlation processes make
a key at the same moment (two items), both stay, each file opens with its own, and new files are sealed with the
first by id (`sealing_key`) - so that no file is ever left without its key by a race. The key never touches the disk
through TASlation: it goes to the store and comes from it over the store's own channel, and is kept in this process's
memory once read (as Windows keeps the DPAPI master key in memory), checked again in the store at most every
`VERIFY_S` before a file is sealed with it.

Which store (`backend`):

* Linux (and another POSIX system that runs one): the Secret Service of freedesktop.org (GNOME Keyring, KDE's
  KWallet since Frameworks 5.97, KeePassXC), over D-Bus, through the ``secretstorage`` package (with ``jeepney``, its
  pure-Python D-Bus: both small and well known, the Linux back end of the ``keyring`` package; installed on Linux
  only, pyproject.toml). Why a package and not the ``secret-tool`` or ``gdbus`` programs: ``gdbus call`` makes one
  call per connection, and the Secret Service closes a session when its connection goes, so a secret can never be read
  through it; ``secret-tool`` is not installed by default on Debian or Ubuntu (``libsecret-tools``, a system package
  needing root), and answers "nothing found" and "the store failed" alike, with exit code 1 - and taking a failure
  for "no key yet" would make a second key and leave every file sealed with the first one unopenable. Through the
  package, every failure is an exception of its own (`StoreUnavailable` here), never "none". A locked collection is
  unlocked as the store asks (its own prompt, GNOME's or KDE's: the person types the login password there, never
  here); a prompt dismissed is `StoreUnavailable`, and nothing is saved.
* macOS: the Keychain (`KEYCHAIN`), through Security's SecItem functions by ctypes (`osys.macos`: no package): each
  key a generic-password item of the service `KEYCHAIN_SERVICE`, its account the key's id, its label `LABEL`, in the
  default keychain - the login keychain, which the person's login unlocks -, found in the keychains macOS searches.
  The ids are listed by the items' attributes alone, and a key read by its id; an item already there under an id is
  the same key (the id is the key's own), so adding it again leaves it. macOS gives the program that made an item its
  secret without asking; another program (another Python after an update) is let read it once the person allows it in
  macOS's own dialog. A locked keychain is unlocked in macOS's dialog; a dialog dismissed, or a process that cannot show
  one (a login over ssh), is `StoreUnavailable`, and nothing is saved.
* Windows: none (DPAPI, `taslation.protect`).
* ``TASLATION_KEYSTORE=memory`` (`STORE_ENV`; for developers and the test suite, never a default): a stand-in that
  keeps the keys in this process's memory alone - what is saved opens in the same process and in no other, never
  later. It never writes anything in plain text either. tests/conftest.py sets it off Windows, where GitHub's runners
  have no secret store. ``secret-service`` and ``keychain`` name the system's store itself.

Where no store answers (a server without a desktop session, a runner), `StoreUnavailable` (an OSError): the caller
(`taslation.protect`) refuses to save, rather than save without protection."""

from __future__ import annotations

import hashlib
import os
import secrets
import threading
import time
from typing import Any

from . import LINUX, MACOS, OTHER, WINDOWS, family

STORE_ENV = "TASLATION_KEYSTORE"  # "memory": the developers' and the tests' stand-in; "" or unset: the system's store
MEMORY = "memory"
SECRET_SERVICE = "secret-service"
KEYCHAIN = "keychain"
KEYCHAIN_SERVICE = "TASlation saved-files key"  # the Keychain items' service (what Keychain Access shows as Where)
KEY_BYTES = 32  # AES-256
ID_BYTES = 8  # the key's id, as a file names it
# the item's attributes in the secret store (they are not secret: the store keeps them searchable, in the clear)
ATTRIBUTES = {"application": "taslation", "purpose": "saved-files-key"}
ID_ATTRIBUTE = "key-id"
LABEL = "TASlation: the key of its saved translations (without it they cannot be opened)"
CONTENT_TYPE = "application/octet-stream"
VERIFY_S = 60.0  # the sealing key is looked for in the store again after so long, before a file is sealed with it
_ID_SALT = b"TASlation saved-files key id\0"


class StoreUnavailable(OSError):
    """The secret store could not be asked now, or keeps nothing for TASlation on this system: none runs, it was not
    unlocked, it failed (a few words why, never a secret), or this system has none TASlation uses yet. Nothing may be
    saved then, and a sealed file cannot be opened now (it may open later)."""

    def __init__(self, text: str) -> None:
        super().__init__(0, text)

    def __str__(self) -> str:
        return str(self.strerror)


def key_id(key: bytes) -> str:
    """The id of *key* (`ID_BYTES` of SHA-256 over it, salted, in hex): what a sealed file names, and the attribute
    its item is found by. It tells nothing of the key."""
    return hashlib.sha256(_ID_SALT + bytes(key)).digest()[:ID_BYTES].hex()


# ------------------------------------------------------------------ the stores
class _Store:
    """A secret store: `find` gives the keys of TASlation's it keeps ((id, key) pairs: those of the id *wanted*, or
    all), `add` keeps one more. Both raise StoreUnavailable when the store cannot be asked."""

    name = ""

    def find(self, wanted: str | None) -> list[tuple[str, bytes]]:
        raise NotImplementedError

    def add(self, kid: str, key: bytes) -> None:
        raise NotImplementedError


class _None(_Store):
    """No store on this system (yet): every question is StoreUnavailable, with *why*."""

    def __init__(self, why: str):
        self.why = why

    def find(self, wanted: str | None) -> list[tuple[str, bytes]]:
        raise StoreUnavailable(self.why)

    def add(self, kid: str, key: bytes) -> None:
        raise StoreUnavailable(self.why)


class _Memory(_Store):
    """`MEMORY`: the keys in this process's memory alone (the module's docstring)."""

    name = "memory (a developer's and the tests' stand-in: what is saved opens in this process alone)"

    def __init__(self) -> None:
        self.items: list[tuple[str, bytes]] = []

    def find(self, wanted: str | None) -> list[tuple[str, bytes]]:
        return [(kid, key) for kid, key in self.items if wanted is None or kid == wanted]

    def add(self, kid: str, key: bytes) -> None:
        self.items.append((kid, bytes(key)))


class _SecretService(_Store):
    """The Secret Service over D-Bus (the module's docstring), one connection per question, closed after it."""

    name = "the Secret Service (the desktop's keyring)"

    @staticmethod
    def _connect() -> tuple[Any, Any]:
        try:
            import secretstorage
        except ImportError:
            raise StoreUnavailable("the secretstorage package is not installed (pip install secretstorage)") from None
        try:
            return secretstorage, secretstorage.dbus_init()
        except Exception as e:  # noqa: BLE001 - no session bus, no service: said by kind, never by content
            raise StoreUnavailable(f"no Secret Service answered on the session's D-Bus ({type(e).__name__})") from None

    def find(self, wanted: str | None) -> list[tuple[str, bytes]]:
        ss, connection = self._connect()
        attributes = dict(ATTRIBUTES)
        if wanted is not None:
            attributes[ID_ATTRIBUTE] = wanted
        try:
            found = []
            for item in ss.search_items(connection, attributes):
                if item.is_locked() and item.unlock():  # (True: the prompt to unlock was dismissed)
                    raise StoreUnavailable("the keyring was not unlocked")
                kid = str(item.get_attributes().get(ID_ATTRIBUTE, ""))
                found.append((kid, bytes(item.get_secret())))
            return found
        except StoreUnavailable:
            raise
        except Exception as e:  # noqa: BLE001
            raise StoreUnavailable(f"the Secret Service did not answer ({type(e).__name__})") from None
        finally:
            _close(connection)

    def add(self, kid: str, key: bytes) -> None:
        ss, connection = self._connect()
        try:
            collection = ss.get_default_collection(connection)
            if collection.is_locked() and collection.unlock():
                raise StoreUnavailable("the keyring was not unlocked")
            collection.create_item(LABEL, {**ATTRIBUTES, ID_ATTRIBUTE: kid}, bytes(key), replace=False,
                                   content_type=CONTENT_TYPE)
        except StoreUnavailable:
            raise
        except Exception as e:  # noqa: BLE001
            raise StoreUnavailable(f"the Secret Service did not keep the key ({type(e).__name__})") from None
        finally:
            _close(connection)


def _close(connection: Any) -> None:
    try:
        connection.close()
    except Exception:  # noqa: BLE001 - nothing more to do with it
        pass


class _Keychain(_Store):
    """macOS's Keychain (the module's docstring), one question to Security at a time."""

    name = "the Keychain (this user's login keychain)"

    def find(self, wanted: str | None) -> list[tuple[str, bytes]]:
        from . import macos

        try:
            ids = [wanted] if wanted is not None else macos.keychain_accounts(KEYCHAIN_SERVICE)
            found = []
            for kid in ids:
                secret = macos.keychain_secret(KEYCHAIN_SERVICE, kid)
                if secret is not None:
                    found.append((kid, secret))
            return found
        except macos.KeychainError as e:
            raise StoreUnavailable(f"the Keychain did not answer: {e}") from None

    def add(self, kid: str, key: bytes) -> None:
        from . import macos

        try:
            macos.keychain_add(KEYCHAIN_SERVICE, kid, LABEL, bytes(key))
        except macos.KeychainError as e:
            raise StoreUnavailable(f"the Keychain did not keep the key: {e}") from None


_memory = _Memory()
_secret_service = _SecretService()
_keychain = _Keychain()
_KNOWN = (MEMORY, SECRET_SERVICE, KEYCHAIN)


def backend() -> _Store:
    """The store of this system and this process's environment (the module's docstring): `STORE_ENV`'s stand-in when
    it says `MEMORY` (or the store it names), else the Secret Service on Linux (and another POSIX system), the
    Keychain on macOS, else one that says why there is none."""
    chosen = os.environ.get(STORE_ENV, "").strip().lower()
    if chosen == MEMORY:
        return _memory
    if chosen and chosen not in _KNOWN:
        return _None(f"{STORE_ENV}={chosen!r} names no store TASlation knows "
                     f"({', '.join(repr(name) for name in _KNOWN)})")
    system = family()
    if chosen == KEYCHAIN or (not chosen and system == MACOS):
        return _keychain
    if chosen == SECRET_SERVICE or system in (LINUX, OTHER):
        return _secret_service
    if system == WINDOWS:
        return _None("Windows protects TASlation's saved files with DPAPI, not with a stored key")
    return _None("this system has no secret store TASlation uses")


def store_name() -> str:
    """The name of the store the keys are kept in here, for doctor and the audit ("" where there is none)."""
    return backend().name


# ------------------------------------------------------------------ the keys
_lock = threading.Lock()
_known: dict[tuple[int, str], bytes] = {}  # (the store, a key's id) -> the key, as read in this process
_sealing: dict[int, tuple[str, bytes, float]] = {}  # the store -> the key new files are sealed with, when checked


def _valid(found: list[tuple[str, bytes]]) -> list[tuple[str, bytes]]:
    """The pairs of *found* that are keys of TASlation's (`KEY_BYTES` long, their id their own), by id."""
    return sorted({(kid, key) for kid, key in found if len(key) == KEY_BYTES and key_id(key) == kid})


def sealing_key() -> tuple[str, bytes]:
    """(id, key): the key new files are sealed with - the first by id of those the store keeps, made and stored when
    it keeps none (the module's docstring). Looked for in the store again after `VERIFY_S`. StoreUnavailable when the
    store cannot be asked, or did not keep a key made now."""
    store = backend()
    with _lock:
        held = _sealing.get(id(store))
        if held is not None and time.monotonic() - held[2] < VERIFY_S:
            return held[0], held[1]
        keys = _valid(store.find(None))
        if held is not None and (held[0], held[1]) in keys:
            keys = [(held[0], held[1])]  # (the one in use, still kept: no switch while the process runs)
        if not keys:
            key = secrets.token_bytes(KEY_BYTES)
            store.add(key_id(key), key)
            keys = _valid(store.find(None))
            if not keys:
                raise StoreUnavailable("the secret store did not keep the key")
        kid, key = keys[0]
        _sealing[id(store)] = (kid, key, time.monotonic())
        _known[(id(store), kid)] = key
        return kid, key


def key_for(kid: str) -> bytes | None:
    """The key with the id *kid* this user's store keeps; None when it keeps none such (a file sealed by another user,
    on another computer, or with a key taken out of the store). StoreUnavailable when the store cannot be asked."""
    store = backend()
    with _lock:
        known = _known.get((id(store), kid))
        if known is not None:
            return known
        for found_id, key in _valid(store.find(kid)):
            if found_id == kid:
                _known[(id(store), kid)] = key
                return key
        return None


def available() -> tuple[bool, str]:
    """Whether the store answers here (one question to it, no key made; none when it gave the sealing key less than
    `VERIFY_S` ago): (True, "") or (False, why)."""
    store = backend()
    with _lock:
        held = _sealing.get(id(store))
        if held is not None and time.monotonic() - held[2] < VERIFY_S:
            return True, ""
    try:
        store.find(None)
    except StoreUnavailable as e:
        return False, str(e)
    return True, ""


def forget() -> None:
    """(the tests) The keys read in this process forgotten, and the stand-in's store emptied."""
    with _lock:
        _known.clear()
        _sealing.clear()
        _memory.items.clear()


__all__ = ["ATTRIBUTES", "ID_ATTRIBUTE", "KEYCHAIN", "KEYCHAIN_SERVICE", "KEY_BYTES", "LABEL", "MEMORY",
           "SECRET_SERVICE", "STORE_ENV",
           "StoreUnavailable", "available", "backend", "forget", "key_for", "key_id", "sealing_key", "store_name"]
