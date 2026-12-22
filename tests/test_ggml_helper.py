"""The helper processes of the OCR readers (`taslation.ocr.ggml`: `wire`, `helper`, `client`) without a GPU: the
frames, what the program does when a helper dies, hangs or talks nonsense, what each is started with, and that no
torch is imported and nothing written there."""
from __future__ import annotations

import io
import logging
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from taslation.config import OCR_NAR, REPO_DIR, Settings
from taslation.ocr.ggml import client, helper, wire

FAKE = Path(__file__).with_name("ggml_fake_helper.py")
PROCESSOR = sys.platform == "win32" and (REPO_DIR / "engine" / "ggml.dll").is_file()
CROP = np.arange(24, dtype=np.uint8).reshape(2, 3, 4)


@pytest.fixture
def fake():
    made = []

    def start(how: str, kind: str = client.EXACT) -> client.Helper:
        made.append(client.Helper(kind, "unused", arguments=[sys.executable, str(FAKE), how]))
        return made[-1]

    yield start
    for one in made:
        one.close()


# ------------------------------------------------------------------ the frames
def framed(*arguments, **more) -> bytes:
    pipe = io.BytesIO()
    wire.write(pipe, *arguments, **more)
    return pipe.getvalue()


def test_a_frame_comes_back_as_it_went():
    arrays = [CROP, np.array([[1.5, -2.0]], np.float32), np.zeros((0, 4), np.float32), np.array([7], np.int32)]
    number, kind, values, back = wire.read(io.BytesIO(framed(3, "read", {"network": "nar", "h": 2}, arrays)))
    assert (number, kind, values) == (3, "read", {"network": "nar", "h": 2})
    assert [(a.dtype, a.shape, a.tolist()) for a in back] == [(a.dtype, a.shape, a.tolist()) for a in arrays]


def test_what_is_no_frame_is_refused():
    whole = framed(1, "done", {}, [CROP])
    for cut in (0, 5, wire.HEAD.size, len(whole) - 1):
        with pytest.raises(wire.Closed):
            wire.read(io.BytesIO(whole[:cut]))
    with pytest.raises(wire.BadFrame):
        wire.read(io.BytesIO(b"\0" * 64))
    too_long = wire.HEAD.pack(wire.MARK, 1, 10, wire.DATA_MOST + 1)
    with pytest.raises(wire.BadFrame):
        wire.read(io.BytesIO(too_long + b"\0" * 64))
    for text in (b"[]", b'{"kind": "done"}', b'{"kind": "done", "arrays": [["f8", [1]]]}',
                 b'{"kind": "done", "arrays": [["u1", [5]]]}', b'{"kind": "done", "arrays": [["u1", [-1, -4]]]}'):
        with pytest.raises(wire.BadFrame):
            wire.read(io.BytesIO(wire.HEAD.pack(wire.MARK, 1, len(text), 4) + text + b"\0" * 4))
    with pytest.raises(ValueError):
        framed(1, "read", {"text": "x" * wire.TEXT_MOST})


# ------------------------------------------------------------------ a helper that goes wrong
def test_a_helper_answers(fake):
    one = fake("well")
    assert one.device() == client.Device("A stand-in", False, 6144)
    network = client.Network(one, client.CHARSPOT, "folder")
    assert network.read(CROP)[0].tolist() == CROP.tolist()
    assert one.networks == {client.CHARSPOT}
    network.close()
    assert one._process.wait(5) is not None


def test_closing_does_not_wait_for_an_exchange_under_way(fake):
    """The window closes while a shape is readied: the helper is ended at once."""
    one = fake("hangs")
    network = client.Network(one, client.CHARSPOT, "folder")
    failed = []

    def reading() -> None:
        try:
            network.read(CROP)
        except client.HelperFailed:
            failed.append(True)

    thread = threading.Thread(target=reading)
    thread.start()
    while not one._lock.locked():
        time.sleep(0.01)
    began = time.monotonic()
    one.close()
    assert time.monotonic() - began < 0.5
    thread.join(5)
    assert failed == [True]


@pytest.mark.parametrize("how, why", [("dies", "closed"), ("garbage", "not a frame"), ("other", "another request"),
                                      ("error", "the device is lost")])
def test_a_helper_that_goes_wrong_is_ended_and_said(fake, how, why):
    one = fake(how)
    network = client.Network(one, client.CPT, "folder")
    with pytest.raises(client.HelperFailed, match=why):
        network.read(CROP)
    assert one._process.wait(5) is not None
    began = time.monotonic()
    with pytest.raises(client.HelperFailed):  # (at once, and nothing started again)
        network.read(CROP)
    assert time.monotonic() - began < 1


def test_a_helper_that_hangs_is_given_up_at_the_deadline(fake, monkeypatch):
    one = fake("hangs")
    client.Network(one, client.NAR, "folder")
    began = time.monotonic()
    with pytest.raises(client.HelperFailed, match="no answer within 0.5 s"):
        one.ask("read", {"network": "nar"}, [CROP], seconds=0.5)
    assert time.monotonic() - began < 5
    assert one._process.wait(5) is not None


def test_a_helper_that_never_starts(fake, monkeypatch):
    with pytest.raises(client.HelperFailed):
        fake("no-start").device()
    monkeypatch.setattr(client, "START_S", 1.0)
    began = time.monotonic()
    with pytest.raises(client.HelperFailed, match="no answer"):
        fake("silent").device()
    assert time.monotonic() - began < 10
    with pytest.raises(client.HelperFailed, match="could not be started"):
        client.Helper(client.EXACT, "unused", arguments=[str(FAKE.with_name("no-such-program.exe"))])


def test_reads_from_several_threads_take_turns(fake):
    one = fake("well")
    network = client.Network(one, client.CHARSPOT, "folder")
    wrong = []

    def reads(value: int) -> None:
        for _ in range(50):
            back = network.read(np.full((40, 40), value, np.uint8))[0]
            if back.min() != value or back.max() != value:
                wrong.append(value)

    threads = [threading.Thread(target=reads, args=(v,)) for v in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert not wrong and not one.failed


def test_its_standard_error_is_drained_and_bounded(fake, caplog):
    caplog.set_level(logging.DEBUG, client.LOG.name)
    one = fake("well")
    one.device()
    one.close()
    time.sleep(0.2)
    lines = [r.getMessage() for r in caplog.records if "ocr helper" in r.getMessage()]
    assert 0 < len(lines) <= client.ERROR_LINES
    assert max(map(len, lines)) < client.ERROR_CHARS + 50


# ------------------------------------------------------------------ what each is started with
def test_only_the_exact_one_is_told_to_keep_to_full_floats(fake, monkeypatch):
    monkeypatch.setenv(helper.NO_HALF_FLOATS, "0")  # (whatever the computer has set)
    for kind, told in ((client.EXACT, b"1"), (client.PAGE, b"1"), (client.FAST, b"")):
        one = fake("environment", kind)
        assert one.ask("read", {}, [])[1][0].tobytes() == told
    assert client.NETWORKS == {"charspot": "exact", "cpt": "exact", "nar": "fast", "layout": "page", "lama": "page"}


def test_its_command_is_the_programs_own_python(monkeypatch, tmp_path):
    for name in ("python.exe", "pythonw.exe"):
        (tmp_path / name).write_bytes(b"")
    monkeypatch.setattr(sys, "executable", str(tmp_path / "pythonw.exe"))
    assert client.command("folder", "vulkan") == [str(tmp_path / "python.exe"), "-m", "taslation.ocr.ggml.helper",
                                                  "vulkan", "folder"]


def test_when_one_may_be_started(monkeypatch, tmp_path):
    from taslation import llama_server

    for name in ("ggml-base.dll", "ggml.dll", llama_server.VULKAN_DLL):
        (tmp_path / name).write_bytes(b"")
    settings = SimpleNamespace(ocr_runs_on="auto", engine_path="")
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(llama_server, "find_engine", lambda *_a: tmp_path / "llama-server.exe")
    monkeypatch.delenv(client.SWITCH)
    assert client.possible(settings)
    assert client.possible(SimpleNamespace(ocr_runs_on="gpu", engine_path=""))
    monkeypatch.setenv(client.SWITCH, "off")
    assert not client.possible(settings)
    monkeypatch.delenv(client.SWITCH)
    (tmp_path / llama_server.VULKAN_DLL).unlink()
    assert not client.possible(settings)
    (tmp_path / llama_server.VULKAN_DLL).write_bytes(b"")
    monkeypatch.setattr(sys, "platform", "linux")
    assert not client.possible(settings)


def test_the_gpu_is_asked_for_once_a_session(monkeypatch):
    asked = []

    def no_gpu(kind, *_a, **_k):
        asked.append(kind)
        raise client.HelperFailed("no device was found")

    monkeypatch.setattr(client, "possible", lambda _s: True)
    monkeypatch.setattr(client, "engine_folder", lambda _s: Path("engine"))
    monkeypatch.setattr(client, "Helper", no_gpu)
    client.close_all()
    assert client.device(None) is None and client.device(None) is None
    assert asked == [client.EXACT]
    client.close_all()


def test_the_exit_does_not_wait_for_a_helper_that_is_still_starting(monkeypatch):
    real = client.Helper
    monkeypatch.setattr(client, "possible", lambda _s: True)
    monkeypatch.setattr(client, "engine_folder", lambda _s: Path("engine"))
    monkeypatch.setattr(client, "Helper", lambda kind, *_a: real(kind, "unused",
                                                                 arguments=[sys.executable, str(FAKE), "silent"]))
    asking = threading.Thread(target=client.device, args=(None,), daemon=True)
    asking.start()
    while not client._helpers:
        time.sleep(0.05)
    helper, began = client._helpers[client.EXACT], time.monotonic()
    client.close_all()
    assert time.monotonic() - began < 6 and helper._process.wait(5) is not None
    asking.join(5)
    assert not asking.is_alive()
    client.close_all()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only: the job object")
def test_a_helper_ends_with_the_program_that_started_it():
    """The program ended from outside, with nothing of its own run: its helper goes too."""
    code = (f"import sys, time; sys.path.insert(0, {str(REPO_DIR)!r})\n"
            "from taslation.ocr.ggml import client\n"
            "sleep = [sys._base_executable, '-c', 'import time; time.sleep(60)']\n"
            "one = client.Helper('exact', 'unused', arguments=sleep)\n"
            "print(one._process.pid, flush=True); time.sleep(60)")
    program = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL,
                               creationflags=subprocess.CREATE_NO_WINDOW)
    from taslation.osys import winprocs

    pid = int(program.stdout.readline())
    info = winprocs.process_info(pid)
    assert info is not None
    program.kill()
    program.wait(10)
    assert winprocs.wait_exit(pid, info.started, 10)


# ------------------------------------------------------------------ the real one, on the processor
def test_the_helper_imports_no_torch():
    code = ("import sys; from taslation.ocr.ggml import helper, lib, nar, charspot, cpt; import safetensors.numpy; "
            "print('torch' in sys.modules, 'tkinter' in sys.modules)")
    done = subprocess.run([sys.executable, "-c", code], cwd=REPO_DIR, capture_output=True, text=True, timeout=60)
    assert done.stdout.split() == ["False", "False"], done.stderr


@pytest.mark.skipif(not PROCESSOR, reason="no engine folder with ggml's DLLs")
@pytest.mark.skipif(bool(OCR_NAR.missing(Settings().models_dir)), reason="manga-ocr-nar-small is not installed")
def test_a_read_through_the_real_helper_writes_nothing():
    """The helper's own `main` on ggml's processor backend, every file it opens for writing and every connection
    written down by an audit hook."""
    code = """
import os, sys
seen = []
def look(event, arguments):
    if event == "open" and (isinstance(arguments[1], str) and set(arguments[1]) & set("wax+")
                            or isinstance(arguments[2], int) and arguments[2] & (os.O_WRONLY | os.O_RDWR)):
        if isinstance(arguments[0], (str, bytes)):
            seen.append(arguments[0])
    elif event in ("socket.connect", "socket.bind", "os.mkdir", "os.rename"):
        seen.append(event)
sys.dont_write_bytecode = True
sys.addaudithook(look)
from taslation import netguard
from taslation.ocr.ggml import helper
code = helper.main(sys.argv[1:])
print("written:", seen, "guard:", netguard.state() is not None, "torch:", "torch" in sys.modules, file=sys.stderr)
"""
    from taslation.ocr import nar
    from taslation.ocr.ggml import proof

    process = subprocess.Popen([sys.executable, "-c", code, "cpu", str(REPO_DIR / "engine")], cwd=REPO_DIR, bufsize=0,
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        assert wire.read(process.stdout)[1] == "device"
        folder = str(Settings().models_dir / OCR_NAR.dirname)
        wire.write(process.stdin, 1, "load", {"network": "nar", "folder": folder, "half": True})
        assert wire.read(process.stdout)[1] == "done"
        patches, _valid, _rows, _cols, h, w = nar.preprocess(proof.crops()[2])
        wire.write(process.stdin, 2, "read", {"network": "nar", "h": h, "w": w}, [patches[:h * w]])
        number, kind, _values, (ids,) = wire.read(process.stdout)
        assert (number, kind, ids.shape) == (2, "done", (65,))
        process.stdin.close()
        said = process.stderr.read().decode()
        assert "written: [] guard: True torch: False" in said
    finally:
        process.kill()
        process.wait(10)


def test_the_switch_of_the_tests_is_off():
    assert os.environ[client.SWITCH] == "off" and not client.possible(Settings())
