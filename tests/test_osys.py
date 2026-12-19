"""The seam of the systems (`taslation.osys`, the port's first stage: docs/DEVELOPMENT.md): the system's family; the
saved files' second format, sealed under a key the secret store keeps (`protect`'s key format, `osys.keystore`: the
round trip, a changed byte, another key, a newer version, a file of another system, nothing saved without a store or
the cipher); the processes of the POSIX systems (`osys.procs`: who a process is, the signals that stop it, priorities
lowered only where they can be raised again, the record's lock) and the one interface the translation program's
processes are asked through on each system (`procs.native`: `osys.winprocs` on Windows); the Trash of the Linux
desktops (`osys.trash`, `recycle`); ICU's library found by name (`osys.icu`); the translation program's names per
system (`llama_server`), a pin file with builds for other systems and their archives' one folder left out
(`setup_models`); the window's part refused in one line off Windows (`cli`).

Each part runs where it can: on Windows with the system stood in (the family, the memory stand-in of the secret
store), on Linux for real (the tests marked so). No process is started but this test's own short Python children,
nothing is downloaded, no secret store of a person's is asked (the real Secret Service only on a runner that asks for
it: ``TASLATION_TEST_SECRET_SERVICE=1``)."""

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import unquote

import pytest
from conftest import POSIX_BASH

from taslation import cli, llama_server, osys, protect, recycle
from taslation.cache import BookCache, CachedBubble, CachedPage, CacheStore
from taslation.osys import icu, keystore, procs, trash

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("setup_models_osys", ROOT / "setup_models.py")
setup_models = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(setup_models)

linux_only = pytest.mark.skipif(sys.platform != "linux", reason="Linux only: /proc, flock, signals and the Trash")
BOOK = "秘密の港 Pebble Harbor 1"
LINES = ("Mister Quillpond, the tide is coming in!", "Run to the lighthouse")
MODEL = "fixture-model:1b"


def _secrets_absent(data: bytes, *secrets: str) -> None:
    for secret in secrets:
        for form in (secret.encode("utf-8"), secret.encode("utf-16-le"), json.dumps(secret).encode("ascii"),
                     json.dumps(secret)[1:-1].encode("utf-16-le")):
            assert form not in data, secret


def _page(fp: str, *texts: str, seq: int = 0) -> CachedPage:
    return CachedPage(fingerprint=fp, aspect=0.71, seq=seq,
                      bubbles=[CachedBubble(box=(0.1 * (i + 1), 0.1, 0.1 * (i + 1) + 0.05, 0.2), text=t)
                               for i, t in enumerate(texts)])


# ------------------------------------------------------------------ the family
def test_the_family_of_each_system():
    assert [osys.family(p) for p in ("win32", "linux", "linux2", "darwin", "freebsd14", "cygwin")] == [
        osys.WINDOWS, osys.LINUX, osys.LINUX, osys.MACOS, osys.OTHER, osys.OTHER]
    assert osys.is_windows() == (sys.platform == "win32") and osys.is_posix() == (os.name == "posix")
    assert set(osys.FAMILIES) == {osys.WINDOWS, osys.LINUX, osys.MACOS, osys.OTHER}


# ------------------------------------------------------------------ the key format
def test_the_key_format_round_trip(keyed):
    payload = json.dumps({"book": BOOK, "pages": [{"text": LINES[0]}]}, ensure_ascii=False).encode("utf-8")
    sealed = protect.seal(payload)
    assert sealed.startswith(protect.KEY_HEADER + protect.KEY_NOTE) and protect.is_protected(sealed)
    assert sealed.split(b"\n", 1)[0] == b"TASLATION-PROTECTED-KEY-1"
    assert all(32 <= c < 127 for c in protect.KEY_NOTE.rstrip(b"\n"))  # (what an editor shows: plain ASCII words)
    kid, _key = keystore.sealing_key()
    body = sealed[len(protect.KEY_HEADER + protect.KEY_NOTE):]
    assert body[:keystore.ID_BYTES].hex() == kid  # (the key's id, then the nonce, the ciphertext and its tag)
    assert len(body) > keystore.ID_BYTES + protect.NONCE_BYTES + protect.TAG_BYTES
    assert protect.open_(sealed) == payload == protect.readable(sealed)
    assert protect.protected(sealed) == sealed and protect.seal(payload) != sealed  # (a new nonce each time)
    _secrets_absent(sealed, BOOK, "秘密の港", "Pebble Harbor", LINES[0], "Quillpond")
    assert protect.available() and protect.missing() == ""


# the key format's second line up to TASlation 2.7.0 (2.7.1 names the window's export in its place)
KEY_NOTE_UP_TO_2_7_0 = (b"Protected by TASlation with a key this user's secret store keeps: only this user can open it, on "
                        b"the computer it was saved on. Not JSON; TASlation reads it. To move it to another computer, use "
                        b"TASlation's encrypted export.\n")


def test_a_key_format_file_with_the_old_note_and_one_with_the_new_note_both_open(keyed, tmp_path):
    """The note line is read to its end and is not the cipher's associated data (the first line and the key's id
    are: `protect._open_keyed`): a file saved by 2.7.0 or earlier, with the note that pointed to the encrypted
    export, opens as one saved now; the note written now names the window's export, plain ASCII, one line."""
    assert b"encrypted export" not in protect.KEY_NOTE and b"Export translations..." in protect.KEY_NOTE
    assert protect.KEY_NOTE.count(b"\n") == 1 and all(32 <= c < 127 for c in protect.KEY_NOTE[:-1])
    assert len(protect.KEY_NOTE) < protect.MAX_LINE and len(KEY_NOTE_UP_TO_2_7_0) < protect.MAX_LINE
    payload = json.dumps({"schema": 1, "book": BOOK, "pages": []}, ensure_ascii=False).encode("utf-8")
    new = protect.seal(payload)
    assert new.startswith(protect.KEY_HEADER + protect.KEY_NOTE)
    old = protect.KEY_HEADER + KEY_NOTE_UP_TO_2_7_0 + new[len(protect.KEY_HEADER + protect.KEY_NOTE):]
    for name, sealed in (("old.json", old), ("new.json", new)):
        assert protect.open_(sealed) == payload == protect.readable(sealed)
        (tmp_path / name).write_bytes(sealed)
        assert protect.read(tmp_path / name) == payload


def test_a_changed_byte_a_cut_another_key_or_a_newer_version_cannot_be_opened(keyed):
    sealed = protect.seal(b'{"schema": 1}')
    start = len(protect.KEY_HEADER + protect.KEY_NOTE)
    tail = len(sealed) - 5
    with pytest.raises(protect.CannotOpen) as raised:  # a byte of the ciphertext
        protect.open_(sealed[:tail] + bytes([sealed[tail] ^ 1]) + sealed[tail + 1:])
    assert raised.value.reason == protect.NOT_HERE and not raised.value.elsewhere
    with pytest.raises(protect.CannotOpen) as raised:  # the key's id: a key this store does not keep
        protect.open_(sealed[:start] + bytes([sealed[start] ^ 1]) + sealed[start + 1:])
    assert raised.value.reason == protect.NOT_HERE and raised.value.elsewhere
    with pytest.raises(protect.CannotOpen, match="damaged"):
        protect.open_(sealed[:start + 10])
    with pytest.raises(protect.CannotOpen, match="damaged"):
        protect.open_(protect.KEY_HEADER + b"no end to the note line" * 300)
    with pytest.raises(protect.Newer):
        protect.open_(b"TASLATION-PROTECTED-KEY-2\n" + sealed.split(b"\n", 1)[1])
    changed_note = protect.KEY_HEADER + b"another note\n" + sealed[start:]
    assert protect.open_(changed_note) == b'{"schema": 1}'  # (the note line alone is not sealed: words for a person)
    keystore.forget()  # the key gone from the store (another user, another computer)
    with pytest.raises(protect.CannotOpen) as raised:
        protect.open_(sealed)
    assert raised.value.elsewhere


def test_new_files_are_sealed_with_the_first_key_by_id_and_each_file_opens_with_its_own(keyed):
    first = protect.seal(b"one")
    kid, key = keystore.sealing_key()
    other = bytes(range(32))  # (a second key, as two processes making one at the same moment would leave)
    keystore._memory.add(keystore.key_id(other), other)
    keystore._sealing[id(keystore._memory)] = (kid, key, time.monotonic() - keystore.VERIFY_S - 1)  # (due a look)
    assert keystore.sealing_key()[0] == kid  # (the one in use stays while the process runs ...)
    keystore._known.clear()
    keystore._sealing.clear()
    assert keystore.sealing_key()[0] == min(kid, keystore.key_id(other))  # (... a new process takes the first by id)
    assert protect.open_(first) == b"one" and protect.open_(protect.seal(b"two")) == b"two"
    keystore._memory.add("0" * 16, b"short")  # (not a key of TASlation's: never used)
    assert all(k != "0" * 16 for k, _ in keystore._valid(keystore._memory.find(None)))


def test_a_file_of_the_key_format_never_opens_on_windows_and_asks_no_store(keyed, monkeypatch):
    sealed = protect.seal(b'{"schema": 1}')
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.WINDOWS)
    monkeypatch.setattr(keystore, "backend", lambda: pytest.fail("a store was asked on Windows"))
    with pytest.raises(protect.CannotOpen) as raised:
        protect.open_(sealed)
    assert raised.value.reason == protect.NOT_HERE and raised.value.elsewhere


def test_a_file_of_windows_dpapi_never_opens_on_another_system(keyed, monkeypatch):
    monkeypatch.setattr(protect, "_crypt", lambda: None)
    with pytest.raises(protect.CannotOpen) as raised:
        protect.open_(protect.HEADER + protect.NOTE + b"\x01\x00\x00\x00 a DPAPI blob")
    assert raised.value.reason == protect.NOT_HERE and raised.value.elsewhere


def test_without_a_secret_store_nothing_is_saved_plain_or_otherwise(keyed, monkeypatch, tmp_path):
    monkeypatch.setattr(keystore, "backend", lambda: keystore._None("no Secret Service answered (test)"))
    assert not protect.available() and "no secret store answered" in protect.missing()
    with pytest.raises(protect.Unavailable, match="cannot protect saved files"):
        protect.seal(b"{}")
    state = tmp_path / "state"
    cache = CacheStore(state / "cache").open(BOOK, MODEL)
    cache.add(_page("a" * 80, *LINES))
    with pytest.raises(OSError, match="cannot protect saved files"):
        cache.save()
    assert not (state / "cache").exists() or not list((state / "cache").iterdir())  # no file, no temporary one
    with pytest.raises(SystemExit, match="no secret store answered"):
        cli._protect_files(SimpleNamespace(state_dir=state))


def test_without_the_cipher_nothing_is_saved(keyed, monkeypatch):
    sealed = protect.seal(b"{}")  # (sealed while the package is there)
    monkeypatch.setattr(protect, "_cipher", lambda: None)
    # what lacks, with how to install it, in one line (as the earlier export's import says it: backup.INSTALL_HINT)
    assert protect.missing() == protect.NO_CIPHER and not protect.available()
    assert protect.NO_CIPHER == "the cryptography package is missing: pip install cryptography"
    with pytest.raises(protect.Unavailable, match="cryptography package is missing: pip install cryptography"):
        protect.seal(b"{}")
    with pytest.raises(protect.Unavailable, match="cryptography package is missing: pip install cryptography"):
        protect.open_(sealed)


def test_the_stores_save_and_read_in_the_key_format_and_a_plain_file_is_converted(keyed, tmp_path):
    state = tmp_path / "state"
    store = CacheStore(state / "cache")
    cache = store.open(BOOK, MODEL, "English")
    cache.add(_page("a" * 80, *LINES, seq=0))
    cache.save()
    raw = store.path_for(BOOK).read_bytes()
    assert raw.startswith(protect.KEY_HEADER)
    _secrets_absent(raw, BOOK, LINES[0], LINES[1])
    again = CacheStore(state / "cache").open(BOOK, MODEL, "English")
    assert [b.text for p in again.pages for b in p.bubbles] == list(LINES)
    plain = BookCache(state / "cache" / "Older.json", "Older book", MODEL, "English")
    plain.add(_page("b" * 80, "An earlier version's line"))
    (state / "cache" / "Older.json").write_bytes(json.dumps(plain.to_json(), ensure_ascii=False).encode("utf-8"))
    assert protect.migrate(state).protected == 1
    assert (state / "cache" / "Older.json").read_bytes().startswith(protect.KEY_HEADER)


def test_the_store_is_chosen_by_the_system_and_the_variable(monkeypatch):
    monkeypatch.delenv(keystore.STORE_ENV, raising=False)
    for system, expected in ((osys.LINUX, keystore._SecretService), (osys.OTHER, keystore._SecretService),
                             (osys.MACOS, keystore._Keychain), (osys.WINDOWS, keystore._None)):
        monkeypatch.setattr(keystore, "family", lambda platform=None, s=system: s)
        assert isinstance(keystore.backend(), expected), system
    monkeypatch.setenv(keystore.STORE_ENV, "memory")
    assert keystore.backend() is keystore._memory and "stand-in" in keystore.store_name()
    monkeypatch.setenv(keystore.STORE_ENV, "keychain")  # (each system's store named: on any system)
    assert isinstance(keystore.backend(), keystore._Keychain) and "Keychain" in keystore.store_name()
    monkeypatch.setenv(keystore.STORE_ENV, "secret-service")
    assert isinstance(keystore.backend(), keystore._SecretService)
    monkeypatch.setenv(keystore.STORE_ENV, "a-store-of-its-own")
    with pytest.raises(keystore.StoreUnavailable, match="names no store"):
        keystore.backend().find(None)
    assert keystore.key_id(bytes(32)) == keystore.key_id(bytes(32)) != keystore.key_id(bytes([1] * 32))
    assert len(keystore.key_id(bytes(32))) == 2 * keystore.ID_BYTES


def test_the_secret_service_failing_is_never_taken_for_no_key(monkeypatch):
    """A Secret Service that fails is StoreUnavailable, never "no key yet" (which would make a second key)."""

    class Failing:
        @staticmethod
        def dbus_init():
            raise RuntimeError("no session bus")

    monkeypatch.setitem(sys.modules, "secretstorage", Failing)
    with pytest.raises(keystore.StoreUnavailable, match="no Secret Service answered"):
        keystore._SecretService().find(None)
    with pytest.raises(keystore.StoreUnavailable):
        keystore._SecretService().add("0" * 16, bytes(32))


@pytest.fixture
def keychain(as_system, monkeypatch):
    """macOS's Keychain stood in (`osys.macos`'s three questions to it, answered from a dict: service and account ->
    the secret), as on macOS (the family) with the system's store chosen; none known before or after the test."""
    from taslation.osys import macos

    items: dict[tuple[str, str], bytes] = {}

    def add(service, account, label, secret):
        assert label == keystore.LABEL and isinstance(secret, bytes)
        items.setdefault((service, account), secret)  # (a duplicate item is no error, as errSecDuplicateItem is not)

    monkeypatch.setattr(macos, "keychain_accounts", lambda service: [a for s, a in items if s == service])
    monkeypatch.setattr(macos, "keychain_secret", lambda service, account: items.get((service, account)))
    monkeypatch.setattr(macos, "keychain_add", add)
    as_system(osys.MACOS)
    monkeypatch.delenv(keystore.STORE_ENV, raising=False)
    keystore.forget()
    yield items
    keystore.forget()


def test_on_macos_the_key_is_kept_in_the_keychain_by_its_id(keychain):
    sealed = protect.seal(b'{"schema": 1}')
    assert sealed.startswith(protect.KEY_HEADER) and protect.available() and protect.missing() == ""
    assert list(keychain) == [(keystore.KEYCHAIN_SERVICE, keystore.key_id(next(iter(keychain.values()))))]
    keystore.forget()  # (the key read from the stand-in again)
    assert protect.open_(sealed) == b'{"schema": 1}'
    assert keystore.store_name() == keystore._Keychain.name
    found = keystore._Keychain().find(None)
    assert found == [(kid, key) for (_service, kid), key in keychain.items()]
    assert keystore._Keychain().find("0" * 2 * keystore.ID_BYTES) == []


def test_the_keychain_failing_is_never_taken_for_no_key(keychain, monkeypatch):
    """A Keychain that does not answer (locked and not allowed to ask, a dialog refused) is StoreUnavailable, never
    "no key yet" (which would make a second key); nothing is sealed then."""
    from taslation.osys import macos

    def refuse(*_args):
        raise macos.KeychainError(-25308, "User interaction is not allowed.")

    for name in ("keychain_accounts", "keychain_secret", "keychain_add"):
        monkeypatch.setattr(macos, name, refuse)
    with pytest.raises(keystore.StoreUnavailable, match="Keychain did not answer"):
        keystore._Keychain().find(None)
    with pytest.raises(keystore.StoreUnavailable, match="Keychain did not answer"):
        keystore._Keychain().find("0" * 16)
    with pytest.raises(keystore.StoreUnavailable, match="Keychain did not keep"):
        keystore._Keychain().add("0" * 16, bytes(32))
    assert "Keychain" in protect.missing() and not protect.available()
    with pytest.raises(protect.Unavailable):
        protect.seal(b"{}")
    assert keychain == {}


@pytest.mark.skipif(sys.platform == "darwin", reason="off macOS: no Security framework to ask")
def test_off_macos_the_keychain_answers_nothing_and_says_so():
    with pytest.raises(keystore.StoreUnavailable, match="Keychain did not answer"):
        keystore._Keychain().find(None)


@pytest.mark.skipif(sys.platform != "darwin" or os.environ.get("TASLATION_TEST_KEYCHAIN") != "1",
                    reason="macOS only, with a keychain of the run's own (TASLATION_TEST_KEYCHAIN=1)")
def test_the_real_keychain_keeps_the_key_across_processes(monkeypatch, tmp_path):
    """The real login keychain (a keychain of the macOS workflow's own, its default and only one): a key added by
    this process, read by another."""
    monkeypatch.setenv(keystore.STORE_ENV, keystore.KEYCHAIN)
    keystore.forget()
    sealed = protect.seal(b'{"schema": 1}')
    keystore.forget()
    assert protect.open_(sealed) == b'{"schema": 1}'
    path = tmp_path / "sealed.bin"
    path.write_bytes(sealed)
    code = ("import sys; from taslation import protect; "
            "sys.exit(0 if protect.open_(open(sys.argv[1], 'rb').read()) == b'{\"schema\": 1}' else 1)")
    env = {**os.environ, keystore.STORE_ENV: keystore.KEYCHAIN}
    assert subprocess.run([sys.executable, "-c", code, str(path)], env=env, timeout=60).returncode == 0
    keystore.forget()


@pytest.mark.skipif(sys.platform != "linux" or os.environ.get("TASLATION_TEST_SECRET_SERVICE") != "1",
                    reason="Linux only, with a Secret Service of the run's own (TASLATION_TEST_SECRET_SERVICE=1)")
def test_the_real_secret_service_keeps_the_key_across_processes(monkeypatch, tmp_path):
    monkeypatch.setenv(keystore.STORE_ENV, keystore.SECRET_SERVICE)
    keystore.forget()
    sealed = protect.seal(b'{"schema": 1}')
    keystore.forget()  # (what this process read forgotten: the key comes from the store again)
    assert protect.open_(sealed) == b'{"schema": 1}'
    path = tmp_path / "sealed.bin"
    path.write_bytes(sealed)
    code = ("import sys; from taslation import protect; "
            "sys.exit(0 if protect.open_(open(sys.argv[1], 'rb').read()) == b'{\"schema\": 1}' else 1)")
    env = {**os.environ, keystore.STORE_ENV: keystore.SECRET_SERVICE}
    assert subprocess.run([sys.executable, "-c", code, str(path)], env=env, timeout=60).returncode == 0
    keystore.forget()


# ------------------------------------------------------------------ the processes (POSIX)
def test_windows_priority_classes_stand_for_nice_values_and_back():
    for cls, nice in procs.NICE_OF_CLASS.items():
        assert procs.class_of_nice(nice) == cls
    assert procs.class_of_nice(3) == procs.NORMAL and procs.class_of_nice(7) == procs.BELOW_NORMAL
    assert procs.NICE_OF_CLASS[llama_server.BELOW_NORMAL_PRIORITY_CLASS] > 0
    assert procs.NICE_OF_CLASS[llama_server.IDLE_PRIORITY_CLASS] == 19


def test_priorities_are_lowered_only_where_they_can_be_raised_again(monkeypatch):
    """``RLIMIT_NICE`` of 0 (most systems): a nice value of 0 cannot be set again once raised - nothing is lowered."""
    monkeypatch.setattr(procs, "supported", lambda: True)
    for limit, ok_at_0 in ((0, False), (20, True), (40, True)):
        monkeypatch.setattr(procs, "_nice_floor", lambda limit=limit: max(-20, 20 - limit))
        assert procs.reversible(0) is ok_at_0
    monkeypatch.setattr(procs, "_nice_floor", lambda: 20)
    assert not procs.reversible(0) and not procs.reversible(19)
    monkeypatch.setattr(procs, "_nice_floor", lambda: 0)
    assert procs.reversible(19) and procs.reversible(0) and not procs.reversible(-1)
    monkeypatch.setattr(procs, "supported", lambda: False)
    assert not procs.reversible(19)


def test_on_another_posix_system_no_process_is_named_and_nothing_is_lowered(monkeypatch):
    monkeypatch.setattr(procs, "family", lambda platform=None: osys.OTHER)
    assert not procs.supported() and procs.info(os.getpid()) is None and procs.parents() == {}
    assert not procs.reversible(0) and not procs.same(os.getpid(), 1)


INTERFACE = ("process_info", "process_list", "wait_exit", "terminate", "priority_class", "set_priority_class", "pinned",
             "ask_to_stop", "supported", "may_set_back", "reap", "record_lock")  # (`osys.procs`'s docstring)


def test_the_translation_program_s_processes_are_asked_through_one_interface_per_system(monkeypatch):
    """`procs.native()`: Windows' helpers (`osys.winprocs`) on Windows, `osys.procs` on every other system, chosen at
    each call; both give the same names with the same parameters, and one `ProcessInfo` is every system's."""
    import inspect

    from taslation.osys import winprocs

    for name in INTERFACE:
        ours, windows = getattr(procs, name), getattr(winprocs, name)
        assert list(inspect.signature(ours).parameters) == list(inspect.signature(windows).parameters), name
    for system, module in ((osys.WINDOWS, winprocs), (osys.LINUX, procs), (osys.MACOS, procs), (osys.OTHER, procs)):
        monkeypatch.setattr(procs, "family", lambda platform=None, system=system: system)
        assert procs.native() is module
    assert llama_server.ProcessInfo is procs.ProcessInfo is procs.Info


def test_on_macos_a_process_is_named_by_libproc_and_nothing_is_lowered(monkeypatch):
    """libproc stood in (`osys.macos`): the program's path and the start in microseconds since 1970, a zombie no
    process, the children by their parent; a nice value is never lowered for a process that is not root's (macOS
    lets it be raised only), on any system the test runs on."""
    from taslation.osys import macos

    table = {100: (1, macos.SZOMB - 3, 1_700_000_000, 250_000, "/usr/bin/one"),
             101: (100, macos.SZOMB - 3, 1_700_000_001, 7, "/opt/two"),
             102: (100, macos.SZOMB, 1_700_000_002, 0, "/opt/gone")}

    def bsd_info(pid):
        if pid not in table:
            return None
        ppid, status, sec, usec, _exe = table[pid]
        return macos.BsdInfo(pbi_ppid=ppid, pbi_status=status, pbi_start_tvsec=sec, pbi_start_tvusec=usec)

    monkeypatch.setattr(procs, "family", lambda platform=None: osys.MACOS)
    monkeypatch.setattr(macos, "libproc", lambda: object())
    monkeypatch.setattr(macos, "bsd_info", bsd_info)
    monkeypatch.setattr(macos, "program_of", lambda pid: table[pid][4] if pid in table else None)
    monkeypatch.setattr(macos, "pids", lambda: [100, 101, 102, 103])
    assert procs.supported()
    assert procs.info(100) == procs.Info("/usr/bin/one", 1_700_000_000_250_000)
    assert procs.info(101) == procs.Info("/opt/two", 1_700_000_001_000_007)
    assert procs.info(102) is None and procs.info(103) is None and procs.info(0) is None
    assert procs.same(101, 1_700_000_001_000_007) and not procs.same(101, 1_700_000_001)
    assert procs.parents() == {1: [100], 100: [101]}
    if not hasattr(os, "geteuid") or os.geteuid() != 0:
        assert not procs.reversible(0) and not procs.reversible(19)
    monkeypatch.setattr(macos, "libproc", lambda: None)
    assert not procs.supported() and procs.info(100) is None and procs.parents() == {}


posix_named = pytest.mark.skipif(sys.platform not in ("linux", "darwin"),
                                 reason="Linux and macOS only: processes named (/proc, libproc), signals, flock")


@posix_named
def test_a_process_is_named_by_its_program_and_its_start():
    me = procs.info(os.getpid())
    assert me is not None
    # (macOS names the program that runs: a framework build's Python.app inside the framework for its bin/python3)
    assert os.path.realpath(me.exe) == os.path.realpath(sys.executable) or (
        sys.platform == "darwin" and Path(me.exe).name.lower().startswith("python")), me.exe
    assert procs.same(os.getpid(), me.started) and not procs.same(os.getpid(), me.started + 1)
    assert llama_server.process_info(os.getpid()) == llama_server.ProcessInfo(me.exe, me.started)
    assert procs.info(2 ** 22 + 7) is None  # (above pid_max on the runners, and macOS's 99,999: no such process)


@posix_named
def test_a_server_in_a_session_of_its_own_stops_at_sigint_and_its_children_are_known():
    code = ("import subprocess, sys, time\n"
            "c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
            "print(c.pid, flush=True)\n"
            "try:\n    time.sleep(60)\nexcept KeyboardInterrupt:\n    c.kill(); sys.exit(0)\n")
    proc = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True, start_new_session=True)
    try:
        child = int(proc.stdout.readline())
        me = procs.info(proc.pid)
        assert me is not None
        assert child in procs.parents().get(proc.pid, [])
        assert [pid for pid, _started in llama_server.descendants(proc.pid, me.started)] == [child]
        assert procs.ask_to_stop(proc.pid, me.started)
        assert proc.wait(10) == 0 and procs.wait_gone(proc.pid, me.started, 5.0)
        assert not procs.kill(proc.pid, me.started)  # (gone: nothing is sent to a number that may be another's)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(5)


@posix_named
def test_a_child_is_reniced_thread_by_thread_and_killed_by_its_start():
    """(macOS keeps one nice value for the process: its number alone stands for its threads)"""
    proc = subprocess.Popen([sys.executable, "-c", "import threading, time\n"
                             "threading.Thread(target=time.sleep, args=(60,), daemon=True).start(); time.sleep(60)"])
    try:
        time.sleep(0.3)
        me = procs.info(proc.pid)
        assert me is not None
        assert len(procs.threads_of(proc.pid)) >= 2 if sys.platform == "linux" else procs.threads_of(proc.pid) == [
            proc.pid]
        assert procs.set_nice(proc.pid, 7) and procs.nice_of(proc.pid) == 7
        assert all(os.getpriority(os.PRIO_PROCESS, tid) == 7 for tid in procs.threads_of(proc.pid))
        assert llama_server.priority_class(proc.pid, me.started) == procs.BELOW_NORMAL
        assert procs.kill(proc.pid, me.started)
        assert proc.wait(10) == -signal.SIGKILL
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(5)


@linux_only
def test_a_thread_is_lowered_where_it_can_be_raised_again_or_for_good(monkeypatch):
    """(each in a thread of its own, which ends with it: what it lowers goes with it) Where a nice value cannot be set
    back (`procs.reversible` False, as on GitHub's runners), a worker stays at normal - it may have to wait at normal
    for a page job (`threads.at_least_normal`) - and a thread lowered for good, which never does, goes below normal."""
    from taslation import threads

    monkeypatch.setattr(procs, "reversible", lambda nice: False)
    seen = {}

    def run(name, for_good):
        threads.lower_priority(for_good=for_good)
        seen[name] = threads.thread_priority()

    for name, for_good in (("worker", False), ("for good", True)):
        thread = threading.Thread(target=run, args=(name, for_good))
        thread.start()
        thread.join(10)
    assert seen == {"worker": threads.NORMAL, "for good": threads.BELOW_NORMAL}
    assert threads.thread_priority() == threads.NORMAL  # (the test's own thread untouched)


@posix_named
def test_the_records_lock_is_held_across_processes_and_entered_again_by_its_thread(tmp_path):
    record = tmp_path / "engines.json"
    lock_file = record.with_name(record.name + ".lock")
    probe = ("import fcntl, sys\nf = open(sys.argv[1], 'a+b')\n"
             "try:\n    fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)\nexcept OSError:\n    sys.exit(1)\n")
    with llama_server._Lock(record) as lock:
        assert lock.held and lock_file.is_file()
        with llama_server._Lock(record) as again:  # (the same thread: entered again, as a mutex is)
            assert again.held
        assert subprocess.run([sys.executable, "-c", probe, str(lock_file)], timeout=30).returncode == 1
    assert subprocess.run([sys.executable, "-c", probe, str(lock_file)], timeout=30).returncode == 0


# ------------------------------------------------------------------ the Trash
@pytest.fixture
def home_trash(tmp_path, monkeypatch):
    """The home Trash in the test's own folder (``XDG_DATA_HOME``); this user's number as the files have it."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setattr(trash.os, "getuid", lambda: os.stat(tmp_path).st_uid, raising=False)
    return tmp_path / "data" / "Trash"


def _info(record: Path) -> dict[str, str]:
    lines = record.read_text("ascii").splitlines()
    assert lines[0] == "[Trash Info]"
    return dict(line.split("=", 1) for line in lines[1:])


def test_a_file_goes_to_the_home_trash_with_its_record(home_trash, tmp_path):
    folder = tmp_path / "books"
    folder.mkdir()
    one = folder / "Book 1 #1.json"
    one.write_text("{}", "utf-8")
    where = trash.move(one)
    assert not one.exists() and where == home_trash / "files" / one.name and where.read_text("utf-8") == "{}"
    info = _info(home_trash / "info" / (one.name + trash.INFO_SUFFIX))
    assert unquote(info["Path"]) == str(Path(os.path.realpath(folder)) / one.name)
    assert "%20" in info["Path"] and "%23" in info["Path"]  # (percent-encoded as the specification asks)
    assert time.strptime(info["DeletionDate"], "%Y-%m-%dT%H:%M:%S")
    two = folder / one.name
    two.write_text("[]", "utf-8")
    assert trash.move(two) == home_trash / "files" / "Book 1 #1.2.json"  # (the name taken: the next free one)
    assert (home_trash / "info" / ("Book 1 #1.2.json" + trash.INFO_SUFFIX)).is_file()


def test_a_file_on_another_device_goes_to_that_devices_trash_or_stays(home_trash, tmp_path, monkeypatch):
    (tmp_path / "stick" / "books").mkdir(parents=True)
    top = Path(os.path.realpath(tmp_path / "stick"))
    kept = top / "books" / "kept.json"
    kept.write_text("{}", "utf-8")
    monkeypatch.setattr(trash, "_device_of", lambda path: -1)  # (the home Trash on another device than the file)
    monkeypatch.setattr(trash, "topdir", lambda path: top)
    found = trash.trash_for(kept)
    uid = str(trash.os.getuid())
    assert found == (top / f".Trash-{uid}", top)
    where = trash.move(kept)
    assert where == top / f".Trash-{uid}" / "files" / "kept.json" and not kept.exists()
    info = _info(top / f".Trash-{uid}" / "info" / ("kept.json" + trash.INFO_SUFFIX))
    assert info["Path"] == "books/kept.json"  # (from the device's top)
    other = top / "books" / "other.json"
    other.write_text("{}", "utf-8")
    monkeypatch.setattr(trash, "trash_for", lambda path: None)  # (no Trash that may be used there)
    with pytest.raises(trash.Refused):
        trash.move(other)
    assert other.read_text("utf-8") == "{}"


def test_recycle_moves_to_the_trash_one_by_one_and_says_the_first_it_could_not(home_trash, tmp_path, monkeypatch):
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.LINUX)  # (the freedesktop.org Trash, on any system)
    files = []
    for name in ("a.json", "b.json", "c.json"):
        files.append(tmp_path / name)
        files[-1].write_text(name, "utf-8")
    real_move = trash.move
    monkeypatch.setattr(trash, "move", lambda p: real_move(p) if p.name != "b.json" else (_ for _ in ()).throw(
        trash.Refused(18, "no Trash on the device of", str(p))))
    with pytest.raises(recycle.NoRecycleBin, match="did not take 2 file"):
        recycle._to_trash(files)
    assert not files[0].exists() and files[1].exists() and files[2].exists()  # (none deleted for good)


def test_on_macos_recycle_moves_to_the_finder_s_trash_one_by_one(tmp_path, monkeypatch):
    """NSFileManager's Trash stood in (`osys.macos`): each file moved by itself; a volume without a Trash for this
    user keeps all its files; the first the Trash refuses stops the rest, none deleted."""
    from taslation.osys import macos

    gone = tmp_path / "gone"
    gone.mkdir()
    files = []
    for name in ("a.json", "b.json", "c.json"):
        files.append(tmp_path / name)
        files[-1].write_text(name, "utf-8")

    def move(path):
        if Path(path).name == "c.json":
            raise OSError(5, "the Trash did not take it (stood in)", str(path))
        return Path(path).replace(gone / Path(path).name)

    monkeypatch.setattr(osys, "family", lambda platform=None: osys.MACOS)
    monkeypatch.setattr(macos, "can_trash_here", lambda: False)
    assert not recycle.available()
    with pytest.raises(recycle.NoRecycleBin, match="no Recycle Bin on this system"):
        recycle.to_recycle_bin(files)
    monkeypatch.setattr(macos, "can_trash_here", lambda: True)
    monkeypatch.setattr(macos, "can_trash", lambda path: Path(path).name != "b.json")
    monkeypatch.setattr(macos, "trash", move)
    assert recycle.available()
    with pytest.raises(recycle.NoRecycleBin, match="has no Recycle Bin"):
        recycle.to_recycle_bin(files)
    assert all(p.exists() for p in files)  # (nothing moved: the volume of one has no Trash)
    monkeypatch.setattr(macos, "can_trash", lambda path: True)
    assert recycle.to_recycle_bin(files[:2] + [tmp_path / "missing.json"]) == files[:2]
    assert sorted(p.name for p in gone.iterdir()) == ["a.json", "b.json"]
    with pytest.raises(recycle.NoRecycleBin, match="did not take 1 file"):
        recycle.to_recycle_bin(files[2:])
    assert files[2].exists()


@linux_only
def test_recycle_on_linux_puts_the_files_in_the_trash(home_trash, tmp_path):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    a.write_text("a", "utf-8")
    b.write_text("b", "utf-8")
    assert recycle.available() and recycle.to_recycle_bin([a, b, tmp_path / "missing.json"]) == [a, b]
    assert sorted(p.name for p in (home_trash / "files").iterdir()) == ["a.json", "b.json"]


# ------------------------------------------------------------------ ICU
def test_icu_is_looked_for_by_its_versioned_name_in_the_system_folders(tmp_path, monkeypatch):
    for name in ("libicuuc.so.70", "libicuuc.so.74", "libicuuc.so", "libicuuc.so.74.2", "libicui18n.so.74"):
        (tmp_path / name).write_bytes(b"")
    found = icu.linux_candidates([tmp_path, tmp_path / "missing"])
    assert found == [(tmp_path / "libicuuc.so.74", 74), (tmp_path / "libicuuc.so.70", 70)]
    folders = icu.linux_folders()  # (the system's folders alone: never one a variable names)
    assert Path("/usr/lib") in folders and Path("/usr/lib64") in folders and len(folders) == len(set(folders))
    from taslation.osys import macos
    from taslation.render import breaks

    monkeypatch.setattr(icu, "family", lambda platform=None: osys.MACOS)
    monkeypatch.setattr(macos, "line_breaks_available", lambda: False)
    assert icu.load() is None  # (macOS without CoreFoundation: the rules stand in)
    monkeypatch.setattr(macos, "line_breaks_available", lambda: True)
    lib = icu.load()  # (macOS: ICU through CoreFoundation's tokenizer, asked in UTF-16 units as ICU is)
    assert lib.line_cuts is macos.line_breaks and "CFStringTokenizer" in lib.library
    asked = []

    def line_cuts(data, units, locale):
        asked.append((data, units, locale))
        return [1, 2, 3]

    monkeypatch.setattr(breaks, "_ICU", SimpleNamespace(library="a stand-in", line_cuts=line_cuts))
    text = "a\U0001F600bc"  # (a letter beyond the Basic Multilingual Plane takes two units: no cut inside it)
    assert breaks._icu_cuts(text) == [1, 2]
    assert asked == [(text.encode("utf-16-le"), 5, "th")]
    monkeypatch.setattr(breaks, "_ICU", SimpleNamespace(library="a stand-in", line_cuts=lambda *_a: None))
    assert breaks._icu_cuts("กข") is None


@pytest.mark.skipif(sys.platform != "linux" or not icu.linux_candidates(),
                    reason="Linux only, with the system's ICU (libicuuc.so.<major>)")
def test_linux_s_own_icu_finds_thai_words(monkeypatch):
    from taslation.render import breaks

    lib = icu.load()
    assert lib is not None and all(hasattr(lib, name) for name in icu.FUNCTIONS)
    monkeypatch.setattr(breaks, "_ICU", None)  # (looked for again here, and as it was after the test)
    breaks._cuts.cache_clear()
    try:
        assert breaks.native_available()
        cuts = breaks.thai_cuts("ฉันไม่รู้")
        assert cuts and all(0 < c < len("ฉันไม่รู้") for c in cuts)
    finally:
        breaks._cuts.cache_clear()


# ------------------------------------------------------------------ the translation program per system
def test_the_programs_names_per_system():
    assert llama_server.exe_name(osys.WINDOWS) == "llama-server.exe"
    assert llama_server.exe_name(osys.LINUX) == llama_server.exe_name(osys.MACOS) == "llama-server"
    assert llama_server.library_name("cuda", osys.WINDOWS) == "ggml-cuda.dll"
    assert llama_server.library_name("vulkan", osys.LINUX) == "libggml-vulkan.so"
    assert llama_server.library_name("cpu", osys.MACOS) == "libggml-cpu.dylib"
    assert llama_server.EXE_NAME == llama_server.exe_name() and llama_server.BACKEND_DLL == llama_server.library_name(
        "cuda")
    assert setup_models.ENGINE_BACKENDS == {"cuda": llama_server.BACKEND_DLL, "vulkan": llama_server.VULKAN_DLL}


def test_on_linux_nvidia_s_driver_library_is_asked_by_its_name_and_nowhere_but_windows_and_linux(monkeypatch):
    """`devices._nvml_first` on Linux: ``libnvidia-ml.so.1`` (NVIDIA's driver library, which nvidia-smi uses) loaded
    by its name, the same functions asked as on Windows - the card's name, memory and the driver's version for the
    start's one judgement of the card (`ocr.place.card_total`), the translator's place (`translate.models.on_gpu`)
    and the KV cache (`llama_server.small_gpu`). No driver (the library missing): nothing, as without NVIDIA's card.
    macOS and the others: never asked. The library is a stand-in."""
    import ctypes

    from taslation import devices

    loaded: list[str] = []

    class Nvml:
        def nvmlInit_v2(self):
            return 0

        def nvmlDeviceGetHandleByIndex_v2(self, index, handle):
            return 0

        def nvmlDeviceGetName(self, handle, name, size):
            name.value = b"Stand-in GPU"
            return 0

        def nvmlDeviceGetMemoryInfo(self, handle, memory):
            memory._obj.total, memory._obj.used = 8192 * 1024 * 1024, 512 * 1024 * 1024
            return 0

        def nvmlSystemGetDriverVersion(self, version, size):
            version.value = b"580.95.05"
            return 0

        def nvmlShutdown(self):
            return 0

    def cdll(name, *args, **kwargs):
        loaded.append(name)
        return Nvml()

    def version() -> str:  # (`devices.nvml_driver_version`'s question: conftest stands in for the function itself)
        text = ctypes.create_string_buffer(devices.NVML_VERSION_CHARS)
        asked = devices._nvml_first(lambda nvml, handle: nvml.nvmlSystemGetDriverVersion(text, 80) == 0)
        return text.value.decode("ascii") if asked else ""

    monkeypatch.setattr(devices, "sys", SimpleNamespace(platform="linux", modules=sys.modules))
    monkeypatch.setattr(ctypes, "CDLL", cdll)
    assert devices.nvml_memory_mib() == 8192 and devices.nvml_usage_mib() == (8192, 512)
    assert devices.nvml_name() == "Stand-in GPU" and version() == "580.95.05"
    assert set(loaded) == {devices.NVML_LINUX} == {"libnvidia-ml.so.1"}

    def missing(name, *args, **kwargs):
        raise OSError(f"{name}: cannot open shared object file")

    monkeypatch.setattr(ctypes, "CDLL", missing)  # (no NVIDIA driver)
    assert devices.nvml_memory_mib() == 0 and devices.nvml_name() == "" and version() == ""
    monkeypatch.setattr(ctypes, "CDLL", lambda *a, **k: pytest.fail("NVML was asked on macOS"))
    monkeypatch.setattr(devices, "sys", SimpleNamespace(platform="darwin", modules=sys.modules))
    assert devices.nvml_usage_mib() is None


def test_the_pin_names_each_systems_builds():
    assert setup_models.engine_system("win32", "ARM64") == "windows-x64"  # (Windows: the top level, as always)
    assert setup_models.engine_system("linux", "x86_64") == "linux-x64"
    assert setup_models.engine_system("linux", "aarch64") == "linux-arm64"
    assert setup_models.engine_system("darwin", "arm64") == "macos-arm64"
    assert setup_models.engine_system("darwin", "x86_64") == "macos-x64"
    assert setup_models.engine_system("freebsd14", "amd64") == "" and setup_models.engine_system("linux", "riscv64") == ""


def _item(name: str, data: bytes) -> dict:
    return {"file": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def test_the_checkouts_pin_reads_as_ever_and_a_pin_may_hold_other_systems(tmp_path):
    real = setup_models.read_engine_pin(ROOT / "engine-pin.json")
    assert setup_models.pin_for_system(real, "windows-x64") is real
    assert setup_models.pin_for_system({**real, "systems": {}}, "linux-x64")["variants"] == {}
    pin = {**real, "systems": {"linux-x64": {"variants": {"cpu": [_item("llama-b1-bin-ubuntu-x64.tar.gz", b"x")]},
                                             "disk_bytes": {"cpu": 5}}}}
    path = tmp_path / "engine-pin.json"
    path.write_text(json.dumps(pin), "utf-8")
    read = setup_models.read_engine_pin(path)
    linux = setup_models.pin_for_system(read, "linux-x64")
    assert list(linux["variants"]) == ["cpu"] and setup_models.engine_disk_bytes(linux, "cpu") == 5
    assert linux["tag"] == real["tag"] and setup_models.pin_for_system(read, "windows-x64")["variants"] == real["variants"]
    for systems in ({"windows-x64": {"variants": real["variants"]}}, {"plan9-x64": {"variants": real["variants"]}},
                    {"linux-x64": {"variants": {}}}, {"linux-x64": {"variants": {"cpu": [{"file": "a/b"}]}}},
                    {"linux-x64": {"variants": {"cpu": [_item("a.tar.gz", b"a")]}, "disk_bytes": {"cuda": 1}}},
                    ["linux-x64"]):
        path.write_text(json.dumps({**real, "systems": systems}), "utf-8")
        with pytest.raises(ValueError):
            setup_models.read_engine_pin(path)


def test_the_checkouts_pin_names_the_builds_of_linux_and_macos_of_its_release():
    """The release's own archives for the other systems (the sizes and sums are GitHub's list of the release's
    assets; that they unpack and run is established for a build only once it is downloaded - the Linux workflow does
    it for linux-x64's CPU and Vulkan builds, the macOS workflow for macos-arm64's): the CPU build of each, of the same
    release as Windows' builds; Linux's
    Vulkan builds; for linux-x64 the CUDA build with its CUDA runtime, of one CUDA version, the newest the release
    has - as Windows' cuda variant is -, and no arm64 CUDA build. Their names are the release's. No build for Intel
    Macs: they are no longer supported (llama.cpp builds nothing for them after b13171)."""
    real = setup_models.read_engine_pin(ROOT / "engine-pin.json")
    tag = real["tag"]
    names = {"linux-x64": "ubuntu-x64", "linux-arm64": "ubuntu-arm64", "macos-arm64": "macos-arm64"}
    builds = {"linux-x64": ["cpu", "cuda", "vulkan"], "linux-arm64": ["cpu", "vulkan"], "macos-arm64": ["cpu"]}
    assert sorted(real["systems"]) == sorted(names)
    assert set(names) | {"windows-x64"} == set(setup_models.ENGINE_SYSTEMS)
    for system, name in names.items():
        pinned = setup_models.pin_for_system(real, system)
        assert sorted(pinned["variants"]) == builds[system] and pinned["tag"] == tag
        for variant, files in pinned["variants"].items():
            assert all(item["bytes"] > 1_000_000 and re.fullmatch(r"[0-9a-f]{64}", item["sha256"]) for item in files)
            if system == "linux-x64" and variant in ("cpu", "vulkan"):  # (measured on the Linux workflow's runner)
                assert setup_models.engine_disk_bytes(pinned, variant) == {"cpu": 49_000_000,
                                                                           "vulkan": 95_000_000}[variant]
            elif system == "macos-arm64":  # (measured on the macOS workflow's runner: 34,001,965 bytes)
                assert setup_models.engine_disk_bytes(pinned, variant) == 35_000_000
            else:  # (not measured unpacked yet: the room is counted as three times the downloads)
                unpacked = round(sum(item["bytes"] for item in files) * setup_models.ENGINE_UNPACKED_FACTOR)
                assert setup_models.engine_disk_bytes(pinned, variant) == unpacked
        [cpu] = pinned["variants"]["cpu"]
        assert cpu["file"] == f"llama-{tag}-bin-{name}.tar.gz"
        if "vulkan" in pinned["variants"]:
            [vulkan] = pinned["variants"]["vulkan"]
            assert vulkan["file"] == f"llama-{tag}-bin-{name.replace('ubuntu-', 'ubuntu-vulkan-')}.tar.gz"
    build, runtime = setup_models.pin_for_system(real, "linux-x64")["variants"]["cuda"]
    # (Windows' CUDA package, no longer pinned since 2.13.0, as the TU11x build's workflow still names it)
    official = json.loads((ROOT / ".github" / "engine-tu11x" / "official-cuda.json").read_text("utf-8"))
    windows_cuda = re.search(r"-cuda-(\d+\.\d+)-", official["file"]).group(1)
    linux_cuda = re.fullmatch(rf"llama-{tag}-bin-ubuntu-cuda-(\d+\.\d+)-x64\.tar\.gz", build["file"]).group(1)
    assert linux_cuda == windows_cuda  # (the newest CUDA the release has, on both systems)
    assert runtime["file"] == "cudart-" + build["file"]  # (the release's name for the build's CUDA runtime)
    assert runtime["bytes"] > build["bytes"]  # (the runtime is the larger part, as on Windows)


def test_an_intel_mac_is_no_longer_supported_and_said_so_before_anything_is_downloaded(tmp_path, monkeypatch,
                                                                                        capsys):
    """An Intel Mac (`osys.intel_mac`: macOS, neither the kernel nor the hardware arm64; a program under Rosetta 2 on
    Apple silicon is none): setup_models.py stops at once with the one line, exit code 1, nothing fetched or made -
    also `install_engine` asked for its build directly -, and doctor says it as a fault."""
    app = tmp_path / "app"
    app.mkdir()
    (app / setup_models.ENGINE_PIN).write_bytes((ROOT / "engine-pin.json").read_bytes())
    monkeypatch.setattr(setup_models.urllib.request, "urlopen", lambda *a, **k: pytest.fail("something was fetched"))
    monkeypatch.setattr(setup_models, "engine_system", lambda *a, **k: setup_models.ENGINE_INTEL_MAC)
    assert setup_models.install_engine("cpu", app) == 1
    assert capsys.readouterr().out.strip() == ("The translation program was not installed: Intel Macs are no longer "
                                               "supported: TASlation runs on Macs with Apple silicon only.")
    assert sorted(p.name for p in app.iterdir()) == [setup_models.ENGINE_PIN]
    assert setup_models.engine_system("darwin", "x86_64") == setup_models.ENGINE_INTEL_MAC
    assert setup_models.ENGINE_INTEL_MAC not in setup_models.ENGINE_SYSTEMS
    real = setup_models.read_engine_pin(ROOT / "engine-pin.json")
    assert setup_models.ENGINE_INTEL_MAC not in real["systems"]
    monkeypatch.setattr(setup_models.osys, "intel_mac", lambda: True)
    assert setup_models.main(["--engine", "cpu", "--app-dir", str(app)]) == 1
    out = capsys.readouterr()
    assert out.out == "" and out.err.strip() == osys.INTEL_MAC_UNSUPPORTED



@pytest.mark.parametrize("family, kernel, hardware, intel", [
    ("macos", "x86_64", False, True), ("macos", "arm64", True, False),
    ("macos", "x86_64", True, False),  # (a program under Rosetta 2 on Apple silicon: install.sh names that itself)
    ("linux", "x86_64", False, False), ("windows", "", False, False)])
def test_an_intel_mac_is_told_by_the_kernel_and_the_hardware(monkeypatch, family, kernel, hardware, intel):
    monkeypatch.setattr(osys, "family", lambda platform=None: family)
    monkeypatch.setattr(osys, "machine", lambda: kernel)
    monkeypatch.setattr(osys, "_hardware_arm64", lambda: hardware)
    assert osys.intel_mac() is intel


def test_a_system_the_pin_has_no_build_for_installs_nothing_and_says_which(tmp_path, monkeypatch, capsys):
    app = tmp_path / "app"
    app.mkdir()
    (app / setup_models.ENGINE_PIN).write_bytes((ROOT / "engine-pin.json").read_bytes())
    monkeypatch.setattr(setup_models.urllib.request, "urlopen", lambda *a, **k: pytest.fail("something was fetched"))
    monkeypatch.setattr(setup_models, "engine_system", lambda *a, **k: "linux-arm64")
    assert setup_models.install_engine("cuda", app) == 1  # (arm64's CUDA build is not pinned)
    assert "has no variant 'cuda for linux-arm64'" in capsys.readouterr().out
    monkeypatch.setattr(setup_models, "engine_system", lambda *a, **k: "")  # (a system the pin cannot name)
    assert setup_models.install_engine("cpu", app) == 1
    assert f"has no variant 'cpu for {sys.platform}'" in capsys.readouterr().out
    assert sorted(p.name for p in app.iterdir()) == [setup_models.ENGINE_PIN]


def _tar(path: Path, members: list[tuple[str, bytes | None, int, str]]) -> bytes:
    """A .tar.gz of *members*: (name, data or None for a link, mode, the link's target); a name that ends with "/" is
    a folder's, and a target that begins with "hard:" a hard link's (the name of the archive's file it links to)."""
    with tarfile.open(path, "w:gz") as tf:
        for name, data, mode, target in members:
            info = tarfile.TarInfo(name.rstrip("/"))
            info.mode = mode
            if name.endswith("/"):
                info.type = tarfile.DIRTYPE
                tf.addfile(info)
            elif data is None:
                info.type = tarfile.LNKTYPE if target.startswith("hard:") else tarfile.SYMTYPE
                info.linkname = target.removeprefix("hard:")
                tf.addfile(info)
            else:
                info.size = len(data)
                tf.addfile(info, io.BytesIO(data))
    return path.read_bytes()


def test_a_tar_gz_is_unpacked_with_its_modes_and_one_that_leaves_its_folder_is_not(tmp_path):
    good = tmp_path / "good.tar.gz"
    _tar(good, [("build/bin/llama-server", b"\x7fELF server", 0o755, ""), ("LICENSE", b"lic", 0o644, "")])
    out = tmp_path / "out"
    out.mkdir()
    setup_models._unpack(good, out)
    assert (out / "build" / "bin" / "llama-server").read_bytes() == b"\x7fELF server" and (out / "LICENSE").is_file()
    if os.name == "posix":
        assert os.access(out / "build" / "bin" / "llama-server", os.X_OK)
    rooted = tmp_path / "rooted.tar.gz"
    _tar(rooted, [("/abs", b"x", 0o644, "")])
    (tmp_path / "rooted").mkdir()
    setup_models._unpack(rooted, tmp_path / "rooted")  # (the filter strips the leading slash: inside the folder)
    assert [p.name for p in (tmp_path / "rooted").iterdir()] == ["abs"]
    for bad in ([("../evil", b"x", 0o644, "")], [("ok", b"x", 0o644, ""), ("../up", None, 0o777, "ok")],
                [("ok", b"x", 0o644, ""), ("link", None, 0o777, "/etc/passwd")]):
        archive = tmp_path / "bad.tar.gz"
        _tar(archive, bad)
        target = tmp_path / "bad-out"
        target.mkdir(exist_ok=True)
        with pytest.raises(OSError, match="nothing was unpacked"):
            setup_models._unpack(archive, target)
        assert not any(target.iterdir())
    (tmp_path / "broken.tar.gz").write_bytes(b"not a tar")
    with pytest.raises(OSError, match="cannot be unpacked"):
        setup_models._unpack(tmp_path / "broken.tar.gz", tmp_path / "bad-out")


def test_the_one_folder_an_archive_lies_in_is_found_from_its_names():
    one = setup_models.one_folder
    assert one([("llama-b1", True), ("llama-b1/llama-server", False), ("llama-b1/lib/x.so", False)]) == "llama-b1"
    assert one([("llama-b1/llama-server", False), ("llama-b1/LICENSE", False)]) == "llama-b1"  # (no folder entry)
    assert one([("llama-server", False), ("LICENSE", False)]) == ""  # (flat, as Windows' ZIPs)
    assert one([("llama-b1/llama-server", False), ("LICENSE", False)]) == ""  # (a file at the top)
    assert one([("a/llama-server", False), ("b/LICENSE", False)]) == "" and one([("llama-b1", False)]) == ""
    for name in ("./llama-server", "/llama-b1/llama-server", "../llama-b1/llama-server"):
        assert one([(name, False)]) == ""
    assert one([]) == ""


def test_an_archive_in_one_folder_is_unpacked_without_it_and_a_name_that_leaves_the_folder_is_refused(tmp_path):
    """llama.cpp's archives for Linux and macOS (its release workflow: ``tar --transform "s,^\\.,llama-<tag>,"
    -C ./build/bin .``) hold every file under ``llama-<tag>/``: unpacked, the files are at the top of the folder, as a
    Windows ZIP's are, a library's link and a hard link with them. A name that leaves the folder once that folder is
    left out is refused before anything is unpacked."""
    archive = tmp_path / "one.tar.gz"
    _tar(archive, [("llama-b1/", None, 0o755, ""), ("llama-b1/llama-server", b"\x7fELF server", 0o755, ""),
                   ("llama-b1/libllama.so.0", b"\x7fELF lib", 0o644, ""),
                   ("llama-b1/libllama.so", None, 0o777, "libllama.so.0"), ("llama-b1/LICENSE", b"lic", 0o644, ""),
                   ("llama-b1/LICENSE-copy", None, 0o644, "hard:llama-b1/LICENSE"), ("llama-b1/sub/", None, 0o755, ""),
                   ("llama-b1/sub/x", b"x", 0o644, "")])
    out = tmp_path / "out"
    out.mkdir()
    setup_models._unpack(archive, out)
    assert sorted(p.name for p in out.iterdir()) == ["LICENSE", "LICENSE-copy", "libllama.so", "libllama.so.0",
                                                     "llama-server", "sub"]
    assert (out / "llama-server").read_bytes() == b"\x7fELF server" and (out / "sub" / "x").read_bytes() == b"x"
    assert (out / "libllama.so").read_bytes() == b"\x7fELF lib" and (out / "LICENSE-copy").read_bytes() == b"lic"
    if os.name == "posix":
        assert os.access(out / "llama-server", os.X_OK) and os.readlink(out / "libllama.so") == "libllama.so.0"
    for bad in ([("llama-b1/", None, 0o755, ""), ("llama-b1/ok", b"x", 0o644, ""),
                 ("llama-b1/../evil", b"x", 0o644, "")],
                [("llama-b1/ok", b"x", 0o644, ""), ("llama-b1/link", None, 0o777, "../../outside")],
                [("llama-b1/ok", b"x", 0o644, ""), ("llama-b1/hard", None, 0o644, "hard:llama-b1/../../outside")],
                [("llama-b1/ok", b"x", 0o644, ""), ("llama-b1/link", None, 0o777, "/etc/passwd")]):
        archive = tmp_path / "bad.tar.gz"
        _tar(archive, bad)
        target = tmp_path / "bad-out"
        target.mkdir(exist_ok=True)
        with pytest.raises(OSError, match="nothing was unpacked"):
            setup_models._unpack(archive, target)
        assert not any(target.iterdir())


# The Linux CUDA build's two archives as the release lays them out (llama.cpp's release workflow and the pinned
# release's asset list, read on 2026-12-08; neither archive downloaded): the build packed from its build/bin folder
# under ``llama-<tag>/`` - the server, the other programs, each of ggml's backends a library of its own
# (libggml-cuda.so among them) and the run path $ORIGIN -, and the CUDA runtime under a folder named after its own
# archive, three plain files (copied without links) to be unpacked beside the binaries. The archives' names are the
# pin's with a made-up release (the pinned release and its CUDA version are named in engine-pin.json alone).
CUDA_RUNTIME = ("libcudart.so.13", "libcublas.so.13", "libcublasLt.so.13")


def _cuda_pair(folder: Path, tag: str = "b1") -> tuple[Path, Path]:
    real = setup_models.read_engine_pin(ROOT / "engine-pin.json")
    pinned = setup_models.pin_for_system(real, "linux-x64")["variants"]["cuda"][0]["file"]
    build = folder / pinned.replace(real["tag"], tag)
    _tar(build, [(f"llama-{tag}/", None, 0o755, ""), (f"llama-{tag}/llama-server", b"\x7fELF server", 0o755, ""),
                 (f"llama-{tag}/llama-cli", b"\x7fELF cli", 0o755, ""),
                 (f"llama-{tag}/rpc-server", b"\x7fELF rpc", 0o755, ""),
                 (f"llama-{tag}/libllama-server-impl.so", b"\x7fELF impl", 0o755, ""),
                 (f"llama-{tag}/libggml-base.so", b"\x7fELF base", 0o644, ""),
                 (f"llama-{tag}/libggml-cpu-haswell.so", b"\x7fELF cpu", 0o644, ""),
                 (f"llama-{tag}/libggml-cuda.so", b"\x7fELF cuda", 0o644, ""),
                 (f"llama-{tag}/LICENSE", b"lic", 0o644, "")])
    runtime = folder / ("cudart-" + build.name)
    top = runtime.name.removesuffix(".tar.gz")
    _tar(runtime, [(f"{top}/", None, 0o755, "")] + [(f"{top}/{name}", b"\x7fELF " + name.encode(), 0o644, "")
                                                    for name in CUDA_RUNTIME])
    return build, runtime


def test_the_cuda_build_and_its_runtime_unpack_into_one_flat_folder_though_their_folders_differ(tmp_path):
    """Each archive's own one folder is left out (`setup_models.one_folder` per archive): the build's ``llama-<tag>/``
    and the runtime's folder of another name both land at the top of the one folder, the three runtime libraries
    beside the server and its CUDA backend, where the backend's run path ($ORIGIN) finds them."""
    build, runtime = _cuda_pair(tmp_path)
    out = tmp_path / "out"
    out.mkdir()
    for archive in (build, runtime):
        setup_models._unpack(archive, out)
    assert sorted(p.name for p in out.iterdir()) == sorted(
        ["LICENSE", "libggml-base.so", "libggml-cpu-haswell.so", "libggml-cuda.so", "libllama-server-impl.so",
         "llama-cli", "llama-server", "rpc-server", *CUDA_RUNTIME])
    assert all((out / name).read_bytes() == b"\x7fELF " + name.encode() for name in CUDA_RUNTIME)
    assert not any(p.is_dir() for p in out.iterdir())


@pytest.mark.skipif(os.name != "posix", reason="POSIX only: programs known by their format")
def test_off_windows_only_the_server_of_the_programs_is_kept(tmp_path):
    libraries = ["libggml-base.so", "libllama.so.0", "libggml-metal.dylib", "libggml-cuda.so", "libggml-vulkan.so",
                 *CUDA_RUNTIME]  # (the GPU builds' backends and the CUDA runtime: libraries, kept)
    for name, data in (("llama-server", b"\x7fELF s"), ("llama-cli", b"\x7fELF c"), ("rpc-server", b"\x7fELF r"),
                       ("LICENSE", b"text"), *((name, b"\x7fELF l") for name in libraries)):
        (tmp_path / name).write_bytes(data)
    (tmp_path / "libggml-metal.dylib").write_bytes(b"\xcf\xfa\xed\xfe")
    assert sorted(setup_models.prune_engine(tmp_path)) == ["llama-cli", "rpc-server"]
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(["LICENSE", "llama-server", *libraries])


@linux_only
def test_a_linux_build_is_installed_from_its_systems_entry(tmp_path, monkeypatch, capsys):
    store = tmp_path / "release"
    store.mkdir()
    name = "llama-b1-bin-ubuntu-x64.tar.gz"
    data = _tar(store / name, [("build/bin/llama-server", b"\x7fELF server", 0o755, ""),
                               ("build/bin/llama-cli", b"\x7fELF cli", 0o755, ""),
                               ("build/bin/libggml.so", b"\x7fELF lib", 0o644, "")])
    real = setup_models.read_engine_pin(ROOT / "engine-pin.json")
    base = "https://example.invalid/releases/download/b1/"
    pin = {**real, "tag": "b1", "base_url": base, "systems": {"linux-x64": {"variants": {"cpu": [_item(name, data)]}}}}
    app = tmp_path / "app"
    app.mkdir()
    (app / setup_models.ENGINE_PIN).write_text(json.dumps(pin), "utf-8")

    class Answer(io.BytesIO):
        status = 200
        headers = {"Content-Length": str(len(data))}

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            self.close()

    monkeypatch.setattr(setup_models, "engine_system", lambda *a, **k: "linux-x64")
    monkeypatch.setattr(setup_models.urllib.request, "urlopen",
                        lambda request, timeout=None: Answer(data) if getattr(request, "full_url", request) == base + name
                        else pytest.fail("another address was asked"))
    from taslation import translator_install as ti

    monkeypatch.setattr(ti, "free_gb", lambda path: 999.0)
    # (a release whose server lies deeper than in one folder is not put in place: with the one folder left out, its
    # server is still not at the top)
    assert setup_models.install_engine("cpu", app) == 1 and "hold no llama-server" in capsys.readouterr().out
    # the release's layout (llama.cpp's release workflow; the pinned ubuntu archive as listed on 2026-12-08): every file
    # in one folder, llama-<tag>/; the server a small launcher whose work is in libllama-server-impl.so, which needs
    # libllama.so.1 and the others, each library a chain of links (libllama.so -> libllama.so.1 -> libllama.so.1.1.0)
    # that the unpacking and the pruning keep whole
    data = _tar(store / name, [("llama-b1/", None, 0o755, ""), ("llama-b1/llama-server", b"\x7fELF server", 0o755, ""),
                               ("llama-b1/libllama-server-impl.so", b"\x7fELF impl", 0o755, ""),
                               ("llama-b1/llama-cli", b"\x7fELF cli", 0o755, ""),
                               ("llama-b1/libllama.so.1.1.0", b"\x7fELF lib", 0o644, ""),
                               ("llama-b1/libllama.so.1", None, 0o777, "libllama.so.1.1.0"),
                               ("llama-b1/libllama.so", None, 0o777, "libllama.so.1"),
                               ("llama-b1/libggml-cpu-haswell.so", b"\x7fELF cpu", 0o644, ""),
                               ("llama-b1/LICENSE", b"lic", 0o644, "")])
    pin["systems"]["linux-x64"]["variants"]["cpu"] = [_item(name, data)]
    (app / setup_models.ENGINE_PIN).write_text(json.dumps(pin), "utf-8")
    Answer.headers = {"Content-Length": str(len(data))}
    assert setup_models.install_engine("cpu", app) == 0
    engine = app / llama_server.ENGINE_FOLDER
    assert sorted(p.name for p in engine.iterdir()) == [
        "LICENSE", "engine-installed.json", "libggml-cpu-haswell.so", "libllama-server-impl.so", "libllama.so",
        "libllama.so.1", "libllama.so.1.1.0", "llama-server"]  # (llama-cli pruned, no library)
    assert os.access(engine / "llama-server", os.X_OK) and llama_server.find_engine(app) == engine / "llama-server"
    assert os.readlink(engine / "libllama.so") == "libllama.so.1"
    assert os.readlink(engine / "libllama.so.1") == "libllama.so.1.1.0"
    assert (engine / "libllama.so").read_bytes() == b"\x7fELF lib"
    assert json.loads((engine / "engine-installed.json").read_text("utf-8"))["files"] == [name]


class _Xattrs:
    """libSystem's ``getxattr`` and ``removexattr`` stood in (`setup_models.unquarantine`): the paths that carry
    macOS's quarantine mark a set, each call written down."""

    def __init__(self, marked=()):
        self.marked = {os.fsencode(p) for p in marked}
        self.calls: list[tuple[str, bytes, bytes, int]] = []

    def getxattr(self, path, name, value, size, position, options):
        self.calls.append(("get", path, name, options))
        return 57 if name == setup_models.QUARANTINE.encode() and path in self.marked else -1

    def removexattr(self, path, name, options):
        self.calls.append(("remove", path, name, options))
        self.marked.discard(path)
        return 0


def test_the_quarantine_mark_is_taken_off_the_marked_files_alone_and_never_through_a_link(tmp_path):
    """`setup_models.unquarantine` asks each file, link and folder in the folder - never the folder itself, nothing
    outside it - for macOS's quarantine mark alone (``com.apple.quarantine``), with XATTR_NOFOLLOW (a link's own, never
    what it points to), takes it off where it is there, and names those; a second run finds none."""
    for name in ("llama-server", "libllama.dylib", "LICENSE", "sub/x"):
        (tmp_path / "new" / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "new" / name).write_bytes(b"x")
    folder = tmp_path / "new"
    lib = _Xattrs([folder / "llama-server", folder / "libllama.dylib", tmp_path / "outside"])
    assert setup_models.unquarantine(folder, lib) == ["libllama.dylib", "llama-server"]
    assert lib.marked == {os.fsencode(tmp_path / "outside")}
    asked = sorted(path for kind, path, _name, _options in lib.calls if kind == "get")
    assert asked == sorted(os.fsencode(p) for p in folder.rglob("*"))  # (the folder's own entries, each once)
    assert {(name, options) for _kind, _path, name, options in lib.calls} == {(b"com.apple.quarantine", 1)}
    lib.calls.clear()
    assert setup_models.unquarantine(folder, lib) == [] and not [c for c in lib.calls if c[0] == "remove"]


@pytest.mark.skipif(os.name != "posix", reason="POSIX only: the macOS build's programs known by their format")
def test_the_macos_build_is_installed_and_its_files_lose_the_quarantine_mark_they_carry(tmp_path, monkeypatch,
                                                                                         capsys):
    """(install.sh on a Mac) The pin's macos-arm64 archive in the release's layout (one folder, the server, the other
    programs, the Metal build's libraries) installed from its ``systems`` entry: where its unpacked files carry macOS's
    quarantine mark - as where the Python that downloads and unpacks them runs inside a program that asks for the mark
    -, it is taken off them after the archive was checked against the pin, and the run says so; the pin file beside the
    engine folder is never asked. Off macOS no file is asked at all. libSystem's functions stand in (`_Xattrs`); the
    real ones are asked on macOS by `test_a_real_quarantine_mark_is_taken_off_on_macos`."""
    store = tmp_path / "release"
    store.mkdir()
    real = setup_models.read_engine_pin(ROOT / "engine-pin.json")
    name = setup_models.pin_for_system(real, "macos-arm64")["variants"]["cpu"][0]["file"].replace(real["tag"], "b1")
    macho = b"\xcf\xfa\xed\xfe"
    data = _tar(store / name, [("llama-b1/", None, 0o755, ""), ("llama-b1/llama-server", macho + b" server", 0o755, ""),
                               ("llama-b1/llama-cli", macho + b" cli", 0o755, ""),
                               ("llama-b1/libllama.dylib", macho + b" lib", 0o644, ""),
                               ("llama-b1/libggml-metal.dylib", macho + b" metal", 0o644, ""),
                               ("llama-b1/LICENSE", b"lic", 0o644, "")])
    base = "https://example.invalid/releases/download/b1/"
    pin = {**real, "tag": "b1", "base_url": base,
           "systems": {"macos-arm64": {"variants": {"cpu": [_item(name, data)]}}}}

    class Answer(io.BytesIO):
        status = 200
        headers = {"Content-Length": str(len(data))}

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            self.close()

    def urlopen(request, timeout=None):
        assert getattr(request, "full_url", request) == base + name, "another address was asked"
        return Answer(data)

    monkeypatch.setattr(setup_models, "engine_system", lambda *a, **k: "macos-arm64")
    monkeypatch.setattr(setup_models.urllib.request, "urlopen", urlopen)
    from taslation import translator_install as ti

    monkeypatch.setattr(ti, "free_gb", lambda path: 999.0)

    class Marked(_Xattrs):  # (every file of the release carries the mark as it is unpacked; nothing else)
        def getxattr(self, path, name, value, size, position, options):
            self.calls.append(("get", path, name, options))
            gone = {p for kind, p, *_ in self.calls if kind == "remove"}
            return 57 if os.path.basename(os.path.dirname(path)) == setup_models.ENGINE_NEW.encode() \
                and path not in gone else -1

    for on_macos, said in ((False, False), (True, True)):
        app = tmp_path / f"app-{on_macos}"
        app.mkdir()
        (app / setup_models.ENGINE_PIN).write_text(json.dumps(pin), "utf-8")
        lib = Marked()
        monkeypatch.setattr(setup_models, "ON_MACOS", on_macos)
        monkeypatch.setattr(setup_models, "_xattr_lib", lambda: lib)
        assert setup_models.install_engine("cpu", app) == 0
        engine = app / llama_server.ENGINE_FOLDER
        assert sorted(p.name for p in engine.iterdir()) == ["LICENSE", "engine-installed.json",
                                                            "libggml-metal.dylib", "libllama.dylib", "llama-server"]
        out = capsys.readouterr().out
        removed = sorted(os.path.basename(p).decode() for kind, p, *_ in lib.calls if kind == "remove")
        if said:
            assert removed == ["LICENSE", "libggml-metal.dylib", "libllama.dylib", "llama-server"]
            assert ("The quarantine mark taken off 4 of the release's files: LICENSE, libggml-metal.dylib, "
                    "libllama.dylib, llama-server") in out
            assert not [p for _kind, p, *_ in lib.calls if setup_models.ENGINE_PIN.encode() in p]
        else:
            assert lib.calls == [] and "quarantine" not in out


@pytest.mark.skipif(sys.platform != "darwin" or not shutil.which("xattr"), reason="macOS's extended attributes")
def test_a_real_quarantine_mark_is_taken_off_on_macos(tmp_path):
    """On macOS, libSystem's own functions (`setup_models._xattr_lib`): a quarantine mark written with ``xattr -w`` is
    taken off by `setup_models.unquarantine`, and another attribute of the same file is left as it was."""
    exe = tmp_path / "engine" / "llama-server"
    exe.parent.mkdir()
    exe.write_bytes(b"\xcf\xfa\xed\xfe")
    (tmp_path / "engine" / "LICENSE").write_bytes(b"lic")
    for attribute, value in ((setup_models.QUARANTINE, "0081;676f2a00;TASlation test;"), ("org.example.kept", "1")):
        subprocess.run(["xattr", "-w", attribute, value, str(exe)], check=True, timeout=60)
    assert setup_models.unquarantine(exe.parent) == ["llama-server"]
    listed = subprocess.run(["xattr", str(exe)], capture_output=True, text=True, timeout=60).stdout.split()
    assert setup_models.QUARANTINE not in listed and "org.example.kept" in listed  # (macOS may add its own others)
    assert setup_models.unquarantine(exe.parent) == []


@linux_only
def test_linux_s_cuda_build_with_its_runtime_and_its_vulkan_build_are_installed_and_known(tmp_path, monkeypatch,
                                                                                          capsys):
    """The CUDA build's two archives in the release's layouts (`_cuda_pair`) installed as one engine: the runtime's
    three libraries beside the server and libggml-cuda.so, the programs but the server pruned, the program known as
    the CUDA build of CUDA 13 (`llama_server.engine_kind`, `backend_cuda`), its environment the engine folder first on
    LD_LIBRARY_PATH and no backend variable (the backend lies beside the program, where llama.cpp finds it); it serves
    where the CPU build is wanted, not where the Vulkan build is, which replaces it - libggml-vulkan.so beside the
    server, the Vulkan build's kind. Nothing is fetched: the release is a stand-in, served by its names."""
    store = tmp_path / "release"
    store.mkdir()
    build, runtime = _cuda_pair(store)
    vulkan = store / "llama-b1-bin-ubuntu-vulkan-x64.tar.gz"
    _tar(vulkan, [("llama-b1/", None, 0o755, ""), ("llama-b1/llama-server", b"\x7fELF server", 0o755, ""),
                  ("llama-b1/llama-cli", b"\x7fELF cli", 0o755, ""),
                  ("llama-b1/libllama-server-impl.so", b"\x7fELF impl", 0o755, ""),
                  ("llama-b1/libggml-base.so", b"\x7fELF base", 0o644, ""),
                  ("llama-b1/libggml-vulkan.so", b"\x7fELF vulkan", 0o644, ""),
                  ("llama-b1/LICENSE", b"lic", 0o644, "")])
    files = {p.name: p.read_bytes() for p in (build, runtime, vulkan)}
    real = setup_models.read_engine_pin(ROOT / "engine-pin.json")
    base = "https://example.invalid/releases/download/b1/"
    variants = {"cpu": [_item("llama-b1-bin-ubuntu-x64.tar.gz", b"never asked")],
                "cuda": [_item(build.name, files[build.name]), _item(runtime.name, files[runtime.name])],
                "vulkan": [_item(vulkan.name, files[vulkan.name])]}
    app = tmp_path / "app"
    app.mkdir()
    (app / setup_models.ENGINE_PIN).write_text(json.dumps(
        {**real, "tag": "b1", "base_url": base, "systems": {"linux-x64": {"variants": variants}}}), "utf-8")
    asked: list[str] = []

    class Answer(io.BytesIO):
        status = 200

        def __init__(self, data: bytes):
            super().__init__(data)
            self.headers = {"Content-Length": str(len(data))}

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            self.close()

    def urlopen(request, timeout=None):
        name = getattr(request, "full_url", request).removeprefix(base)
        asked.append(name)
        return Answer(files[name]) if name in files else pytest.fail(f"another address was asked: {name}")

    monkeypatch.setattr(setup_models, "engine_system", lambda *a, **k: "linux-x64")
    monkeypatch.setattr(setup_models.urllib.request, "urlopen", urlopen)
    from taslation import translator_install as ti

    monkeypatch.setattr(ti, "free_gb", lambda path: 999.0)
    assert setup_models.install_engine("cuda", app) == 0, capsys.readouterr().out
    assert asked == [build.name, runtime.name]
    engine = app / llama_server.ENGINE_FOLDER
    assert sorted(p.name for p in engine.iterdir()) == sorted(
        ["LICENSE", "engine-installed.json", "libggml-base.so", "libggml-cpu-haswell.so", "libggml-cuda.so",
         "libllama-server-impl.so", "llama-server", *CUDA_RUNTIME])  # (llama-cli and rpc-server pruned)
    exe = llama_server.find_engine(app)
    assert exe == engine / "llama-server" and os.access(exe, os.X_OK)
    assert llama_server.engine_kind(exe) == llama_server.KIND_CUDA
    assert llama_server.find_backend(exe) == engine / "libggml-cuda.so"
    assert llama_server.backend_cuda(llama_server.find_backend(exe)) == "13"
    stamp = json.loads((engine / "engine-installed.json").read_text("utf-8"))
    assert (stamp["variant"], stamp["files"]) == ("cuda", [build.name, runtime.name])
    env = llama_server.child_env(exe, True, {"PATH": "/usr/bin", "LD_LIBRARY_PATH": "/opt/x"}, platform="linux")
    assert env["LD_LIBRARY_PATH"].split(":")[0] == str(engine) and llama_server.BACKEND_VAR not in env
    capsys.readouterr()
    assert setup_models.install_engine("cpu", app) == 0  # (the CUDA build runs on the processor too: kept)
    assert "already installed; it runs on the processor too" in capsys.readouterr().out and len(asked) == 2
    assert setup_models.install_engine("vulkan", app) == 0  # (never where the Vulkan build is wanted: replaced)
    assert asked[2:] == [vulkan.name]
    assert sorted(p.name for p in engine.iterdir()) == sorted(
        ["LICENSE", "engine-installed.json", "libggml-base.so", "libggml-vulkan.so", "libllama-server-impl.so",
         "llama-server"])
    assert llama_server.engine_kind(llama_server.find_engine(app)) == llama_server.KIND_VULKAN
    assert not (app / setup_models.ENGINE_DOWNLOADS).exists() and not (app / setup_models.ENGINE_OLD).exists()


# ---- the real release, installed by the Linux workflow
# The engine folder the Linux workflow's headless leg installed with ``setup_models.py --engine <variant>`` from the
# pin's ``systems`` entry - the real download, checked as the installer checks it (.github/workflows/linux-core.yml:
# its CPU build as install.sh installs it into a clean copy of the repository, its Vulkan build with --app-dir into an
# app folder of its own); named nowhere else, so this test runs there alone.
INSTALLED_ENGINE = "TASLATION_TEST_ENGINE_DIR"
KINDS = {"cpu": "", "cuda": llama_server.KIND_CUDA, "vulkan": llama_server.KIND_VULKAN}
# a device the translation program lists (``--list-devices``), as on GitHub's macOS runner:
# "MTL0: Apple Paravirtual device (4778 MiB, 4778 MiB free)"
LISTED_DEVICE = re.compile(r"^\s*(MTL\d+):\s*(.+?)\s*\((\d+) MiB, (\d+) MiB free\)", re.M)


def _kind_of(variant: str) -> str:
    """The GPU kind (`llama_server.engine_kind`) of the program of the pin's *variant* here: on macOS its "cpu" is the
    one build for Apple silicon, which carries Metal (libggml-metal.dylib beside the server)."""
    return llama_server.KIND_METAL if sys.platform == "darwin" and variant == "cpu" else KINDS[variant]


MACOS_SYSTEM_LIBRARIES = ("/usr/lib/", "/System/Library/")  # (macOS's own, in its shared cache)


def _links_found_on_macos(exe: Path, folder: Path, env: dict[str, str]) -> None:
    """(macOS) Every library the server and the libraries beside it name (``otool -L``) is the system's own or one of
    the folder's, named by @rpath, @loader_path or @executable_path - never a path of the machine the build was made on
    -; the server's run paths (``otool -l``'s LC_RPATH, which its libraries' @rpath names are looked up by too) lead to
    its own folder where it names a library by @rpath; and the server's environment adds no variable of the dynamic
    loader (DYLD_*: macOS drops them for protected programs, and TASlation sets none - `llama_server.child_env`)."""
    assert sorted(k for k in env if k.startswith("DYLD_")) == sorted(k for k in os.environ if k.startswith("DYLD_"))
    for path in [exe, *sorted(folder.glob("*.dylib"))]:
        if path.is_symlink():
            continue
        seen = subprocess.run(["otool", "-L", str(path)], capture_output=True, text=True, timeout=60)
        assert seen.returncode == 0, seen.stderr
        named = [line.strip().split(" (compatibility")[0] for line in seen.stdout.splitlines()[1:] if line.strip()]
        loads = subprocess.run(["otool", "-l", str(path)], capture_output=True, text=True, timeout=60).stdout
        rpaths = re.findall(r"cmd LC_RPATH\s+cmdsize \d+\s+path (\S+)", loads)
        print(f"{path.name}: run paths {rpaths}; libraries {named}")
        for lib in named:
            if lib.startswith(MACOS_SYSTEM_LIBRARIES):
                continue
            assert lib.startswith(("@rpath/", "@loader_path/", "@executable_path/")), f"{path.name} names {lib}"
            assert (folder / lib.split("/", 1)[1]).exists(), f"{path.name} names {lib}, which is not in the folder"
            if lib.startswith("@rpath/") and path == exe:
                assert any(r.rstrip("/") in ("@loader_path", "@executable_path", "@loader_path/.",
                                             "@executable_path/.") for r in rpaths), f"{path.name}: {rpaths}"


@pytest.mark.skipif(not os.environ.get(INSTALLED_ENGINE),
                    reason="no translation program installed for this test (the Linux and macOS workflows install "
                           "the pin's)")
def test_the_engine_installed_from_the_pin_starts_as_taslation_starts_it():
    """The pinned release as setup_models.py installed it, in the variant its stamp names: the stamp names the pin's
    tag and that variant's files, the server is the one program left, the program is of the variant's kind
    (`llama_server.engine_kind`: libggml-vulkan.so beside the Vulkan build's server, libggml-metal.dylib beside the
    macOS build's: `_kind_of`), each link of its libraries (libllama.so -> libllama.so.1 -> libllama.so.1.1.0, ...)
    still leads to a file of the folder, every library the server and its own libraries need is found (``ldd``, in
    the environment TASlation gives the server: `llama_server.child_env` - the Vulkan build's needs the system's Vulkan
    loader, libvulkan.so.1; on macOS ``otool``'s names and run paths instead: `_links_found_on_macos`), and
    ``llama-server --version``, started in that environment from its folder, ends with 0. No model: nothing is
    loaded, nothing served."""
    folder = Path(os.environ[INSTALLED_ENGINE]).resolve()
    exe = llama_server.find_engine(folder.parent)
    assert exe == folder / llama_server.EXE_NAME
    pin = setup_models.pin_for_system(setup_models.read_engine_pin(ROOT / setup_models.ENGINE_PIN))
    stamp = setup_models.engine_stamp(folder) or {}
    variant = stamp.get("variant")
    assert stamp.get("tag") == pin["tag"] and variant in pin["variants"]
    assert stamp.get("files") == [item["file"] for item in pin["variants"][variant]]
    assert llama_server.engine_kind(exe) == _kind_of(variant)
    programs = sorted(p.name for p in folder.rglob("*") if p.is_file() and setup_models._a_program(p))
    assert programs == [llama_server.EXE_NAME]  # (the release's other tools pruned)
    links = [p for p in folder.rglob("*") if p.is_symlink()]
    if sys.platform.startswith("linux"):
        assert links, "no link among the release's libraries: the unpacking lost them"
    for link in links:
        target = link.resolve()
        assert target.is_file() and target.is_relative_to(folder), f"{link.name} -> {os.readlink(link)}"
    env = llama_server.child_env(exe, variant != "cpu")
    if sys.platform == "darwin":
        _links_found_on_macos(exe, folder, env)
    elif shutil.which("ldd"):
        for path in [exe, *sorted(folder.glob("lib*.so"))]:
            seen = subprocess.run(["ldd", str(path)], env=env, capture_output=True, text=True, timeout=60)
            lacking = [line.strip() for line in seen.stdout.splitlines() if "not found" in line]
            assert not lacking, f"{path.name}: {lacking}"
    done = subprocess.run([str(exe), "--version"], env=env, cwd=exe.parent, capture_output=True, text=True,
                          timeout=120)
    said = (done.stdout + done.stderr).strip()
    assert done.returncode == 0, said
    assert not llama_server.LIBRARY_MISSING.search(said)
    print(said)


METAL_READ = ("import json; from taslation.osys import macos; g = macos.metal_gpu(); "
              "print(json.dumps(None if g is None else [g.name, g.working_set, g.unified]))")


@pytest.mark.skipif(not os.environ.get(INSTALLED_ENGINE) or sys.platform != "darwin",
                    reason="macOS only, with the pin's translation program installed (the macOS workflow)")
def test_the_engine_installed_from_the_pin_lists_metal_s_device_as_taslation_counts_it(capsys):
    """The pin's build for Apple silicon is the Metal build (`llama_server.KIND_METAL`), and the GPU device it lists -
    ``llama-server --list-devices``, started as TASlation starts it on the GPU (`llama_server.child_env`) from its
    folder: Metal's backend made, no model - is the one Metal says is the default device (`osys.macos.metal_gpu`, read
    in a Python of its own), its memory Metal's working set to the MiB, the figure `applegpu` counts for the one
    judgement. What it lists is said in the run's log. A start without a model is all this run can do: no translation
    model is downloaded for it (the workflow has none), so nothing is translated on Metal here, and the runner's
    virtual GPU would be no measure of a real Mac's anyway."""
    folder = Path(os.environ[INSTALLED_ENGINE]).resolve()
    exe = llama_server.find_engine(folder.parent)
    assert exe is not None and llama_server.engine_kind(exe) == llama_server.KIND_METAL
    assert llama_server.default_kv_cache(True, llama_server.engine_kind(exe)) == "q8_0"
    done = subprocess.run([str(exe), "--list-devices"], env=llama_server.child_env(exe, True), cwd=exe.parent,
                          capture_output=True, text=True, timeout=300)
    said = (done.stdout + done.stderr).strip()
    listed = LISTED_DEVICE.findall(said)
    child = subprocess.run([sys.executable, "-c", METAL_READ], cwd=ROOT, capture_output=True, text=True, timeout=120)
    lines = child.stdout.strip().splitlines()
    metal = json.loads(lines[-1]) if child.returncode == 0 and lines else None
    with capsys.disabled():  # (on the run's own output, at a line's start: the runner takes it for a notice)
        print(f"\n::notice title=Metal's device as the translation program lists it::{listed or 'none'}; Metal's "
              f"default device read in Python: {metal} (exit codes {done.returncode}, {child.returncode})", flush=True)
    assert done.returncode == 0 and listed, said[-3000:]
    assert child.returncode == 0 and metal is not None, child.stderr[-3000:]
    name, total = listed[0][1], int(listed[0][2])
    assert name == metal[0] and abs(total - metal[1] // (1024 * 1024)) <= 1, (listed, metal)


# ------------------------------------------------------------------ the installer of Linux and macOS, install.sh
# (EXPERIMENTAL; run whole on a clean copy, without the models, by the Linux workflow's headless leg and by the macOS
# workflow; here: what it is made of, and on a POSIX system its refusals on a Mac, with stand-ins for the Mac)
INSTALL_SH = ROOT / "install.sh"


def _install_sh_code() -> list[str]:
    """install.sh's lines without its comments (a ``#`` that begins a line, or follows a blank outside quotes)."""
    lines = []
    for line in INSTALL_SH.read_text("utf-8").splitlines():
        if line.lstrip().startswith("#"):
            continue
        lines.append(re.sub(r"\s#\s.*$", "", line) if line.count('"') % 2 == 0 else line)
    return lines


def test_install_sh_is_bash_in_lf_says_it_is_experimental_and_never_runs_sudo():
    """install.sh is a bash script with LF line ends (.gitattributes keeps them so in every checkout and ZIP: bash
    reads a carriage return as part of the line), says that it is experimental, and runs no sudo itself: every sudo in
    it is a command printed for the person (in a quoted text or a ${...:+...}), never one at a command's place."""
    raw = INSTALL_SH.read_bytes()
    assert raw.startswith(b"#!/usr/bin/env bash\n") and b"\r" not in raw
    assert "*.sh text eol=lf" in (ROOT / ".gitattributes").read_text("ascii").splitlines()
    assert "EXPERIMENTAL" in raw.decode("utf-8").split("\nset ", 1)[0]
    code = _install_sh_code()
    at_command = re.compile(r"(?:^|[;&|(`]|\bthen|\bdo|\belse)\s*(?:exec\s+|command\s+|env\s+)?sudo\b")
    assert not [line for line in code if at_command.search(line.strip())]
    assert any("sudo apt-get install" in line for line in code)  # (printed: the distribution's command)
    assert not [line for line in code if re.search(r"\b(?:apt-get|dnf|pacman)\s+(?:-\S+\s+)*install\b", line)
                and "sudo " not in line]


def test_install_sh_chooses_the_builds_as_install_ps1_does():
    """install.sh's choice of the translation program's build is install.ps1's (`Select-EngineVariant`): the CUDA build
    where nvidia-smi answers (on x86-64: the one system the pin has it for), else the Vulkan build for a GPU of a maker
    whose PCI vendor is not one of install.ps1's ``$NotVulkanVendors`` (the same list), else the CPU build - each a
    variant the pin has for the system install.sh picks it on; and PyTorch's CUDA builds are install.ps1's
    (``$TorchCudaBuilds``: the same index names from the same compute capability)."""
    text = INSTALL_SH.read_text("utf-8")
    ps1 = (ROOT / "install.ps1").read_text("utf-8-sig")
    windows = re.search(r"^\$NotVulkanVendors = @\(([^)]*)\)", ps1, re.M)
    linux = re.search(r'^NOT_VULKAN_VENDORS=" ([0-9A-F ]+) "$', text, re.M)
    assert windows and linux
    assert linux.group(1).split() == re.findall(r"'([0-9A-F]{4})'", windows.group(1))
    chosen = set(re.findall(r"^\s*ENGINE=(\w+)\s*$", text, re.M))
    assert chosen == {"cpu", "cuda", "vulkan"} and chosen <= set(setup_models.ENGINE_VARIANTS)
    systems = setup_models.read_engine_pin(ROOT / setup_models.ENGINE_PIN)["systems"]
    assert set(systems["linux-x64"]["variants"]) == {"cpu", "cuda", "vulkan"}
    assert set(systems["linux-arm64"]["variants"]) == {"cpu", "vulkan"}  # (install.sh: CUDA's build on x64 alone)
    assert re.search(r'if \[ "\$ARCH" = x64 \]; then\s+ENGINE=cuda', text)
    builds = re.findall(r"Index = '[^']*/(cu\d+)'; FromCompute = \[version\]'([\d.]+)'", ps1)
    assert [build for build, _ in builds] == ["cu126", "cu130"]
    assert "build=cu126" in text and 'version_ge "$NV_CC" 5.0' in text and builds[0][1] == "5.0"
    assert 'version_ge "$NV_CC" 10.0; then build=cu130' in text and builds[1][1] == "10.0"
    runs = re.findall(r'^\s*setup "[^"]+" (--[^\n]*)$', text, re.M)
    assert len(runs) == 3  # (the models and fonts, the translation program, the translation model)
    options = setup_models.main.__code__.co_consts  # (each option it gives setup_models.py is one main() defines)
    for option in {option for run in runs for option in re.findall(r"--[\w-]+", run)}:
        assert option in options, option


@POSIX_BASH
def test_install_sh_parses_and_answers_help_without_looking_at_the_system(tmp_path):
    """``bash -n`` finds no fault in install.sh, and --help prints its use and ends with 0 before any check of the
    system (an unknown option: the use on stderr, exit 2) - nothing installed, nothing asked."""
    assert subprocess.run(["bash", "-n", str(INSTALL_SH)], capture_output=True, text=True, timeout=60).returncode == 0
    done = subprocess.run(["bash", str(INSTALL_SH), "--help"], capture_output=True, text=True, timeout=60,
                          cwd=tmp_path, stdin=subprocess.DEVNULL)
    assert done.returncode == 0 and done.stdout.startswith("Usage: ./install.sh") and "--no-models" in done.stdout
    assert "This computer" not in done.stdout
    done = subprocess.run(["bash", str(INSTALL_SH), "--no-such-option"], capture_output=True, text=True, timeout=60,
                          cwd=tmp_path, stdin=subprocess.DEVNULL)
    assert done.returncode == 2 and done.stderr.startswith("Usage:")


# what install.sh may print for a person and never run itself: the system's settings opened (``open
# x-apple.systempreferences:...``), a permission reset or asked for (tccutil, osascript), Gatekeeper's policy changed
# (spctl), a Homebrew command, sudo, a quarantine mark taken off by hand (xattr: the program's own install does that,
# to the release's files alone - `setup_models.unquarantine`)
NEVER_RUN_ON_A_MAC = ("open", "tccutil", "osascript", "spctl", "brew", "sudo", "xattr")


def test_install_sh_on_a_mac_runs_nothing_of_the_system_s_and_says_where_the_permissions_are_given():
    """On macOS install.sh asks the Mac only what it is (``sysctl``, ``uname``, ``sw_vers``) and its Python, and runs
    none of `NEVER_RUN_ON_A_MAC` at a command's place; its last words (`macos_after`) name both permissions as System
    Settings names them on macOS 14 and 15, the place in Privacy & Security, that a permission counts from the
    terminal's next start, that ``taslation doctor`` names what lacks, how the window is started, and how everything is
    removed again (the folder, the state folder, the Keychain's item of `keystore.KEYCHAIN_SERVICE`, the permissions'
    entries); its floor is `MACOS_FLOOR`, 14, and its Python is never macOS's own /usr/bin/python3."""
    code = _install_sh_code()
    at_command = re.compile(r"(?:^|[;&|(`]|\bthen|\bdo|\belse)\s*(?:exec\s+|command\s+|env\s+)?(%s)\b(?!\()"
                            % "|".join(NEVER_RUN_ON_A_MAC))  # (a Python's open(...) in its code is no command)
    assert not [line for line in code if at_command.search(line.strip())]
    text = INSTALL_SH.read_text("utf-8")
    assert re.search(r"^MACOS_FLOOR=14$", text, re.M)
    after = re.search(r"^macos_after\(\) \{\n(.*?)\n\}$", text, re.S | re.M).group(1)
    for words in ('"Screen & System Audio Recording"', 'pane="Screen Recording"', "Privacy & Security > $pane",
                  "Privacy & Security > Accessibility", "quit $app and open it again", "`taslation doctor` names",
                  '\\"$VENV/bin/taslation\\" gui', "$ROOT", "${TASLATION_STATE_DIR:-$HOME/.taslation}",
                  f'security delete-generic-password -s \\"{keystore.KEYCHAIN_SERVICE}\\"', "click -",
                  "Apple_Terminal) app=Terminal", "By double-click: TASlation.command in this folder",
                  '"${LAUNCHER_MARKED:-0}" = 1', "keep it open while you use TASlation"):
        assert words in after, words
    assert "is not made yet" not in after  # (the start by double-click is TASlation.command)
    assert "[ \"$path\" != /usr/bin/python3 ]" in text and "/usr/bin/python3 is not used" in text


def _mac_stand_ins(tmp_path: Path, *, arm64: bool = True, machine: str = "arm64", version: str = "14.6.1",
                   pythons: dict[str, tuple[tuple[int, int], str]] | None = None) -> dict[str, str]:
    """A copy of install.sh in a folder of its own (with stand-ins of the files it looks for beside it: it never gets
    as far as to use them) and an environment whose PATH holds stand-ins of what it asks a Mac - ``uname``,
    ``sysctl`` (Apple silicon or not), ``sw_vers`` (*version*), ``id`` (not root), ``dirname`` - and of *pythons* (a
    name: the version and processor it says it has; the test's own Python stands behind it), and of every command of
    `NEVER_RUN_ON_A_MAC`, which write down that they were run. Nothing of the system's is on that PATH: no Python of
    the machine's is found by name."""
    folder = tmp_path / "taslation"
    folder.mkdir()
    shutil.copy(INSTALL_SH, folder / "install.sh")
    for name in ("setup_models.py", "pyproject.toml"):
        (folder / name).write_text("# (a stand-in: install.sh stops before it is used)\n", "utf-8")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    ran = tmp_path / "ran.txt"

    def stand_in(name: str, body: str, shell: str = "/bin/sh") -> None:
        (bin_dir / name).write_text(f"#!{shell}\n{body}\n", "utf-8")
        (bin_dir / name).chmod(0o755)

    stand_in("uname", f'case "$1" in -m) echo {machine} ;; *) echo Darwin ;; esac')
    stand_in("sysctl", 'case "$2" in hw.optional.arm64) %s ;; *) echo "Apple M-stand-in" ;; esac'
             % ("echo 1" if arm64 else "exit 1"))
    stand_in("sw_vers", f"echo {version}")
    stand_in("id", "echo 501")
    for name in NEVER_RUN_ON_A_MAC:
        stand_in(name, f'echo "{name} $*" >> "{ran}"; exit 1')
    stand_in("dirname", 'case "$1" in */*) echo "${1%/*}" ;; *) echo . ;; esac')
    for name, ((major, minor), processor) in (pythons or {}).items():
        stand_in(name, "\n".join((
            "import platform, sys",
            f"sys.version_info = ({major}, {minor}, 0, 'final', 0)",
            "sys.platform = 'darwin'",
            f"platform.machine = lambda: {processor!r}",
            "code = sys.argv[2]",
            "sys.argv = ['-c', *sys.argv[3:]]",
            "exec(compile(code, '<string>', 'exec'), {'__name__': '__main__'})")), shell=sys.executable)
    env = {"PATH": str(bin_dir), "HOME": str(tmp_path / "home"), "LANG": "C", "TERM_PROGRAM": "Apple_Terminal"}
    return env


def _run_install_sh(tmp_path: Path, env: dict[str, str]) -> subprocess.CompletedProcess:
    """The copy of install.sh `_mac_stand_ins` made, run by macOS's own bash where there is one (3.2), with no console
    to answer from (and from a folder that is not TASlation's: were its own folder not found, it would stop at once);
    nothing was made in its folder, and nothing of `NEVER_RUN_ON_A_MAC` was run."""
    bash = "/bin/bash" if Path("/bin/bash").exists() else shutil.which("bash")
    done = subprocess.run([bash, str(tmp_path / "taslation" / "install.sh"), "--no-models"], env=env, cwd=tmp_path,
                          capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
    assert sorted(p.name for p in (tmp_path / "taslation").iterdir()) == ["install.sh", "pyproject.toml",
                                                                         "setup_models.py"]
    assert not (tmp_path / "ran.txt").exists(), (tmp_path / "ran.txt").read_text("utf-8")
    return done


def _no_python_line() -> str:
    """install.sh's one line on a Mac where no usable Python is found, as `stop` joins its parts (each a "..." of the
    call, joined by one space)."""
    text = INSTALL_SH.read_text("utf-8")
    call = re.search(r'\[ -n "\$PYBIN" \] \|\| stop ((?:"[^"\\]*(?:\\.[^"\\]*)*"\s*\\?\s*)+)', text).group(1)
    parts = re.findall(r'"((?:[^"\\]|\\.)*)"', call)
    return " ".join(part.replace('\\"', '"') for part in parts)


def test_install_sh_on_a_mac_without_python_recommends_python_org_first_and_homebrew_second():
    """Where no usable Python is found on a Mac, the one line recommends python.org's installer first (it brings
    tkinter), with its one step for HTTPS ("Install Certificates.command", which install.sh checks), and names Homebrew
    second, for who uses it already, with the caution that a later brew upgrade can replace that Python and install.sh
    then has to be run again; it installs nothing itself and accepts either (the owner's order, 2026-12)."""
    line = _no_python_line()
    assert line.startswith("TASlation needs Python 3.11 or newer for Apple silicon (3.13 is the one it is tested "
                           "with), and none was found here (macOS's own /usr/bin/python3 is not used: it is 3.9).")
    order = ["Recommended: python.org's installer for macOS (https://www.python.org/downloads/macos/)",
             "which brings tkinter", 'double-click "Install Certificates.command" in /Applications/Python 3.13 once',
             "If you already use Homebrew: brew install python@3.13 python-tk@3.13",
             "a later brew upgrade can replace that Python, and install.sh then has to be run again",
             "Once one is installed, run install.sh again (PYTHON=/path/to/python3 ./install.sh names one)."]
    places = [line.find(words) for words in order]
    assert -1 not in places and places == sorted(places), (places, line)
    # (the one step after python.org's installer is the one install.sh checks next, and names where it lacks)
    assert '|| name="double-click \\"Install Certificates.command\\" in /Applications/Python $PYVER"' in (
        INSTALL_SH.read_text("utf-8"))


MAC_PLACES = ("/opt/homebrew/bin/python3.13", "/opt/homebrew/bin/python3.12", "/opt/homebrew/bin/python3.11",
              "/Library/Frameworks/Python.framework/Versions/3.13/bin/python3.13",
              "/Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12",
              "/Library/Frameworks/Python.framework/Versions/3.11/bin/python3.11")


@POSIX_BASH
@pytest.mark.parametrize("case, said", [
    ("intel", "Intel Macs are no longer supported: TASlation runs on Macs with Apple silicon only."),
    ("rosetta", "This terminal runs as a program for Intel processors (under Rosetta 2)"),
    ("old", "TASlation needs macOS 14 (Sonoma) or newer: this Mac has macOS 13.6.7"),
    ("python 3.10", "PYTHON names {python}, which TASlation cannot use: it is Python 3.10, older than 3.11."),
    ("intel python", "PYTHON names {python}, which TASlation cannot use: it runs as a program for Intel processors."),
    ("no certificates", "This Python has no certificates for HTTPS, so nothing could be downloaded"),
    ("no python", "TASlation needs Python 3.11 or newer for Apple silicon (3.13 is the one it is tested with), and "
                  "none was found here"),
])
def test_install_sh_refuses_on_a_mac_in_one_line_before_it_installs_anything(tmp_path, case, said):
    """install.sh on a Mac it cannot install on stops with one line that says why and what to do, before anything is
    made in its folder and without running any command of `NEVER_RUN_ON_A_MAC` (a Homebrew command is named, never
    run): an Intel Mac, a terminal under Rosetta 2, macOS 13, a Python older than 3.11 or one that runs as an Intel
    program (``PYTHON``), a Python without certificates for HTTPS, no Python at all - macOS's /usr/bin/python3 never
    tried. The Mac and its Pythons are stand-ins (`_mac_stand_ins`)."""
    python = str(tmp_path / "bin" / "python3.13")
    kinds = {"intel": dict(arm64=False), "rosetta": dict(machine="x86_64"), "old": dict(version="13.6.7"),
             "python 3.10": dict(pythons={"python3.13": ((3, 10), "arm64")}),
             "intel python": dict(pythons={"python3.13": ((3, 13), "x86_64")}),
             "no certificates": dict(pythons={"python3.13": ((3, 13), "arm64")}), "no python": {}}
    env = _mac_stand_ins(tmp_path, **kinds[case])
    if case in ("python 3.10", "intel python"):
        env["PYTHON"] = python
    if case == "no certificates":
        env.update(SSL_CERT_FILE=str(tmp_path / "none.pem"), SSL_CERT_DIR=str(tmp_path / "none"))
    if case == "no python" and any(Path(p).exists() for p in MAC_PLACES):
        pytest.skip("a Python of python.org's or Homebrew's is installed here, where install.sh looks for one")
    done = _run_install_sh(tmp_path, env)
    assert done.returncode == 1, done.stdout + done.stderr
    assert done.stdout.startswith("TASlation for macOS - installer (EXPERIMENTAL") and "== This computer" in done.stdout
    lines = [line for line in done.stderr.splitlines() if line]
    assert len(lines) == 1 and lines[0].startswith(said.format(python=python)), done.stderr
    if case == "no python":  # (python.org's installer first, Homebrew second: `test_..._python_org_first`)
        assert lines[0] == _no_python_line(), lines[0]
    if case == "no certificates":
        assert "== The program files" not in done.stdout


@POSIX_BASH
@pytest.mark.parametrize("major, terminal, pane, app, marked", [
    (15, "Apple_Terminal", "Screen & System Audio Recording", "Terminal", "0"),
    (14, "iTerm.app", "Screen Recording", "iTerm", "1"),
    (26, "", "Screen & System Audio Recording", "the terminal you start TASlation from", ""),
])
def test_install_sh_s_last_words_on_a_mac(tmp_path, major, terminal, pane, app, marked):
    """`macos_after` as install.sh says it at its end on a Mac, run on its own by macOS's bash where there is one: the
    two permissions in System Settings' own names for this macOS, for the terminal TERM_PROGRAM names, the start - by
    double-click TASlation.command, which the Finder opens in Terminal (whose permissions they are then: said beside
    another terminal's), with the words on macOS's question before its first start only where the copy carries the
    quarantine mark (`LAUNCHER_MARKED`), or the command in the terminal, either way in a window to keep open -, and
    the removal with this folder's and the state folder's paths and the Keychain's item."""
    text = INSTALL_SH.read_text("utf-8")
    functions = "\n".join(re.search(rf"^{name}\(\) \{{(?:[^\n]*\}}$|\n.*?\n\}}$)", text, re.S | re.M).group(0)
                          for name in ("say", "step", "macos_after"))  # (a function of one line, or of several)
    bash = "/bin/bash" if Path("/bin/bash").exists() else shutil.which("bash")
    script = (f"set -u\n{functions}\nROOT=/Users/x/taslation VENV=/Users/x/taslation/.venv MACOS_MAJOR={major}\n"
              + (f"LAUNCHER_MARKED={marked}\n" if marked else "") + "macos_after")
    env = {"PATH": os.environ.get("PATH", ""), "HOME": "/Users/x", "TERM_PROGRAM": terminal}
    done = subprocess.run([bash, "-c", script], env=env, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0 and done.stderr == "", done.stderr
    out = done.stdout
    assert f"    1. System Settings > Privacy & Security > {pane}: turn on {app}\n" in out
    assert f"    2. System Settings > Privacy & Security > Accessibility: turn on {app}\n" in out
    assert f"Then quit {app} and open it again" in out and "`taslation doctor` names what still lacks" in out
    other = app == "iTerm"  # (a terminal of its own named: Terminal's permissions said beside its)
    assert ("  By double-click: TASlation.command in this folder. The Finder opens it in Terminal, which then needs "
            "the\n  two permissions above" + (" too (Terminal's own, beside iTerm's)" if other else "") + ".\n") in out
    assert ("quarantine mark" in out) == (marked == "1") and ("Open Anyway" in out) == (marked == "1")
    assert f"  Or in {app}:\n" + '    "/Users/x/taslation/.venv/bin/taslation" gui\n' in out
    assert "keep it open while you use TASlation (closing it quits\n  TASlation)." in out
    assert "is not made yet" not in out and "install.cmd" not in out
    assert "       /Users/x/taslation\n" in out and "       /Users/x/.taslation\n" in out
    assert 'security delete-generic-password -s "TASlation saved-files key"' in out
    assert ("(and Terminal in each list, where it got them for TASlation.command)" in out) == other


# ------------------------------------------------------------------ the window's part off Windows
def test_the_window_s_part_is_refused_in_one_line_off_windows(monkeypatch, capsys, tmp_path):
    from taslation.config import Settings

    monkeypatch.setattr(osys, "is_windows", lambda: False)
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.OTHER)  # (neither X11's nor macOS's window part)
    settings = Settings(state_dir=tmp_path / "state", ui_language="ja")
    args = SimpleNamespace(window=None, role=None, window_options=None, auto=True, book=None, series=None, volume=None)
    assert cli.cmd_gui(args, settings) == 1
    err = capsys.readouterr().err.strip().splitlines()
    from taslation.i18n import CATALOGS, set_language

    assert err == [CATALOGS["ja"][cli.WINDOW_PART_ELSEWHERE]]
    set_language("en")
    assert cli.cmd_read(SimpleNamespace(window="x"), Settings(state_dir=tmp_path / "state")) == 1
    assert capsys.readouterr().err.strip() == cli.WINDOW_PART_ELSEWHERE


def test_on_macos_the_window_s_part_runs_where_its_preflights_pass_and_names_what_lacks(monkeypatch, capsys,
                                                                                         tmp_path):
    """macOS (stage 3b): the window's part runs in a desktop session with the Screen Recording and the Accessibility
    permissions; without a session one line says it needs one, and a missing permission is named - both missing, both
    lines on one line -, in the window's language. The permissions are only looked at (stood in here)."""
    from taslation import capture
    from taslation.capture.macos import quartz
    from taslation.config import Settings
    from taslation.i18n import CATALOGS, FEATURE_LANGUAGES, set_language

    monkeypatch.setattr(osys, "is_windows", lambda: False)
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.MACOS)
    monkeypatch.setattr(capture._macos, "ON_MACOS", True)  # (the seam's look at the permissions: macOS's)
    allowed = {"session": False, "screen": False, "access": False}
    monkeypatch.setattr(osys, "_aqua_session", lambda: allowed["session"])
    monkeypatch.setattr(quartz, "screen_capture_allowed", lambda: allowed["screen"])
    monkeypatch.setattr(quartz, "accessibility_allowed", lambda: allowed["access"])
    args = SimpleNamespace(window=None, role=None, window_options=None, auto=True, book=None, series=None, volume=None)
    assert cli.cmd_gui(args, Settings(state_dir=tmp_path / "state", ui_language="ja")) == 1
    assert capsys.readouterr().err.strip().splitlines() == [CATALOGS["ja"][cli.WINDOW_PART_NEEDS_AQUA]]
    set_language("en")
    allowed["session"] = True
    settings = Settings(state_dir=tmp_path / "state")
    assert cli._no_window_part(settings)
    both = f"{cli.WINDOW_PART_NEEDS_SCREEN_RECORDING} {cli.WINDOW_PART_NEEDS_ACCESSIBILITY}"
    assert capsys.readouterr().err.strip() == both
    allowed["screen"] = True
    assert cli.cmd_read(SimpleNamespace(window="x"), settings) == 1
    assert capsys.readouterr().err.strip() == cli.WINDOW_PART_NEEDS_ACCESSIBILITY
    allowed["access"] = True  # (all there: the window's part runs, nothing said)
    assert not cli._no_window_part(settings) and capsys.readouterr().err == ""
    assert cli.macos_window_part_missing() == [] and capture.permissions_missing() == ()
    allowed["screen"] = False
    assert capture.permissions_missing() == (capture.SCREEN_RECORDING,)
    monkeypatch.setattr(capture._macos, "ON_MACOS", False)
    assert capture.permissions_missing() == ()  # (no such permissions on the other systems)
    for code in FEATURE_LANGUAGES:  # (every language of the window has them, IMAGE said as the other lines say it)
        session = CATALOGS[code][cli.WINDOW_PART_NEEDS_AQUA]
        other = CATALOGS[code][cli.WINDOW_PART_ELSEWHERE]
        assert session.split("`taslation translate ")[1].split("`")[0] == other.split("`taslation translate ")[1].split(
            "`")[0], code
        for line in (cli.WINDOW_PART_NEEDS_SCREEN_RECORDING, cli.WINDOW_PART_NEEDS_ACCESSIBILITY):
            assert "TASlation" in CATALOGS[code][line] and "Python" in CATALOGS[code][line], (code, line)


def test_on_linux_without_a_desktop_session_the_window_s_part_says_it_needs_one(monkeypatch, capsys, tmp_path):
    from taslation.config import Settings
    from taslation.i18n import CATALOGS, FEATURE_LANGUAGES, set_language

    monkeypatch.setattr(osys, "is_windows", lambda: False)
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.LINUX)
    args = SimpleNamespace(window=None, role=None, window_options=None, auto=True, book=None, series=None, volume=None)
    for name in ("XDG_SESSION_TYPE", "WAYLAND_DISPLAY", "DISPLAY"):
        monkeypatch.delenv(name, raising=False)
    assert cli.cmd_gui(args, Settings(state_dir=tmp_path / "state", ui_language="ja")) == 1
    assert capsys.readouterr().err.strip().splitlines() == [CATALOGS["ja"][cli.WINDOW_PART_NEEDS_SESSION]]
    set_language("en")
    assert cli.cmd_read(SimpleNamespace(window="x"), Settings(state_dir=tmp_path / "state")) == 1
    assert capsys.readouterr().err.strip() == cli.WINDOW_PART_NEEDS_SESSION
    # (every language of the window has it and XWayland's line, the placeholder said as the line for another system
    # says it)
    for code in FEATURE_LANGUAGES:
        other = CATALOGS[code][cli.WINDOW_PART_ELSEWHERE]
        for line in (cli.WINDOW_PART_NEEDS_SESSION, cli.WINDOW_PART_NEEDS_XWAYLAND):
            said = CATALOGS[code][line]
            assert "Wayland" in said and "XWayland" in said and "`taslation translate " in said, (code, line)
            placeholder = said.split("`taslation translate ")[1].split("`")[0]
            assert placeholder == other.split("`taslation translate ")[1].split("`")[0], (code, line)
        assert "X11" in CATALOGS[code][cli.WINDOW_PART_NEEDS_SESSION], code
        assert "DISPLAY" in CATALOGS[code][cli.WINDOW_PART_NEEDS_XWAYLAND], code
        gst = CATALOGS[code][cli.WINDOW_PART_NEEDS_GSTREAMER]
        assert "{missing}" in gst and "{packages}" in gst and "GStreamer" in gst and "PipeWire" in gst, code
        assert "Wayland" in CATALOGS[code][cli.WINDOW_PART_NEEDS_PORTAL], code
        assert "Wayland" in CATALOGS[code][cli.WINDOW_PART_NEEDS_WINDOW_SOURCE], code
    # (an X11 session: the window's part runs there - stage 2 of the port -, nothing said)
    monkeypatch.setenv("DISPLAY", ":0")
    assert not cli._no_window_part(Settings(state_dir=tmp_path / "state"))
    assert capsys.readouterr().err == ""


def test_in_a_wayland_session_the_window_s_part_says_each_thing_it_lacks_in_one_line(monkeypatch, capsys, tmp_path):
    """A Wayland session (Wayland's stage 1): the window's part runs where XWayland (DISPLAY), the desktop's portal
    able to share a window and GStreamer's pieces are there (`cli.wayland_window_part_missing`, the portal and
    GStreamer looked at through the seam: `capture.wayland_lacks`, stood in here); what lacks is said, each in its own
    words, in one line in the window's language, the GStreamer pieces named and the packages by the package manager
    (`cli.gstreamer_packages`)."""
    import shutil

    from taslation import capture
    from taslation.config import Settings
    from taslation.i18n import CATALOGS, set_language

    monkeypatch.setattr(osys, "is_windows", lambda: False)
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.LINUX)
    for name in ("XDG_SESSION_TYPE", "WAYLAND_DISPLAY", "DISPLAY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    lacks = {"portal": "", "gstreamer": []}
    monkeypatch.setattr(capture, "wayland_lacks", lambda: dict(lacks))
    monkeypatch.setattr(shutil, "which", lambda tool: "/usr/bin/dnf" if tool == "dnf" else None)
    settings = Settings(state_dir=tmp_path / "state", ui_language="en")

    def said(language: str = "en") -> tuple[str, list[str]]:
        session, lines = cli.window_part_preflight()
        assert session == osys.WAYLAND
        refused = cli._no_window_part(Settings(state_dir=tmp_path / "state", ui_language=language))
        set_language("en")
        err = capsys.readouterr().err.strip()
        assert refused == bool(lines) and len(err.splitlines()) <= 1
        return err, lines

    assert said() == (CATALOGS["en"].get(cli.WINDOW_PART_NEEDS_XWAYLAND, cli.WINDOW_PART_NEEDS_XWAYLAND),
                      [cli.WINDOW_PART_NEEDS_XWAYLAND])
    monkeypatch.setenv("DISPLAY", ":0")
    assert said() == ("", [])  # (it runs)
    lacks.update(portal="no-portal", gstreamer=["pipewiresrc"])
    err, lines = said()
    assert lines == [cli.WINDOW_PART_NEEDS_PORTAL, cli.WINDOW_PART_NEEDS_GSTREAMER]
    assert err == (f"{cli.WINDOW_PART_NEEDS_PORTAL} TASlation needs GStreamer's PipeWire source and base plugins under "
                   f"Wayland (pipewiresrc missing): install {cli.GSTREAMER_PACKAGES['dnf']}.")
    lacks.update(portal="no-window-source", gstreamer=["GStreamer's library libgstreamer-1.0.so.0 is not installed"])
    err, lines = said("ja")
    assert lines == [cli.WINDOW_PART_NEEDS_WINDOW_SOURCE, cli.WINDOW_PART_NEEDS_GSTREAMER]
    assert err == " ".join([CATALOGS["ja"][cli.WINDOW_PART_NEEDS_WINDOW_SOURCE],
                            CATALOGS["ja"][cli.WINDOW_PART_NEEDS_GSTREAMER].format(
                                missing="GStreamer", packages=cli.GSTREAMER_PACKAGES["dnf"])])
    # (the package manager decides the packages named; none known: what they are)
    assert cli.gstreamer_packages(lambda tool: "/usr/bin/apt-get" if tool == "apt-get" else None) == (
        "gstreamer1.0-pipewire gstreamer1.0-plugins-base")
    assert cli.gstreamer_packages(lambda tool: "/usr/bin/pacman" if tool == "pacman" else None) == (
        "gst-plugin-pipewire gst-plugins-base")
    assert cli.gstreamer_packages(lambda tool: None) == cli.GSTREAMER_PACKAGES_ELSE
    # (the list says the same; an X11 session is not asked any of it)
    lacks.update(portal="", gstreamer=[])
    assert cli.windows_list_missing() == []
    # (the kept permission to share again without the dialog: forgotten on asking, in a Wayland session alone)
    forgotten = []
    monkeypatch.setattr(capture, "forget_share", lambda: forgotten.append(True) or True)
    assert cli.cmd_windows(SimpleNamespace(forget_share=True), settings) == 0
    assert capsys.readouterr().out.strip() == ("the permission to share a window again without the desktop's dialog: "
                                               "forgotten (the next share asks in the dialog)") and forgotten == [True]
    monkeypatch.setattr(capture, "wayland_lacks", lambda: pytest.fail("asked outside a Wayland session"))
    monkeypatch.setenv("XDG_SESSION_TYPE", "x11")
    assert cli.window_part_preflight() == (osys.X11, [])
    assert not cli._no_window_part(settings)
    assert cli.cmd_windows(SimpleNamespace(forget_share=True), settings) == 0
    assert capsys.readouterr().out.strip().endswith("none was kept") and forgotten == [True]


def test_on_a_bsd_the_window_s_part_is_x11_s_as_on_linux_and_another_system_s_needs_windows(monkeypatch, capsys,
                                                                                            tmp_path):
    from taslation.config import Settings

    monkeypatch.setattr(osys, "is_windows", lambda: False)
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.OTHER)
    for name in ("XDG_SESSION_TYPE", "WAYLAND_DISPLAY", "DISPLAY"):
        monkeypatch.delenv(name, raising=False)
    settings = Settings(state_dir=tmp_path / "state", ui_language="en")

    def missing(platform: str) -> bool:
        real = sys.platform
        sys.platform = platform  # (for this one call alone: `cli._no_window_part` tells a BSD by it)
        try:
            return cli._no_window_part(settings)
        finally:
            sys.platform = real

    assert missing("freebsd14") and capsys.readouterr().err.strip() == cli.WINDOW_PART_NEEDS_SESSION
    assert missing("sunos5") and capsys.readouterr().err.strip() == cli.WINDOW_PART_ELSEWHERE
    monkeypatch.setenv("DISPLAY", ":0")
    assert not missing("openbsd7") and capsys.readouterr().err == ""
    assert missing("sunos5") and capsys.readouterr().err.strip() == cli.WINDOW_PART_ELSEWHERE


def test_the_windows_command_lists_through_the_seam_on_every_system_with_its_own_preflights(monkeypatch, capsys,
                                                                                         tmp_path):
    """`taslation windows` lists what `capture.list_windows` gives (Windows', X11's, macOS's: the seam), each window
    with its number and label; where the list cannot be had the window's part's own lines say why, in the window's
    language, exit code 1: Linux outside an X11 session, a Mac without the desktop of a person logged in at it or
    without the Screen Recording permission - the Accessibility permission is not a list's -, another system. An error
    of the system's is one line, never a traceback. The system, the session and the permissions are stood in."""
    from taslation import capture
    from taslation.capture import CaptureError, WindowInfo
    from taslation.capture.macos import quartz
    from taslation.config import Settings
    from taslation.i18n import CATALOGS, set_language

    listed = [WindowInfo(4242, "Stand-in viewer", "standin", 77, (0, 0, 800, 600), "python")]
    monkeypatch.setattr(capture, "list_windows", lambda include_own=False: listed)
    monkeypatch.setattr(osys, "is_windows", lambda: False)
    for name in ("XDG_SESSION_TYPE", "WAYLAND_DISPLAY", "DISPLAY"):
        monkeypatch.delenv(name, raising=False)

    def run(system: str, language: str = "en") -> tuple[int, str, str]:
        monkeypatch.setattr(osys, "family", lambda platform=None: system)
        code = cli.cmd_windows(SimpleNamespace(), Settings(state_dir=tmp_path / "state", ui_language=language))
        set_language("en")
        out = capsys.readouterr()
        return code, out.out, out.err.strip()

    # (no desktop session)
    assert run(osys.LINUX, "ja") == (1, "", CATALOGS["ja"][cli.WINDOW_PART_NEEDS_SESSION])
    monkeypatch.setenv("DISPLAY", ":0")
    code, out, err = run(osys.LINUX)
    assert code == 0 and err == "" and out.splitlines() == [f"{4242:>10d}  {listed[0].label()}"]
    real = sys.platform
    sys.platform = "sunos5"  # (for these calls alone: neither a BSD's X11 nor macOS)
    try:
        assert run(osys.OTHER) == (1, "", cli.WINDOW_PART_ELSEWHERE)
    finally:
        sys.platform = real
    # macOS: the session, then the Screen Recording permission; Accessibility missing changes nothing for a list
    monkeypatch.setattr(capture._macos, "ON_MACOS", True)
    allowed = {"session": False, "screen": False, "access": False}
    monkeypatch.setattr(osys, "_aqua_session", lambda: allowed["session"])
    monkeypatch.setattr(quartz, "screen_capture_allowed", lambda: allowed["screen"])
    monkeypatch.setattr(quartz, "accessibility_allowed", lambda: allowed["access"])
    assert run(osys.MACOS) == (1, "", cli.WINDOW_PART_NEEDS_AQUA)
    allowed["session"] = True
    assert run(osys.MACOS, "de") == (1, "", CATALOGS["de"][cli.WINDOW_PART_NEEDS_SCREEN_RECORDING])
    allowed["screen"] = True
    code, out, err = run(osys.MACOS)
    assert code == 0 and err == "" and "Stand-in viewer" in out
    assert cli.windows_list_missing() == [] and cli.macos_window_part_missing() == [cli.WINDOW_PART_NEEDS_ACCESSIBILITY]

    def fails(include_own=False):
        raise CaptureError("the window server cannot be asked")

    monkeypatch.setattr(capture, "list_windows", fails)
    code, out, err = run(osys.MACOS)
    assert code == 1 and out == "" and err.startswith("error: the windows could not be listed:")
    monkeypatch.setattr(osys, "is_windows", lambda: True)  # (Windows: no preflight, the list as ever)
    assert cli.windows_list_missing() == []


# what doctor says of the window's part on each system and session (its "Capture:" lines), beside what the list and gui
# say there: the three ask the window's part's one preflight. Each row: the system, its environment, macOS's desktop
# session and two permissions (None: not a Mac), doctor's lines, the list's line (""; it lists) and gui's (None: it
# starts). Windows' row has a Wayland session's environment, which Windows does not look at. A Wayland session's
# portal and GStreamer are stood in as there (`capture.wayland_lacks`), its facts for a bug report too
# (`capture.wayland_report`: doctor's "Wayland:" lines, in a Wayland session on Linux alone).
ROUTE = "a route (stood in)"
NO_CAPTURE = ("Capture: none here (the window's part of TASlation needs Windows, an X11 or Wayland session on Linux, "
              "or macOS with its permissions; `taslation translate IMAGE` works here)")
WAYLAND_SESSION = {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-0", "DISPLAY": ":0"}
WAYLAND_FACT = "a fact of the session (stood in)"
ROUTE_LINES = [f"Capture: {ROUTE}", "Capture: 1 window(s) visible"]
LACKS = "Capture: none here yet - "


@pytest.mark.parametrize("system, environ, mac, doctor, listed, gui", [
    (osys.WINDOWS, WAYLAND_SESSION, None, ROUTE_LINES, "", None),
    (osys.LINUX, {"DISPLAY": ":0"}, None, ROUTE_LINES, "", None),
    (osys.LINUX, WAYLAND_SESSION, None, ROUTE_LINES, "", None),
    (osys.LINUX, {"WAYLAND_DISPLAY": "wayland-0"}, None, [LACKS + cli.WINDOW_PART_NEEDS_XWAYLAND],
     cli.WINDOW_PART_NEEDS_XWAYLAND, cli.WINDOW_PART_NEEDS_XWAYLAND),
    (osys.LINUX, {}, None, [NO_CAPTURE], cli.WINDOW_PART_NEEDS_SESSION, cli.WINDOW_PART_NEEDS_SESSION),
    (osys.OTHER, {"DISPLAY": ":0"}, None, [NO_CAPTURE], cli.WINDOW_PART_ELSEWHERE, cli.WINDOW_PART_ELSEWHERE),
    (osys.MACOS, {"DISPLAY": ":0"}, (False, False, False), [LACKS + cli.WINDOW_PART_NEEDS_AQUA],
     cli.WINDOW_PART_NEEDS_AQUA, cli.WINDOW_PART_NEEDS_AQUA),
    (osys.MACOS, {}, (True, False, False),
     [LACKS + cli.WINDOW_PART_NEEDS_SCREEN_RECORDING, LACKS + cli.WINDOW_PART_NEEDS_ACCESSIBILITY],
     cli.WINDOW_PART_NEEDS_SCREEN_RECORDING,
     f"{cli.WINDOW_PART_NEEDS_SCREEN_RECORDING} {cli.WINDOW_PART_NEEDS_ACCESSIBILITY}"),
    (osys.MACOS, {}, (True, True, False), [LACKS + cli.WINDOW_PART_NEEDS_ACCESSIBILITY], "",
     cli.WINDOW_PART_NEEDS_ACCESSIBILITY),
    (osys.MACOS, {}, (True, True, True), ROUTE_LINES, "", None),
], ids=["windows", "x11", "wayland", "wayland-no-xwayland", "no-display", "other", "mac-no-session",
        "mac-no-permission", "mac-no-accessibility", "mac-ready"])
def test_doctor_the_list_and_gui_judge_the_window_s_part_alike(monkeypatch, capsys, tmp_path, system, environ, mac,
                                                                doctor, listed, gui):
    from taslation import applegpu, capture, devices, render
    from taslation.capture.macos import quartz
    from taslation.config import Settings
    from taslation.i18n import set_language

    monkeypatch.setattr(osys, "family", lambda platform=None: system)
    for name in ("XDG_SESSION_TYPE", "WAYLAND_DISPLAY", "DISPLAY", "TASLATION_STARTED_BY"):
        monkeypatch.delenv(name, raising=False)
    for name, value in environ.items():
        monkeypatch.setenv(name, value)
    if mac is not None:  # (macOS: the session and the permissions, looked at through the seam)
        session, screen, access = mac
        monkeypatch.setattr(capture._macos, "ON_MACOS", True)
        monkeypatch.setattr(osys, "_aqua_session", lambda: session)
        monkeypatch.setattr(quartz, "screen_capture_allowed", lambda: screen)
        monkeypatch.setattr(quartz, "accessibility_allowed", lambda: access)
    window = capture.WindowInfo(4242, "Stand-in viewer", "standin", 77, (0, 0, 800, 600), "python")
    monkeypatch.setattr(capture, "capture_route", lambda: ROUTE)
    monkeypatch.setattr(capture, "list_windows", lambda include_own=False: [window])
    monkeypatch.setattr(capture, "wayland_lacks", lambda: {"portal": "", "gstreamer": []})
    monkeypatch.setattr(capture, "wayland_report", lambda: [WAYLAND_FACT])
    # (doctor's other looks: none of this computer's)
    monkeypatch.setattr(protect, "missing", lambda: "")
    monkeypatch.setattr(keystore, "store_name", lambda: "a stand-in")
    monkeypatch.setattr(applegpu, "facts", lambda: None)
    monkeypatch.setattr(render, "find_font", lambda *args: None)
    monkeypatch.setattr(cli, "doctor_engine", lambda settings: True)
    monkeypatch.setattr(devices, "lines", lambda settings: [])
    monkeypatch.setattr(llama_server, "finish_all", lambda: [])
    settings = Settings(state_dir=tmp_path, models_dir=tmp_path, ui_language="en")
    try:
        cli.cmd_doctor(SimpleNamespace(config=None), settings)
        said = capsys.readouterr().out.splitlines()
        assert [line for line in said if line.startswith("Capture:")] == doctor
        wayland = system == osys.LINUX and "WAYLAND_DISPLAY" in environ
        assert [line for line in said if line.startswith("Wayland:")] == ([f"Wayland: {WAYLAND_FACT}"] if wayland
                                                                          else [])
        code = cli.cmd_windows(SimpleNamespace(), settings)
        out = capsys.readouterr()
        assert (code, out.err.strip()) == ((1, listed) if listed else (0, ""))
        assert out.out.splitlines() == ([] if listed else [f"{4242:>10d}  {window.label()}"])
        refused = cli._no_window_part(settings)
        assert (refused, capsys.readouterr().err.strip()) == ((True, gui) if gui else (False, ""))
    finally:
        set_language("en")


def test_the_desktop_session_from_the_environment(monkeypatch):
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.LINUX)
    session = osys.display_session
    assert session({"XDG_SESSION_TYPE": "wayland", "DISPLAY": ":0"}) == osys.WAYLAND  # (XWayland beside it)
    assert session({"XDG_SESSION_TYPE": "x11", "DISPLAY": ":0", "WAYLAND_DISPLAY": "wayland-1"}) == osys.X11
    assert session({"XDG_SESSION_TYPE": "tty", "WAYLAND_DISPLAY": "wayland-0", "DISPLAY": ":0"}) == osys.WAYLAND
    assert session({"DISPLAY": ":1"}) == osys.X11 and session({"XDG_SESSION_TYPE": "X11 "}) == osys.X11
    assert session({}) == "" and session({"XDG_SESSION_TYPE": "tty"}) == ""
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.WINDOWS)
    assert session({"DISPLAY": ":0"}) == ""
    # (macOS: the window server's session, whatever the environment says - an X server there is XQuartz's)
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.MACOS)
    for has_one, expected in ((True, osys.AQUA), (False, "")):
        monkeypatch.setattr(osys, "_aqua_session", lambda has_one=has_one: has_one)
        assert session({"DISPLAY": ":0", "XDG_SESSION_TYPE": "x11"}) == expected and session({}) == expected


def test_the_headless_core_imports_nothing_of_the_window_s_part(tmp_path):
    code = ("import sys\nimport taslation.cli, taslation.pipeline, taslation.cache, taslation.annotations, "
            "taslation.render, taslation.ocr, taslation.protect, taslation.recycle, taslation.llama_server\n"
            "bad = sorted(m for m in sys.modules if m.startswith(('taslation.capture', 'taslation.ui', 'windows_capture')))\n"
            "print(bad); sys.exit(1 if bad else 0)\n")
    env = {**os.environ, "TASLATION_STATE_DIR": str(tmp_path / "state")}
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120, env=env,
                       cwd=str(ROOT))
    assert r.returncode == 0, r.stdout + r.stderr
