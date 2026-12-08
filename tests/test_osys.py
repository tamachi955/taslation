"""The seam of the systems (`taslation.osys`, the port's first stage: docs/DEVELOPMENT.md): the system's family; the
saved files' second format, sealed under a key the secret store keeps (`protect`'s key format, `osys.keystore`: the
round trip, a changed byte, another key, a newer version, a file of another system, nothing saved without a store or
the cipher); the processes of the POSIX systems (`osys.procs`: who a process is, the signals that stop it, priorities
lowered only where they can be raised again, the record's lock); the Trash of the Linux desktops (`osys.trash`,
`recycle`); ICU's library found by name (`osys.icu`); the translation program's names per system (`llama_server`), a
pin file with builds for other systems and their archives' one folder left out (`setup_models`); the window's part
refused in one line off Windows (`cli`).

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


@pytest.fixture
def keyed(monkeypatch):
    """The saved files as on Linux: the key format (the family stood in), the keys in the memory stand-in of the
    secret store, none known before or after the test."""
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.LINUX)
    monkeypatch.setenv(keystore.STORE_ENV, keystore.MEMORY)
    keystore.forget()
    yield
    keystore.forget()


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
    monkeypatch.setattr(protect, "_cipher", lambda: None)
    assert protect.missing() == "the cryptography package is missing" and not protect.available()
    with pytest.raises(protect.Unavailable, match="cryptography"):
        protect.seal(b"{}")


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
                             (osys.MACOS, keystore._None), (osys.WINDOWS, keystore._None)):
        monkeypatch.setattr(keystore, "family", lambda platform=None, s=system: s)
        assert isinstance(keystore.backend(), expected), system
    monkeypatch.setenv(keystore.STORE_ENV, "memory")
    assert keystore.backend() is keystore._memory and "stand-in" in keystore.store_name()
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


def test_off_linux_no_process_is_named_and_nothing_is_lowered(monkeypatch):
    monkeypatch.setattr(procs, "family", lambda platform=None: osys.MACOS)
    assert not procs.supported() and procs.info(os.getpid()) is None and procs.parents() == {}
    assert not procs.reversible(0) and not procs.same(os.getpid(), 1)


@linux_only
def test_a_process_is_named_by_its_program_and_its_start():
    me = procs.info(os.getpid())
    assert me is not None and os.path.realpath(me.exe) == os.path.realpath(sys.executable)
    assert procs.same(os.getpid(), me.started) and not procs.same(os.getpid(), me.started + 1)
    assert llama_server.process_info(os.getpid()) == llama_server.ProcessInfo(me.exe, me.started)
    assert procs.info(2 ** 22 + 7) is None  # (above pid_max on the runners: no such process)


@linux_only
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


@linux_only
def test_a_child_is_reniced_thread_by_thread_and_killed_by_its_start():
    proc = subprocess.Popen([sys.executable, "-c", "import threading, time\n"
                             "threading.Thread(target=time.sleep, args=(60,), daemon=True).start(); time.sleep(60)"])
    try:
        time.sleep(0.3)
        me = procs.info(proc.pid)
        assert me is not None and len(procs.threads_of(proc.pid)) >= 2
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


@linux_only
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
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.MACOS)
    assert recycle.available() == (sys.platform == "win32")  # (macOS: none here yet)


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
    monkeypatch.setattr(icu, "family", lambda platform=None: osys.MACOS)
    assert icu.load() is None  # (macOS: the rules stand in)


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


def test_the_checkouts_pin_names_the_cpu_builds_of_linux_and_macos_of_its_release():
    """The release's own archives for the other systems (the sizes and sums are GitHub's list of the release's
    assets; that they unpack and run is not established until one is downloaded): one archive each, the CPU build,
    of the same release as Windows' builds, its name the release's."""
    real = setup_models.read_engine_pin(ROOT / "engine-pin.json")
    names = {"linux-x64": "ubuntu-x64", "linux-arm64": "ubuntu-arm64", "macos-arm64": "macos-arm64",
             "macos-x64": "macos-x64"}
    assert sorted(real["systems"]) == sorted(names)
    assert set(names) | {"windows-x64"} == set(setup_models.ENGINE_SYSTEMS)
    for system, name in names.items():
        pinned = setup_models.pin_for_system(real, system)
        assert list(pinned["variants"]) == ["cpu"] and pinned["tag"] == real["tag"]
        [item] = pinned["variants"]["cpu"]
        assert item["file"] == f"llama-{real['tag']}-bin-{name}.tar.gz" and item["bytes"] > 1_000_000
        assert re.fullmatch(r"[0-9a-f]{64}", item["sha256"])
        # (not measured unpacked yet: the room is counted as three times the download)
        unpacked = round(item["bytes"] * setup_models.ENGINE_UNPACKED_FACTOR)
        assert setup_models.engine_disk_bytes(pinned, "cpu") == unpacked


def test_a_system_the_pin_has_no_build_for_installs_nothing_and_says_which(tmp_path, monkeypatch, capsys):
    app = tmp_path / "app"
    app.mkdir()
    (app / setup_models.ENGINE_PIN).write_bytes((ROOT / "engine-pin.json").read_bytes())
    monkeypatch.setattr(setup_models.urllib.request, "urlopen", lambda *a, **k: pytest.fail("something was fetched"))
    monkeypatch.setattr(setup_models, "engine_system", lambda *a, **k: "linux-x64")
    assert setup_models.install_engine("cuda", app) == 1  # (Linux's GPU builds are not pinned)
    assert "has no variant 'cuda for linux-x64'" in capsys.readouterr().out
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


@pytest.mark.skipif(os.name != "posix", reason="POSIX only: programs known by their format")
def test_off_windows_only_the_server_of_the_programs_is_kept(tmp_path):
    for name, data in (("llama-server", b"\x7fELF s"), ("llama-cli", b"\x7fELF c"), ("rpc-server", b"\x7fELF r"),
                       ("libggml-base.so", b"\x7fELF l"), ("libllama.so.0", b"\x7fELF l"), ("LICENSE", b"text"),
                       ("libggml-metal.dylib", b"\xcf\xfa\xed\xfe")):
        (tmp_path / name).write_bytes(data)
    assert sorted(setup_models.prune_engine(tmp_path)) == ["llama-cli", "rpc-server"]
    assert sorted(p.name for p in tmp_path.iterdir()) == ["LICENSE", "libggml-base.so", "libggml-metal.dylib",
                                                           "libllama.so.0", "llama-server"]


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


# ------------------------------------------------------------------ the window's part off Windows
def test_the_window_s_part_is_refused_in_one_line_off_windows(monkeypatch, capsys, tmp_path):
    from taslation.config import Settings

    monkeypatch.setattr(osys, "is_windows", lambda: False)
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.MACOS)
    settings = Settings(state_dir=tmp_path / "state", ui_language="ja")
    args = SimpleNamespace(window=None, role=None, window_options=None, auto=True, book=None, series=None, volume=None)
    assert cli.cmd_gui(args, settings) == 1
    err = capsys.readouterr().err.strip().splitlines()
    from taslation.i18n import CATALOGS, set_language

    assert err == [CATALOGS["ja"][cli.WINDOW_PART_ELSEWHERE]]
    set_language("en")
    assert cli.cmd_read(SimpleNamespace(window="x"), Settings(state_dir=tmp_path / "state")) == 1
    assert capsys.readouterr().err.strip() == cli.WINDOW_PART_ELSEWHERE


def test_on_linux_outside_an_x11_session_the_window_s_part_says_it_needs_one(monkeypatch, capsys, tmp_path):
    from taslation.config import Settings
    from taslation.i18n import CATALOGS, FEATURE_LANGUAGES, set_language

    monkeypatch.setattr(osys, "is_windows", lambda: False)
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.LINUX)
    args = SimpleNamespace(window=None, role=None, window_options=None, auto=True, book=None, series=None, volume=None)
    for session in ({"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-0", "DISPLAY": ":0"}, {}):
        for name in ("XDG_SESSION_TYPE", "WAYLAND_DISPLAY", "DISPLAY"):
            monkeypatch.delenv(name, raising=False)
        for name, value in session.items():
            monkeypatch.setenv(name, value)
        assert cli.cmd_gui(args, Settings(state_dir=tmp_path / "state", ui_language="ja")) == 1
        assert capsys.readouterr().err.strip().splitlines() == [CATALOGS["ja"][cli.WINDOW_PART_NEEDS_X11]]
    set_language("en")
    assert cli.cmd_read(SimpleNamespace(window="x"), Settings(state_dir=tmp_path / "state")) == 1
    assert capsys.readouterr().err.strip() == cli.WINDOW_PART_NEEDS_X11
    # (every language of the window has it, its placeholder said as the line for another system says it)
    for code in FEATURE_LANGUAGES:
        said = CATALOGS[code][cli.WINDOW_PART_NEEDS_X11]
        assert "X11" in said and "Wayland" in said and "`taslation translate " in said, code
        other = CATALOGS[code][cli.WINDOW_PART_ELSEWHERE]
        assert said.split("`taslation translate ")[1].split("`")[0] == other.split("`taslation translate ")[1].split(
            "`")[0], code
    # (an X11 session: the window's part runs there - stage 2 of the port -, nothing said)
    monkeypatch.setenv("DISPLAY", ":0")
    assert not cli._no_window_part(Settings(state_dir=tmp_path / "state"))
    assert capsys.readouterr().err == ""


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

    assert missing("freebsd14") and capsys.readouterr().err.strip() == cli.WINDOW_PART_NEEDS_X11
    assert missing("sunos5") and capsys.readouterr().err.strip() == cli.WINDOW_PART_ELSEWHERE
    monkeypatch.setenv("DISPLAY", ":0")
    assert not missing("openbsd7") and capsys.readouterr().err == ""
    assert missing("sunos5") and capsys.readouterr().err.strip() == cli.WINDOW_PART_ELSEWHERE


def test_the_desktop_session_from_the_environment(monkeypatch):
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.LINUX)
    session = osys.display_session
    assert session({"XDG_SESSION_TYPE": "wayland", "DISPLAY": ":0"}) == osys.WAYLAND  # (XWayland beside it)
    assert session({"XDG_SESSION_TYPE": "x11", "DISPLAY": ":0", "WAYLAND_DISPLAY": "wayland-1"}) == osys.X11
    assert session({"XDG_SESSION_TYPE": "tty", "WAYLAND_DISPLAY": "wayland-0", "DISPLAY": ":0"}) == osys.WAYLAND
    assert session({"DISPLAY": ":1"}) == osys.X11 and session({"XDG_SESSION_TYPE": "X11 "}) == osys.X11
    assert session({}) == "" and session({"XDG_SESSION_TYPE": "tty"}) == ""
    for other in (osys.WINDOWS, osys.MACOS):
        monkeypatch.setattr(osys, "family", lambda platform=None, other=other: other)
        assert session({"DISPLAY": ":0"}) == ""


def test_the_headless_core_imports_nothing_of_the_window_s_part(tmp_path):
    code = ("import sys\nimport taslation.cli, taslation.pipeline, taslation.cache, taslation.annotations, "
            "taslation.render, taslation.ocr, taslation.protect, taslation.recycle, taslation.llama_server\n"
            "bad = sorted(m for m in sys.modules if m.startswith(('taslation.capture', 'taslation.ui', 'windows_capture')))\n"
            "print(bad); sys.exit(1 if bad else 0)\n")
    env = {**os.environ, "TASLATION_STATE_DIR": str(tmp_path / "state")}
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120, env=env,
                       cwd=str(ROOT))
    assert r.returncode == 0, r.stdout + r.stderr
