"""llama.cpp's server started and stopped by TASlation itself (`taslation.llama_server`, not yet used by the app), with
fakes under it: no process is started, stopped or reprioritised, and no server is asked but a fake one of this test's
own on an ephemeral port of 127.0.0.1. The command line (GPU, processor, chat, plain, the full window; every spelling
from the one table; nothing that fetches; 127.0.0.1 alone), the child's environment (scrubbed; the CUDA backend in a
subfolder), where the program and its backend are found, serving (start, reuse, another launch, cancel, a server that
loads, dies or never answers), revive and restart, the idle timer, the yielding of the backlog's work, the record of
the servers TASlation started (adoption after a crash, a server another TASlation uses, two engines of one process,
the end), and the log's line that says no GPU was found."""
from __future__ import annotations

import contextlib
import http.server
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
from conftest import windows_only, windows_part

from taslation import llama_server as ls
from taslation.llama_server import (BELOW_NORMAL_PRIORITY_CLASS as BELOW, CODE_EXITED, CODE_NO_ANSWER,
                                    CODE_NO_ENGINE, CODE_NO_MODEL, CODE_NOT_STARTED, FLAGS, IDLE_PRIORITY_CLASS as IDLE,
                                    IN_USE, KEPT, NEVER_PASSED, NORMAL_PRIORITY_CLASS as NORMAL, STOPPED, Engine,
                                    EngineFailed, Launch, ProcessInfo, child_env, find_backend, find_engine,
                                    finish_all, gpu_missing_in, port_of)

ME = os.getpid()
MODEL_ID = "taslation-plamo3-translate-2b"
OTHER = (39001, 7)  # another TASlation's process, running
REAL_HEALTH = ls.health
REAL_FREE_PORT = ls._free_port
REAL_SPAWN = ls._spawn  # (conftest refuses it and the stop during a test; the fake machine's tests put them back)
REAL_STOP = ls.stop_server
REAL_ASK = ls.ask_to_stop
NO_GPU_LINE = b"warning: no usable GPU found, --gpu-layers option will be ignored\r\n"


class Clock:
    """The engine's clock, moved by hand (*step*: moved by so much at every look as well)."""

    def __init__(self, step: float = 0.0):
        self.now = 1000.0
        self.step = step

    def __call__(self) -> float:
        self.now += self.step
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class FakeProc:
    """What `subprocess.Popen` gives back: a server process of the `Machine`'s."""

    def __init__(self, machine: "Machine", pid: int):
        self.machine = machine
        self.pid = pid
        self.returncode: int | None = None

    def poll(self):
        if self.pid in self.machine.procs:
            return None
        if self.returncode is None:
            self.returncode = self.machine.exit_code
        return self.returncode

    def terminate(self):
        self.machine.end(self.pid)

    def wait(self, timeout=None):
        return self.poll()


class Machine:
    """This computer as the module sees it: the processes running (number -> program and start time: this one among
    them), the servers started (address -> process, what /health answers at each look, after how many looks it
    ends), what was done to stop them, their priority classes, and what a server writes to its log as it starts."""

    def __init__(self):
        self.procs: dict[int, ProcessInfo] = {ME: ProcessInfo(sys.executable, 1)}
        self.clock = 1000
        self.started: list[tuple[list[str], dict]] = []
        self.pids: list[int] = []
        self.error: OSError | None = None
        self.tries = 0
        self.plan = ["down", "loading", "ok"]  # what a server started answers at its looks, the last one repeated
        self.dies_after: int | None = None  # looks after which a server started ends
        self.exit_code = 3
        self.servers: dict[str, dict] = {}
        self.looks: dict[str, int] = {}
        self.log_text = b""
        self.obeys = True  # a server sent the Ctrl+Break ends
        self.killable = True
        self.asked: list[int] = []
        self.asked_as: list[tuple[int, int | None]] = []  # (pid, the start the request named)
        self.terminated: list[int] = []
        self.classes: dict[tuple[int, int], int] = {}
        self.sets: list[tuple[tuple[int, int], int]] = []
        self.port = 50000
        self.first_look = threading.Event()

    def popen(self, args, **options):
        self.tries += 1
        if self.error is not None:
            raise self.error
        self.started.append((list(args), options))
        self.clock += 1
        pid = 40000 + self.clock
        self.procs[pid] = ProcessInfo(str(args[0]), self.clock)
        self.pids.append(pid)
        out = options.get("stdout")
        if hasattr(out, "write") and self.log_text:
            out.write(self.log_text)
            out.flush()
        port = int(args[args.index(FLAGS["port"]) + 1])
        self.add_server(port, pid, list(self.plan), self.dies_after)
        return FakeProc(self, pid)

    def add_server(self, port: int, pid: int, plan: list[str], dies_after: int | None = None) -> str:
        url = f"http://127.0.0.1:{port}"
        self.servers[url] = {"pid": pid, "plan": plan, "dies_after": dies_after}
        self.looks[url] = 0
        self.classes.setdefault((pid, self.procs[pid].started), NORMAL)
        return url

    def spawn(self, exe: str) -> int:
        """A process running that the module did not start (another TASlation's server)."""
        self.clock += 1
        pid = 40000 + self.clock
        self.procs[pid] = ProcessInfo(exe, self.clock)
        return pid

    def health(self, url):
        self.first_look.set()
        server = self.servers.get(url)
        if server is None or server["pid"] not in self.procs:
            return "down"
        n = self.looks[url] = self.looks.get(url, 0) + 1
        if server["dies_after"] is not None and n > server["dies_after"]:
            self.end(server["pid"])
            return "down"
        plan = server["plan"]
        return plan[min(n - 1, len(plan) - 1)]

    def free_port(self) -> int:
        self.port += 1
        return self.port

    def info(self, pid):
        return self.procs.get(pid)

    def end(self, pid):
        self.procs.pop(pid, None)

    def ask(self, pid, started=None):
        self.asked.append(pid)
        self.asked_as.append((pid, started))
        info = self.procs.get(pid)
        delivered = info is not None and (started is None or info.started == started)
        if delivered and self.obeys:
            self.end(pid)
        return delivered

    def wait(self, pid, started, seconds):
        info = self.procs.get(pid)
        return info is None or info.started != started

    def terminate(self, pid, started):
        info = self.procs.get(pid)
        if info is None or info.started != started:
            return False
        self.terminated.append(pid)
        if self.killable:
            self.end(pid)
        return True

    @contextlib.contextmanager
    def pinned(self, pid, started):
        info = self.procs.get(pid)
        yield info is not None and info.started == started

    def get_class(self, pid, started):
        return self.classes.get((pid, started)) if pid in self.procs else None

    def set_class(self, pid, started, value):
        if (pid, started) not in self.classes or pid not in self.procs:
            return False
        self.sets.append(((pid, started), value))
        self.classes[(pid, started)] = value
        return True


@pytest.fixture(autouse=True)
def machine(monkeypatch):
    m = Machine()
    monkeypatch.setattr(ls, "_spawn", REAL_SPAWN)  # (over the fake Popen below)
    monkeypatch.setattr(ls, "stop_server", REAL_STOP)  # (over the fake stop and termination below)
    monkeypatch.setattr(ls.subprocess, "Popen", m.popen)
    monkeypatch.setattr(ls, "process_info", m.info)
    monkeypatch.setattr(ls, "descendants", lambda pid, started: [])
    monkeypatch.setattr(ls, "ask_to_stop", m.ask)
    monkeypatch.setattr(ls, "wait_exit", m.wait)
    monkeypatch.setattr(ls, "terminate", m.terminate)
    monkeypatch.setattr(ls, "pinned", m.pinned)
    monkeypatch.setattr(ls, "priority_class", m.get_class)
    monkeypatch.setattr(ls, "set_priority_class", m.set_class)
    monkeypatch.setattr(ls, "health", m.health)
    monkeypatch.setattr(ls, "_free_port", m.free_port)
    monkeypatch.setattr(ls, "small_gpu", lambda: True)  # (never this computer's NVML)
    monkeypatch.setattr(ls, "_register_exit", lambda: None)  # (nothing of a test's is stopped at the exit)
    monkeypatch.setattr(ls, "LOAD_WAIT_S", 5.0)
    monkeypatch.setattr(ls, "POLL_S", 0.001)
    yield m
    for engine in list(ls._engines):  # (forgotten, never stopped: their processes are the fake's)
        engine._closing.set()
        engine._clear()
        ls._live_tokens.discard(engine._token)
        ls._engines.discard(engine)


@pytest.fixture
def app(tmp_path):
    """An app folder with the program in ``engine``, two model files and a state folder."""
    exe = tmp_path / "app" / "engine" / ls.EXE_NAME
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"")
    models = tmp_path / "models"
    models.mkdir()
    for name in ("plamo.gguf", "qwen.gguf"):
        (models / name).write_bytes(b"")
    state = tmp_path / "state"
    state.mkdir()
    return {"exe": exe, "plamo": models / "plamo.gguf", "qwen": models / "qwen.gguf", "state": state}


def plamo(app, **changes) -> Launch:
    return Launch.make(app["plamo"], MODEL_ID, changes.pop("ctx", 4096), changes.pop("gpu", True), **changes)


def engine_of(app, clock=None, **kwargs) -> Engine:
    return Engine(app["state"], app["exe"], clock=clock or Clock(), idle_thread=False, **kwargs)


def record(app) -> list[dict]:
    path = app["state"] / ls.RECORD_FILE
    return json.loads(path.read_text("utf-8"))["servers"] if path.is_file() else []


def write_record(app, entries: list[dict]) -> None:
    (app["state"] / ls.RECORD_FILE).write_text(json.dumps({"servers": entries}), "utf-8")


def left_server(machine: Machine, app, launch: Launch, users: list[dict], plan=("ok",), log="engine.log") -> dict:
    """A server some TASlation started and recorded, running: its record entry."""
    pid = machine.spawn(str(app["exe"]))
    port = machine.free_port()
    url = machine.add_server(port, pid, list(plan))
    return {"pid": pid, "exe": str(app["exe"]), "started": machine.procs[pid].started, "url": url,
            "launch": launch.at(port).to_record(), "log": log, "gpu_missing": None, "users": users}


# ------------------------------------------------------------------ the command line
def test_the_command_line_on_the_gpu_for_plamo(app):
    launch = plamo(app).at(50123)
    assert launch.kv_cache == "q8_0" and launch.full_window and launch.cache_ram_mib == 256  # (a small GPU)
    assert launch.args(app["exe"]) == [
        str(app["exe"]), "-m", str(app["plamo"]), "--alias", MODEL_ID, "--host", "127.0.0.1", "--port", "50123",
        "-c", "4096", "-np", "1", "-ngl", "99", "-fa", "on", "-ctk", "q8_0", "-ctv", "q8_0", "--swa-full",
        "--cache-ram", "256", "--no-ui", "--no-slots", "--offline", "-lv", "3"]


def test_the_command_line_on_the_processor_for_the_chat_model_without_the_full_window(app):
    launch = Launch.make(app["qwen"], "taslation-qwen", 8192, False, chat=True, full_window=False).at(50124)
    assert launch.kv_cache == "f16" and launch.cache_ram_mib == 0  # (the processor: no small GPU's rule)
    args = launch.args(app["exe"])
    assert args[args.index("-ngl") + 1] == "0" and args[args.index("-dev") + 1] == "none"
    assert args[args.index("-ctk") + 1] == args[args.index("-ctv") + 1] == "f16"
    assert "--swa-full" not in args and args[args.index("--cache-ram") + 1] == "0"
    assert args[-3:] == ["--jinja", "--reasoning-format", "none"]


def test_a_large_gpu_gets_llama_server_s_own_kv_cache_and_plamo_no_chat_template(app, monkeypatch):
    monkeypatch.setattr(ls, "small_gpu", lambda: False)
    launch = plamo(app).at(50125)
    args = launch.args(app["exe"])
    assert launch.kv_cache == "f16" and "-dev" not in args and "--jinja" not in args
    assert "--reasoning-format" not in args


def test_every_spelling_comes_from_the_one_table(app, monkeypatch):
    for launch in (plamo(app), plamo(app, gpu=False, chat=True), plamo(app, full_window=False)):
        args = launch.at(50126).args(app["exe"])
        flags = [a for i, a in enumerate(args[1:], 1) if a.startswith("-") and args[i - 1] not in ("-m", "--alias")]
        assert set(flags) <= set(FLAGS.values())
    monkeypatch.setitem(FLAGS, "no_ui", "--no-webui")  # (an upstream rename followed in the table alone)
    assert "--no-webui" in plamo(app).at(50126).args(app["exe"])


def test_no_flag_that_fetches_and_127_0_0_1_alone(app, monkeypatch):
    for launch in (plamo(app), plamo(app, gpu=False, chat=True)):
        args = launch.at(50127).args(app["exe"])
        assert not set(args) & NEVER_PASSED and not any(a.endswith("-default") for a in args)
        assert args[args.index("--host") + 1] == "127.0.0.1" and args.count("--host") == 1
        assert "--offline" in args and "--no-slots" in args
    for wrong in ("--hf-repo", "--model-url", "--gpt-oss-20b-default", "--slot-save-path", "--log-prompts-dir",
                  "--cache-disk", "-cdisk", "--service-sock", "--chat-input-special"):  # (the last four: new upstream)
        monkeypatch.setitem(FLAGS, "offline", wrong)  # (a table changed for the worse is refused)
        with pytest.raises(ValueError):
            plamo(app).at(50127).args(app["exe"])


def test_what_a_launch_refuses(app):
    with pytest.raises(ValueError):
        plamo(app).at(11434)  # (Ollama's port: never)
    with pytest.raises(ValueError):
        plamo(app).args(app["exe"])  # (no port yet)
    for model_id in ("a,b", "two words", "-m", ""):
        with pytest.raises(ValueError):
            Launch.make(app["plamo"], model_id, 4096, True)
    with pytest.raises(ValueError):
        plamo(app, ctx=0)
    with pytest.raises(ValueError):
        plamo(app, kv_cache="q9_9")


def test_launches_are_equal_whatever_their_port_and_differ_by_model_context_and_device(app):
    a = plamo(app)
    assert a == a.at(50001) and a.fits(a.at(50001)) and not a.at(50002).fits(a.at(50001))
    assert a != plamo(app, ctx=8192) and a != plamo(app, gpu=False) and a != plamo(app, full_window=False)
    assert a != Launch.make(app["qwen"], MODEL_ID, 4096, True)
    again = Launch.from_record(a.at(50003).to_record())
    assert again == a and again.port == 50003
    assert Launch.from_record({"model": "x"}) is None and Launch.from_record("x") is None


# ------------------------------------------------------------------ the environment
def test_the_child_s_environment_is_scrubbed_and_names_the_backend_in_a_subfolder(tmp_path):
    exe = tmp_path / "engine" / ls.EXE_NAME
    dll = tmp_path / "engine" / "cuda_v13" / ls.BACKEND_DLL
    base = {"LLAMA_ARG_CACHE_RAM": "8192", "LLAMA_ARG_SWA_FULL": "0", "LLAMA_API_KEY": "k", "LLAMA_CACHE": "c",
            "OLLAMA_HOST": "0.0.0.0", "OLLAMA_NO_CLOUD": "1", "HF_TOKEN": "t", "HF_HUB_OFFLINE": "1",
            "HUGGINGFACE_HUB_CACHE": "h", "HUGGING_FACE_HUB_TOKEN": "t", "ggml_backend_path": "C:/old/ggml-cuda.dll",
            "Path": r"C:\Windows", "SYSTEMROOT": r"C:\Windows", "CUDA_PATH": r"C:\CUDA"}
    env = child_env(exe, True, base, backend=dll, platform="win32")
    assert env == {"Path": str(dll.parent) + os.pathsep + r"C:\Windows", "SYSTEMROOT": r"C:\Windows",
                   "CUDA_PATH": r"C:\CUDA", "GGML_BACKEND_PATH": str(dll)}
    assert child_env(exe, False, base, backend=dll, platform="win32") == {
        "Path": r"C:\Windows", "SYSTEMROOT": r"C:\Windows", "CUDA_PATH": r"C:\CUDA"}  # (the processor: no backend)
    beside = child_env(exe, True, base, backend=exe.parent / ls.BACKEND_DLL, platform="win32")
    assert "GGML_BACKEND_PATH" not in beside and beside["Path"] == r"C:\Windows"  # (found by llama.cpp itself)


def test_on_linux_and_the_bsds_the_server_s_folder_comes_first_for_its_libraries():
    """The libraries of llama.cpp's builds for Linux lie beside the program: its folder first on LD_LIBRARY_PATH (the
    run path, where a build has one, names the very same folder), what was there kept after it. Windows and macOS get
    no such variable, and a folder the variable cannot name (a colon in it) is left to the run path."""
    exe = "/home/reader/.local/share/taslation/engine/llama-server"
    base = {"PATH": "/usr/bin", "LLAMA_ARG_CACHE_RAM": "1"}
    for platform in ("linux", "freebsd14", "openbsd7"):
        env = child_env(exe, False, base, platform=platform)
        assert env == {"PATH": "/usr/bin", "LD_LIBRARY_PATH": "/home/reader/.local/share/taslation/engine"}, platform
    kept = child_env(exe, False, {"LD_LIBRARY_PATH": "/opt/cuda/lib64:/opt/x"}, platform="linux")
    assert kept == {"LD_LIBRARY_PATH": "/home/reader/.local/share/taslation/engine:/opt/cuda/lib64:/opt/x"}
    assert child_env(exe, False, {"LD_LIBRARY_PATH": ""}, platform="linux")["LD_LIBRARY_PATH"] == (
        "/home/reader/.local/share/taslation/engine")  # (no empty entry added: that one would be the working folder)
    for platform in ("win32", "darwin"):
        assert child_env(exe, False, base, platform=platform) == {"PATH": "/usr/bin"}, platform
    assert ls.library_path("/srv/a:b/llama-server", None, "linux") is None
    assert ls.library_path("/srv/engine/llama-server", "/x", "linux") == "/srv/engine:/x"
    assert ls.library_path("/srv/engine/llama-server", None, "darwin") is None


def test_the_child_s_environment_is_this_process_s_without_the_variables(monkeypatch, tmp_path):
    monkeypatch.setenv("LLAMA_ARG_CACHE_RAM", "8192")  # (what an older install.ps1 left for the user)
    monkeypatch.setenv("OLLAMA_KV_CACHE_TYPE", "q8_0")
    monkeypatch.setenv("TASLATION_TEST_KEPT", "1")
    env = child_env(tmp_path / ls.EXE_NAME, True)  # (no backend: none found)
    assert "LLAMA_ARG_CACHE_RAM" not in env and "OLLAMA_KV_CACHE_TYPE" not in env and "GGML_BACKEND_PATH" not in env
    assert env["TASLATION_TEST_KEPT"] == "1"


# ------------------------------------------------------------------ where the program is
def touch(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"")
    return path


def test_the_program_is_found_beside_or_in_a_subfolder_of_engine(tmp_path):
    app = tmp_path / "app"
    assert find_engine(None) is None and find_engine(app) is None  # (no engine folder)
    (app / "engine").mkdir(parents=True)
    assert find_engine(app) is None
    late = touch(app / "engine" / "llama-b9-bin-win-cuda-x64" / ls.EXE_NAME)
    touch(app / "engine" / "z" / "deep" / ls.EXE_NAME)
    assert find_engine(app) == late  # (the shallowest)
    early = touch(app / "engine" / "llama-b1-bin-win-cpu-x64" / ls.EXE_NAME)
    assert find_engine(app) == early  # (then by name)
    flat = touch(app / "engine" / ls.EXE_NAME)
    assert find_engine(app) == flat
    too_deep = tmp_path / "other"
    touch(too_deep / "engine" / "a" / "b" / "c" / "d" / ls.EXE_NAME)
    assert find_engine(too_deep) is None  # (at most three folders down)


def test_a_setting_names_the_program_or_its_folder(tmp_path):
    exe = touch(tmp_path / "elsewhere" / ls.EXE_NAME)
    assert find_engine(tmp_path / "app", exe) == exe
    assert find_engine(tmp_path / "app", exe.parent) == exe
    assert find_engine(tmp_path / "app", tmp_path / "missing.exe") is None


def test_the_cuda_backend_is_found_beside_the_program_or_in_the_newest_subfolder(tmp_path):
    exe = touch(tmp_path / "engine" / ls.EXE_NAME)
    assert find_backend(exe) is None
    touch(tmp_path / "engine" / "cuda_v12" / ls.BACKEND_DLL)
    v13 = touch(tmp_path / "engine" / "cuda_v13" / ls.BACKEND_DLL)
    assert find_backend(exe) == v13
    beside = touch(tmp_path / "engine" / ls.BACKEND_DLL)
    assert find_backend(exe) == beside


@windows_part("CUDA's library names of Windows (cudart64_13.dll)")
def test_the_cuda_a_backend_was_built_for_is_read_from_its_libraries_names_alone(tmp_path):
    backend = touch(tmp_path / "engine" / "ggml-cuda.dll")
    assert ls.backend_cuda(None) == "" and ls.backend_cuda(backend) == ""  # (none beside it: not known)
    touch(tmp_path / "engine" / "cudart64_110.dll")  # (CUDA 11's name: three digits, not taken)
    assert ls.backend_cuda(backend) == ""
    touch(tmp_path / "engine" / "cudart64_13.dll")
    touch(tmp_path / "engine" / "CUBLAS64_13.DLL")
    touch(tmp_path / "engine" / "cublasLt64_13.dll")  # (not one of the two names: never counted)
    assert ls.backend_cuda(backend) == "13"
    touch(tmp_path / "engine" / "cublas64_12.dll")  # (two majors: nothing is guessed)
    assert ls.backend_cuda(backend) == ""


def test_the_installed_release_is_the_installer_s_stamp_beside_the_program_or_at_the_engine_folder_s_top(tmp_path):
    app = tmp_path / "app"
    flat = touch(app / "engine" / ls.EXE_NAME)
    assert ls.installed_release(None) == ("", "") and ls.installed_release(flat, app) == ("", "")
    (app / "engine" / ls.STAMP_FILE).write_text('{"tag": "b2", "variant": "cuda", "files": []}', "utf-8")
    assert ls.installed_release(flat, app) == ("b2", "cuda") and ls.installed_release(flat) == ("b2", "cuda")
    nested = touch(app / "engine" / "llama-b2-bin-win" / ls.EXE_NAME)  # (a ZIP unpacked into its own folder)
    assert ls.installed_release(nested, app) == ("b2", "cuda") and ls.installed_release(nested) == ("", "")
    elsewhere = touch(tmp_path / "own" / ls.EXE_NAME)  # (a setting's program outside the engine folder)
    assert ls.installed_release(elsewhere, app) == ("", "")
    (app / "engine" / ls.STAMP_FILE).write_text("{not json", "utf-8")
    assert ls.installed_release(flat, app) == ("", "")
    (app / "engine" / ls.STAMP_FILE).write_text('{"tag": 12, "variant": "cpu"}', "utf-8")
    assert ls.installed_release(flat, app) == ("", "cpu")


def test_the_pinned_release_is_the_pin_file_s_tag(tmp_path):
    assert ls.pinned_release(None) == "" and ls.pinned_release(tmp_path) == ""
    (tmp_path / ls.PIN_FILE).write_text('{"tag": "b2", "variants": {}}', "utf-8")
    assert ls.pinned_release(tmp_path) == "b2"
    (tmp_path / ls.PIN_FILE).write_text('["b2"]', "utf-8")
    assert ls.pinned_release(tmp_path) == ""


# ------------------------------------------------------------------ health and ports
class _Health(http.server.BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802 - http.server's name
        codes = self.server.codes
        self.server.asked.append(self.path)
        code = codes.pop(0) if len(codes) > 1 else codes[0]
        self.send_response(code)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, *_args):
        pass


def test_health_says_loading_then_ok_and_asks_127_0_0_1_alone():
    server = http.server.HTTPServer(("127.0.0.1", 0), _Health)
    server.codes, server.asked = [503, 200, 500], []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.server_address[1]
    url = f"http://127.0.0.1:{port}"
    try:
        assert [REAL_HEALTH(url), REAL_HEALTH(url), REAL_HEALTH(url)] == ["loading", "ok", "down"]
        assert server.asked == ["/health"] * 3
        assert REAL_HEALTH(f"http://localhost:{port}") == "down"  # (not 127.0.0.1: never asked)
        assert REAL_HEALTH(None) == "down" and REAL_HEALTH("http://127.0.0.1:11434") == "down"
        assert server.asked == ["/health"] * 3
    finally:
        server.shutdown()
        server.server_close()
    assert REAL_HEALTH(url) == "down"  # (nothing listens)


def test_ports_of_127_0_0_1_alone_and_never_11434():
    assert port_of("http://127.0.0.1:50001") == 50001
    for url in ("http://localhost:50001", "http://127.0.0.1:11434", "https://127.0.0.1:50001", "http://10.0.0.1:5",
                "http://127.0.0.1", "nonsense", None):
        assert port_of(url) is None
    port = REAL_FREE_PORT()  # (an ephemeral port of 127.0.0.1, bound and let go at once)
    assert 0 < port < 65536 and port != 11434


# ------------------------------------------------------------------ serving
def test_a_server_is_started_waited_for_and_recorded(app, machine, monkeypatch):
    monkeypatch.setenv("LLAMA_ARG_CACHE_RAM", "8192")
    statuses, starting = [], []
    engine = engine_of(app, on_status=statuses.append, on_starting=lambda: starting.append(1))
    launch = plamo(app)
    assert engine.serve(launch) == "http://127.0.0.1:50001"
    assert statuses == ["starting", "loading", "ready"] and starting == [1]
    (args, options), = machine.started
    assert args == launch.at(50001).args(app["exe"])
    assert options["cwd"] == str(app["exe"].parent) and options["shell"] is False
    assert options["stdin"] == subprocess.DEVNULL and options["stderr"] == subprocess.STDOUT
    assert Path(options["stdout"].name) == app["state"] / "engine.log"
    assert "LLAMA_ARG_CACHE_RAM" not in options["env"]
    if sys.platform == "win32":
        assert options["creationflags"] == subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    assert engine.url == "http://127.0.0.1:50001" and engine.port == 50001 and engine.launch == launch
    assert engine.launch.port == 50001 and engine.own_pid == machine.pids[0] and engine.started_s is not None
    entry, = record(app)
    assert entry["pid"] == machine.pids[0] and entry["url"] == engine.url and entry["log"] == "engine.log"
    assert Launch.from_record(entry["launch"]) == launch
    assert entry["users"] == [{"pid": ME, "started": 1, "engine": engine._token}]
    assert engine.setup() == ls.EngineSetup(MODEL_ID, 4096, "q8_0", True, 256, True, False, False)


def test_the_backend_in_a_subfolder_is_named_for_the_gpu_only(app, machine):
    dll = touch(app["exe"].parent / "cuda_v13" / ls.BACKEND_DLL)
    engine = engine_of(app)
    engine.serve(plamo(app))
    assert machine.started[-1][1]["env"]["GGML_BACKEND_PATH"] == str(dll)
    engine.serve(plamo(app, gpu=False))
    assert "GGML_BACKEND_PATH" not in machine.started[-1][1]["env"]


def test_the_running_server_is_reused_for_an_equal_launch(app, machine):
    engine = engine_of(app)
    url = engine.serve(plamo(app))
    assert engine.serve(plamo(app)) == url and len(machine.started) == 1
    assert engine.serve(plamo(app).at(50001)) == url and len(machine.started) == 1  # (its own port named)


@pytest.mark.parametrize("other", [dict(ctx=8192), dict(gpu=False), dict(full_window=False)])
def test_another_launch_stops_the_server_and_starts_one_for_it(app, machine, other):
    engine = engine_of(app)
    first = engine.serve(plamo(app))
    second = engine.serve(plamo(app, **other))
    assert second != first and len(machine.started) == 2 and machine.asked == [machine.pids[0]]
    assert [e["pid"] for e in record(app)] == [machine.pids[1]] and engine.launch == plamo(app, **other)


def test_another_model_stops_the_server_too(app, machine):
    engine = engine_of(app)
    engine.serve(plamo(app))
    engine.serve(Launch.make(app["qwen"], "taslation-qwen", 4096, True, chat=True))
    assert machine.asked == [machine.pids[0]] and len(machine.started) == 2


class CancelAfter:
    """A cancel (as the backlog's and a line stream's: ``is_set`` and ``wait``) that is set at its *n*-th wait."""

    def __init__(self, n: int):
        self.n = n
        self.flag = False

    def is_set(self) -> bool:
        return self.flag

    def wait(self, timeout=None) -> bool:
        self.n -= 1
        self.flag = self.flag or self.n <= 0
        return self.flag


def test_a_cancelled_wait_leaves_the_server_loading_for_the_next_call(app, machine):
    machine.plan = ["loading"]
    engine = engine_of(app)
    assert engine.serve(plamo(app), CancelAfter(3)) is None
    pid, = machine.pids
    assert pid in machine.procs and not machine.asked and record(app)[0]["pid"] == pid
    machine.servers[engine.url]["plan"] = ["ok"]
    assert engine.serve(plamo(app)) == "http://127.0.0.1:50001" and len(machine.started) == 1
    ready = threading.Event()
    ready.set()
    assert engine_of(app).serve(plamo(app, ctx=1024), ready) is None and len(machine.started) == 1  # (set before)


def test_a_server_that_dies_while_loading_fails_with_its_exit_code(app, machine):
    machine.plan, machine.dies_after = ["loading"], 2
    statuses = []
    engine = engine_of(app, on_status=statuses.append)
    with pytest.raises(EngineFailed) as failed:
        engine.serve(plamo(app))
    assert failed.value.code == CODE_EXITED and failed.value.detail == "3"
    assert statuses[-1] == "failed" and record(app) == [] and engine.url is None


LOADER_LINE = (b"llama-server: error while loading shared libraries: libgomp.so.1: cannot open shared object file: "
               b"No such file or directory\n")  # (glibc's ld.so, Linux: the program ends with 127 before it runs)


def test_a_library_of_the_system_s_missing_is_named_and_judges_nothing_of_the_gpu(app, machine):
    machine.plan, machine.dies_after, machine.log_text = ["down"], 1, LOADER_LINE
    with pytest.raises(EngineFailed) as failed:
        engine_of(app).serve(plamo(app))  # (asked for the GPU: the processor is not tried, the GPU not marked)
    assert (failed.value.code, failed.value.detail) == (ls.CODE_NO_LIBRARY, "libgomp.so.1")
    assert ls.gpu_unusable() is None and machine.tries == 1
    assert "libgomp" not in str(EngineFailed(ls.CODE_EXITED, "127"))


def test_the_loader_s_line_names_the_library_and_nothing_else_does(tmp_path):
    log = tmp_path / "engine.log"
    assert ls.missing_library(None) == "" and ls.missing_library(log) == ""  # (no log)
    log.write_bytes(LOADER_LINE)
    assert ls.missing_library(log) == "libgomp.so.1"
    log.write_bytes(b"/opt/x/llama-server: error while loading shared libraries: libssl.so.3: cannot open shared "
                    b"object file: No such file or directory\r\n")
    assert ls.missing_library(log) == "libssl.so.3"
    for other in (b"load_backend: loaded CPU backend\n", b"error while loading shared libraries: /a/b c: cannot open "
                  b"shared object file\n", b"error while loading shared libraries: libx.so.1: wrong ELF class\n"):
        log.write_bytes(other)
        assert ls.missing_library(log) == "", other  # (no name of a file alone: nothing named)


def test_a_server_that_never_answers_is_stopped(app, machine):
    machine.plan = ["loading"]
    engine = engine_of(app, clock=Clock(step=1.0))
    with pytest.raises(EngineFailed) as failed:
        engine.serve(plamo(app))
    assert failed.value.code == CODE_NO_ANSWER and machine.asked == machine.pids and record(app) == []


def test_no_program_no_model_and_a_refused_start(app, machine):
    with pytest.raises(EngineFailed) as failed:
        Engine(app["state"], None, idle_thread=False).serve(plamo(app))
    assert failed.value.code == CODE_NO_ENGINE
    with pytest.raises(EngineFailed) as failed:
        Engine(app["state"], app["exe"].parent / "missing.exe", idle_thread=False).serve(plamo(app))
    assert failed.value.code == CODE_NO_ENGINE
    with pytest.raises(EngineFailed) as failed:
        engine_of(app).serve(Launch.make(app["plamo"].parent / "missing.gguf", MODEL_ID, 4096, True))
    assert failed.value.code == CODE_NO_MODEL and machine.tries == 0
    machine.error = OSError("refused")
    with pytest.raises(EngineFailed) as failed:
        engine_of(app).serve(plamo(app))
    assert failed.value.code == CODE_NOT_STARTED and failed.value.detail == "OSError"


def test_the_log_is_made_anew_at_each_start_and_a_gpu_launch_that_found_none_is_served_on_the_processor(app, machine):
    (app["state"] / "engine.log").write_bytes(b"what the last server wrote\n")
    engine = engine_of(app)
    engine.serve(plamo(app))
    assert (app["state"] / "engine.log").read_bytes() == b"" and engine.gpu_missing is False
    machine.log_text = b"load_backend: loaded CPU backend\r\n" + NO_GPU_LINE
    engine.serve(plamo(app, ctx=2048))  # (it answers, on the processor: let go, and the processor's launch served)
    assert ls.gpu_unusable() == ls.GPU_MISSING_TEXT and machine.tries == 3 and machine.asked == machine.pids[:2]
    assert engine.launch == plamo(app, ctx=2048).on_processor() and engine.setup().gpu is False
    assert engine.gpu_missing is False and record(app)[0]["gpu_missing"] is False
    assert engine.serving(plamo(app, ctx=2048))  # (the GPU's launch is the processor's now)
    engine.serve(plamo(app, ctx=2048))
    assert machine.tries == 3  # (no start on the GPU again)
    engine.serve(plamo(app))  # (another launch on the GPU: straight to the processor)
    assert machine.tries == 4 and engine.launch == plamo(app).on_processor()
    assert gpu_missing_in(None) is None and gpu_missing_in(app["state"] / "nothing.log") is None


VULKAN_NO_DEVICE = b"ggml_vulkan: No devices found.\r\n"  # (the words of `VULKAN_LOG`: not verified)
VULKAN_ERROR = b"0.00.512.100 E ggml_vulkan: Device memory allocation of size 268435456 failed.\r\n"


def test_the_vulkan_build_s_launch_on_the_gpu_names_no_backend_and_keeps_q8_0(app, machine, monkeypatch):
    (app["exe"].parent / ls.VULKAN_DLL).write_bytes(b"")
    monkeypatch.setattr(ls, "small_gpu", lambda: False)  # (no NVIDIA card's rule decides it)
    engine = engine_of(app)
    engine.serve(plamo(app, kind=ls.engine_kind(app["exe"])))
    (args, options), = machine.started
    assert "GGML_BACKEND_PATH" not in options["env"] and args[args.index("-ctk") + 1] == "q8_0"
    assert args[args.index("-ngl") + 1] == "99" and "-dev" not in args


def test_a_vulkan_launch_that_found_no_device_is_served_on_the_processor_with_the_line(app, machine):
    machine.log_text = b"load_backend: loaded Vulkan backend\r\n" + VULKAN_NO_DEVICE
    engine = engine_of(app)
    engine.serve(plamo(app, kind=ls.KIND_VULKAN))
    assert engine.launch == plamo(app, kind=ls.KIND_VULKAN).on_processor() and machine.tries == 2
    assert ls.gpu_unusable() == f"{ls.GPU_MISSING_TEXT} (ggml_vulkan: No devices found.)"
    assert not ls.driver_fault(ls.gpu_unusable())


def test_the_line_kept_for_a_server_without_a_device_says_the_driver_first(tmp_path):
    log = tmp_path / "engine.log"
    log.write_bytes(VULKAN_NO_DEVICE + VULKAN_ERROR + b"vk::createInstance: ErrorIncompatibleDriver\r\n" + NO_GPU_LINE)
    reason = ls.gpu_missing_reason(log)
    assert reason == f"{ls.GPU_MISSING_TEXT} (vk::createInstance: ErrorIncompatibleDriver)"
    assert ls.driver_fault_kind(reason) == ls.KIND_VULKAN
    log.write_bytes(VULKAN_NO_DEVICE + VULKAN_ERROR + NO_GPU_LINE)
    assert ls.gpu_missing_reason(log) == (f"{ls.GPU_MISSING_TEXT} (ggml_vulkan: Device memory allocation of size "
                                          "268435456 failed.)")
    assert gpu_missing_in(log) and ls.gpu_missing_in(tmp_path / "nothing.log") is None
    log.write_bytes(b"ggml_vulkan: Found 1 Vulkan devices:\r\nggml_vulkan: Found 0 Vulkan devices:\r\n")
    assert gpu_missing_in(log)  # (one of the "no_device" words, without the server's own line)
    log.write_bytes(b"ggml_vulkan: Found 10 Vulkan devices:\r\n")
    assert not gpu_missing_in(log)


def test_a_vulkan_launch_that_ends_with_a_vulkan_error_keeps_that_line(app, machine, monkeypatch):
    gpu_launches_die(machine, monkeypatch, b"load_backend: loaded Vulkan backend\r\n" + VULKAN_ERROR)
    engine = engine_of(app)
    engine.serve(plamo(app, kind=ls.KIND_VULKAN))
    assert ls.gpu_unusable() == "ggml_vulkan: Device memory allocation of size 268435456 failed."
    assert engine.launch == plamo(app, kind=ls.KIND_VULKAN).on_processor() and not ls.driver_fault(ls.gpu_unusable())


def test_the_vulkan_error_line_is_read_at_the_log_s_beginning_or_end_and_never_before_a_cuda_one(tmp_path,
                                                                                                monkeypatch):
    log = tmp_path / "engine.log"
    assert ls.vulkan_error_in(None) is None and ls.vulkan_error_in(tmp_path / "nothing.log") is None
    log.write_bytes(b"main: model loaded\r\n")
    assert ls.vulkan_error_in(log) is None
    monkeypatch.setattr(ls, "LOG_SCAN_BYTES", 160)
    log.write_bytes(b"x" * 159 + b"\n" + b"y" * 500 + b"\n" + VULKAN_ERROR)
    assert ls.vulkan_error_in(log) == "ggml_vulkan: Device memory allocation of size 268435456 failed."
    log.write_bytes(b"CUDA error: out of memory\r\n" + VULKAN_ERROR)  # (a CUDA build never prints the Vulkan words)
    assert ls.gpu_error_in(log) == "CUDA error: out of memory"


def test_a_gpu_launch_that_found_none_because_cuda_did_not_start_keeps_why(app, machine):
    """ggml's line when the CUDA runtime does not start (from ggml's source; not measured with this engine) goes with
    the reason: a driver older than the build is then the driver's matter (`driver_fault`, the window's dialog)."""
    init = (b"0.00.010.112 E ggml_cuda_init: failed to initialize CUDA: CUDA driver version is insufficient for CUDA "
            b"runtime version\r\n")
    machine.log_text = init + b"load_backend: loaded CPU backend\r\n" + NO_GPU_LINE
    engine = engine_of(app)
    engine.serve(plamo(app))
    reason = ls.gpu_unusable()
    assert reason == (f"{ls.GPU_MISSING_TEXT} (ggml_cuda_init: failed to initialize CUDA: CUDA driver version is "
                      "insufficient for CUDA runtime version)")
    assert ls.driver_fault(reason) and engine.launch == plamo(app).on_processor()


CUDA_LINE = (b"D:\\a\\llama.cpp\\ggml\\src\\ggml-cuda\\ggml-cuda.cu:97: CUDA error: the provided PTX was compiled with "
             b"an unsupported toolchain.")


def gpu_launches_die(machine, monkeypatch, log: bytes = b"") -> None:
    """A server started on the GPU ends at its first look at /health, having written *log*; one on the processor
    answers as usual and writes nothing."""
    real = machine.popen

    def popen(args, **options):
        gpu = args[args.index(FLAGS["gpu_layers"]) + 1] != "0"
        machine.dies_after = 1 if gpu else None
        machine.log_text = log if gpu else b""
        return real(args, **options)

    monkeypatch.setattr(ls.subprocess, "Popen", popen)


def test_the_first_cuda_error_line_of_a_log_is_found_at_its_beginning_or_at_its_end(tmp_path, monkeypatch):
    log = tmp_path / "engine.log"
    assert ls.gpu_error_in(None) is None and ls.gpu_error_in(tmp_path / "nothing.log") is None
    log.write_bytes(b"load_backend: loaded CUDA backend\r\n" + CUDA_LINE + b"\r\nCUDA error: a second one\r\n")
    assert ls.gpu_error_in(log) == CUDA_LINE.decode()
    log.write_bytes(b"main: model loaded\r\nsrv  update_slots: all slots are idle\r\n")
    assert ls.gpu_error_in(log) is None
    log.write_bytes(b"CUDA error: " + b"e" * 1000 + b"\n")
    assert len(ls.gpu_error_in(log)) == ls.GPU_ERROR_MOST
    monkeypatch.setattr(ls, "LOG_SCAN_BYTES", 160)  # (a long log: the error at its end, after a middle not read)
    log.write_bytes(b"x" * 159 + b"\n" + b"y" * 500 + b"\n" + CUDA_LINE + b"\n")
    assert ls.gpu_error_in(log) == CUDA_LINE.decode()
    log.write_bytes(b"x" * 159 + b"\n" + CUDA_LINE + b"\n" + b"y" * 500 + b"\n")  # (in the middle alone: not read)
    assert ls.gpu_error_in(log) is None


def test_the_cuda_error_line_that_says_the_cause_comes_before_the_one_that_names_the_error_alone(tmp_path):
    # as a driver too old for the build wrote it (2026-12-02): ggml's abort names the error, the logger the cause,
    # with the time and the level's letter first
    log = tmp_path / "engine.log"
    log.write_bytes(b"D:\\a\\llama.cpp\\llama.cpp\\ggml\\src\\ggml-cuda\\ggml-cuda.cu:116: CUDA error\r\n"
                    b"0.00.437.552 E CUDA error: the provided PTX was compiled with an unsupported toolchain.\r\n")
    assert ls.gpu_error_in(log) == "CUDA error: the provided PTX was compiled with an unsupported toolchain."
    log.write_bytes(b"D:\\a\\llama.cpp\\llama.cpp\\ggml\\src\\ggml-cuda\\ggml-cuda.cu:116: CUDA error\r\n")
    assert ls.gpu_error_in(log) == "D:\\a\\llama.cpp\\llama.cpp\\ggml\\src\\ggml-cuda\\ggml-cuda.cu:116: CUDA error"


def test_a_gpu_launch_that_ends_with_a_cuda_error_is_served_once_on_the_processor_for_the_session(app, machine,
                                                                                                 monkeypatch):
    gpu_launches_die(machine, monkeypatch, b"load_backend: loaded CUDA backend\r\n" + CUDA_LINE + b"\r\n")
    engine = engine_of(app)
    url = engine.serve(plamo(app))
    assert url == engine.url and engine.launch == plamo(app).on_processor() and machine.tries == 2
    assert ls.gpu_unusable() == CUDA_LINE.decode() and engine.failure is None
    assert [a[a.index("-ngl") + 1] for a, _ in machine.started] == ["99", "0"]
    assert (app["state"] / "engine.log").read_bytes() == b""  # (the processor's server's log, made anew)
    engine.serve(plamo(app, ctx=2048))
    other = engine_of(app)  # (another engine of the process: the GPU is not tried again either)
    other.serve(Launch.make(app["qwen"], "taslation-qwen", 4096, True, chat=True))
    assert machine.tries == 4 and all(a[a.index("-ngl") + 1] == "0" for a, _ in machine.started[2:])


def test_a_gpu_launch_that_ends_without_a_word_is_served_on_the_processor_and_a_processor_s_failure_is_raised(
        app, machine, monkeypatch):
    gpu_launches_die(machine, monkeypatch)
    engine = engine_of(app)
    engine.serve(plamo(app))
    assert ls.gpu_unusable() == "it ended during its start on the GPU (exit code 3)" and machine.tries == 2
    ls.forget_gpu_unusable()
    machine.plan = ["down"]
    monkeypatch.setattr(ls.subprocess, "Popen", machine.popen)
    machine.dies_after, machine.log_text = 1, b""
    with pytest.raises(EngineFailed) as failed:  # (on the processor: nothing to fall back to)
        engine_of(app).serve(plamo(app, gpu=False, ctx=2048))
    assert failed.value.code == CODE_EXITED and ls.gpu_unusable() is None


def test_a_gpu_launch_whose_processor_launch_fails_too_raises_that_failure(app, machine, monkeypatch):
    gpu_launches_die(machine, monkeypatch, CUDA_LINE + b"\n")
    machine.error = None
    engine = engine_of(app)
    real = ls.subprocess.Popen

    def popen(args, **options):
        if args[args.index("-ngl") + 1] == "0":
            raise OSError("refused")
        return real(args, **options)

    monkeypatch.setattr(ls.subprocess, "Popen", popen)
    with pytest.raises(EngineFailed) as failed:
        engine.serve(plamo(app))
    assert failed.value.code == CODE_NOT_STARTED and engine.failure is failed.value
    assert ls.gpu_unusable() == CUDA_LINE.decode()  # (the GPU still not tried again)


def test_a_gpu_server_that_ended_later_with_a_cuda_error_sends_the_next_serve_to_the_processor(app, machine):
    engine = engine_of(app)
    engine.serve(plamo(app))
    (app["state"] / "engine.log").write_bytes(b"srv  log_server_r: request: POST /completion\r\n" + CUDA_LINE + b"\n")
    machine.end(machine.pids[0])  # (it ended by itself, at its first computation)
    engine.serve(plamo(app))
    assert ls.gpu_unusable() == CUDA_LINE.decode() and engine.launch == plamo(app).on_processor()
    assert machine.tries == 2


def test_a_processor_launch_does_not_mark_the_gpu_and_a_missing_program_or_model_is_no_gpu_failure(app, machine,
                                                                                                    monkeypatch):
    gpu_launches_die(machine, monkeypatch, CUDA_LINE + b"\n")
    with pytest.raises(EngineFailed):
        engine_of(app).serve(Launch.make(app["plamo"].parent / "missing.gguf", MODEL_ID, 4096, True))
    with pytest.raises(EngineFailed):
        Engine(app["state"], None, idle_thread=False).serve(plamo(app))
    assert ls.gpu_unusable() is None and machine.tries == 0


def test_the_processor_s_launch_of_a_gpu_launch(app):
    launch = plamo(app).at(50200)
    cpu = launch.on_processor()
    assert cpu.gpu is False and cpu.kv_cache == "f16" and cpu.port == 0 and cpu.model == launch.model
    assert cpu.ctx == launch.ctx and cpu.full_window == launch.full_window and cpu == plamo(app, gpu=False)


def test_every_start_gets_a_key_of_its_own_in_its_environment_and_its_record(app, machine):
    engine = engine_of(app)
    engine.serve(plamo(app))
    first = engine.api_key
    assert first and machine.started[0][1]["env"][ls.API_KEY_ENV] == first and record(app)[0]["api_key"] == first
    assert first not in machine.started[0][0]  # (never on the command line, which other programs can read)
    engine.serve(plamo(app, ctx=2048))
    assert engine.api_key and engine.api_key != first
    joined = engine_of(app)  # (another engine of the process joins it, with its key)
    joined.serve(plamo(app, ctx=2048))
    assert joined.api_key == engine.api_key and machine.tries == 2


def test_a_request_under_way_keeps_the_idle_timer_from_stopping_the_server(app, machine):
    clock = Clock()
    engine = engine_of(app, clock=clock)
    engine.serve(plamo(app))
    engine.keep(0)
    with engine.busy():
        clock.advance(60)
        assert engine.idle_tick() is False and machine.asked == []
    clock.advance(1)
    assert engine.idle_tick() is True and machine.asked == machine.pids


# ------------------------------------------------------------------ revive and restart
def test_revive_starts_a_server_that_has_gone_and_tries_again_only_after_the_gap(app, machine):
    clock = Clock()
    engine = engine_of(app, clock=clock)
    assert engine.revive() is False and machine.tries == 0  # (nothing asked for yet)
    first = engine.serve(plamo(app))
    assert engine.revive() is True and machine.tries == 1  # (it answers: nothing done)
    machine.end(machine.pids[0])
    assert engine.revive() is True and engine.url != first and machine.tries == 2
    machine.end(machine.pids[1])
    machine.error = OSError("refused")
    assert engine.revive() is False and machine.tries == 3
    machine.error = None
    clock.advance(ls.RETRY_GAP_S - 1)
    assert engine.revive() is False and machine.tries == 3  # (no start in a loop)
    clock.advance(2)
    assert engine.revive() is True and machine.tries == 4


def test_restart_stops_and_starts_the_server_at_most_once_in_the_gap(app, machine):
    clock = Clock()
    engine = engine_of(app, clock=clock)
    told = []
    assert engine.restart(on_restarting=lambda: told.append(1)) is None and not told  # (nothing to restart)
    first = engine.serve(plamo(app))
    assert engine.restart(on_restarting=lambda: told.append(1)) is True and told == [1]
    assert machine.asked == [machine.pids[0]] and engine.url != first and len(machine.started) == 2
    clock.advance(ls.RESTART_GAP_S - 1)
    assert engine.restart(on_restarting=lambda: told.append(1)) is False and told == [1]
    clock.advance(2)
    machine.obeys = machine.killable = False
    assert engine.restart() is False  # (it would not stop)


def test_restart_carries_the_other_users_and_stops_their_server_too(app, machine):
    machine.procs[OTHER[0]] = ProcessInfo("C:/Python/python.exe", OTHER[1])
    other = {"pid": OTHER[0], "started": OTHER[1], "engine": "theirs"}
    entry = left_server(machine, app, plamo(app), [other])
    write_record(app, [entry])
    engine = engine_of(app)
    assert engine.serve(plamo(app)) == entry["url"] and not machine.started  # (joined)
    assert engine.restart() is True and machine.asked == [entry["pid"]]
    new, = record(app)
    assert new["pid"] == machine.pids[0] and new["users"][0] == other and len(new["users"]) == 2


# ------------------------------------------------------------------ the idle timer
def test_the_idle_timer_stops_the_server_and_the_next_request_starts_it_at_once(app, machine):
    clock = Clock()
    statuses = []
    engine = engine_of(app, clock=clock, on_status=statuses.append)
    engine.serve(plamo(app))
    assert engine.idle_tick() is False  # (no time set: never)
    engine.keep(300)
    clock.advance(299)
    assert engine.idle_tick() is False
    engine.touch()
    clock.advance(299)
    assert engine.idle_tick() is False
    clock.advance(2)
    assert engine.idle_tick() is True and machine.asked == [machine.pids[0]] and statuses[-1] == "idle"
    assert engine.url is None and record(app) == [] and engine.idle_tick() is False
    assert engine.revive() is True and len(machine.started) == 2  # (no gap: it was no failure)


@pytest.mark.parametrize("never", [None, -1])
def test_the_idle_timer_can_be_off(app, never):
    clock = Clock()
    engine = engine_of(app, clock=clock)
    engine.serve(plamo(app))
    engine.keep(never)
    clock.advance(10 ** 6)
    assert engine.idle_tick() is False and engine.url is not None


def test_an_idle_engine_leaves_a_server_another_taslation_uses_running(app, machine):
    machine.procs[OTHER[0]] = ProcessInfo("C:/Python/python.exe", OTHER[1])
    other = {"pid": OTHER[0], "started": OTHER[1], "engine": "theirs"}
    entry = left_server(machine, app, plamo(app), [other])
    write_record(app, [entry])
    clock = Clock()
    engine = engine_of(app, clock=clock)
    engine.serve(plamo(app))
    engine.keep(60)
    clock.advance(61)
    assert engine.idle_tick() is True and not machine.asked and record(app)[0]["users"] == [other]


def test_the_idle_thread_runs_while_a_time_is_set_and_ends_with_the_engine(app, monkeypatch):
    monkeypatch.setattr(ls, "IDLE_POLL_S", 0.01)
    engine = Engine(app["state"], app["exe"], clock=Clock())
    engine.serve(plamo(app))
    assert engine._idle_thread is None
    engine.keep(0)
    deadline = time.monotonic() + 5
    while engine.url is not None and time.monotonic() < deadline:
        time.sleep(0.01)
    assert engine.url is None
    engine.finish()
    engine._idle_thread.join(5)
    assert not engine._idle_thread.is_alive()


# ------------------------------------------------------------------ yielding
@windows_only
def test_the_backlog_s_requests_are_computed_one_class_lower_until_another_s(app, machine):
    engine = engine_of(app)
    engine.serve(plamo(app))
    server = (machine.pids[0], machine.procs[machine.pids[0]].started)
    with engine.asking_behind():
        assert machine.classes[server] == BELOW and engine.server_yields()
        engine.before_request()  # (the backlog's own request: it stays low)
        assert machine.classes[server] == BELOW
    assert machine.classes[server] == BELOW  # (not as the step ends: its request given up may compute on)
    engine.before_request()  # (the page on show's first request)
    assert machine.classes[server] == NORMAL and not engine.server_yields()
    engine.before_request(True)
    assert machine.classes[server] == BELOW
    engine.before_request(False)
    assert machine.classes[server] == NORMAL


@windows_only
def test_a_server_at_below_normal_yields_to_idle_and_one_at_idle_stays(app, machine):
    engine = engine_of(app)
    engine.serve(plamo(app))
    server = (machine.pids[0], machine.procs[machine.pids[0]].started)
    machine.classes[server] = BELOW
    engine.before_request(True)
    assert machine.classes[server] == IDLE
    engine.before_request(False)
    assert machine.classes[server] == BELOW
    machine.classes[server] = IDLE
    engine.before_request(True)
    assert machine.classes[server] == IDLE and not engine.server_yields()


@windows_only
def test_a_server_another_taslation_uses_is_not_lowered(app, machine):
    machine.procs[OTHER[0]] = ProcessInfo("C:/Python/python.exe", OTHER[1])
    entry = left_server(machine, app, plamo(app), [{"pid": OTHER[0], "started": OTHER[1], "engine": "theirs"}])
    write_record(app, [entry])
    engine = engine_of(app)
    engine.serve(plamo(app))
    engine.before_request(True)
    assert not machine.sets and not engine.server_yields()


@windows_only
def test_the_server_never_computes_above_normal(app, machine, monkeypatch):
    engine = engine_of(app)
    engine.serve(plamo(app))
    server = (machine.pids[0], machine.procs[machine.pids[0]].started)
    machine.classes[server] = ls.ABOVE_NORMAL_PRIORITY_CLASS
    assert engine.level() is True and machine.classes[server] == NORMAL
    assert engine.level() is False
    engine.before_request(True)
    machine.classes[server] = NORMAL  # (set back by someone else while it yields)
    assert engine.level() is True and machine.classes[server] == BELOW
    ran = []
    monkeypatch.setattr(Engine, "_soon", staticmethod(lambda work: ran.append(work())))
    engine.after_answer()
    engine.after_answer()  # (within LEVEL_GAP_S: no second look)
    assert len(ran) == 1


# ------------------------------------------------------------------ the record: adoption, others, the end
def test_a_server_a_crashed_taslation_left_with_this_launch_is_adopted(app, machine):
    entry = left_server(machine, app, plamo(app), [{"pid": 39999, "started": 3, "engine": "gone"}])
    write_record(app, [entry])
    engine = engine_of(app)
    assert engine.serve(plamo(app)) == entry["url"] and not machine.started
    assert engine.own_pid == entry["pid"] and engine.started_s is None
    assert record(app)[0]["users"] == [{"pid": ME, "started": 1, "engine": engine._token}]
    assert finish_all() == [STOPPED] and machine.asked == [entry["pid"]] and record(app) == []


def test_a_server_a_crashed_taslation_left_with_another_launch_is_ended(app, machine):
    entry = left_server(machine, app, plamo(app, ctx=1024), [])
    dead = left_server(machine, app, plamo(app), [])
    machine.end(dead["pid"])  # (and one that has ended since: dropped)
    write_record(app, [entry, dead])
    engine = engine_of(app)
    engine.serve(plamo(app))
    assert machine.asked == [entry["pid"]] and [e["pid"] for e in record(app)] == machine.pids


def test_a_server_another_taslation_uses_is_joined_or_left_alone(app, machine):
    machine.procs[OTHER[0]] = ProcessInfo("C:/Python/python.exe", OTHER[1])
    other = {"pid": OTHER[0], "started": OTHER[1], "engine": "theirs"}
    theirs = left_server(machine, app, plamo(app, ctx=1024), [other])
    write_record(app, [theirs])
    engine = engine_of(app)
    engine.serve(plamo(app))  # (another launch: started beside it, with a log of its own)
    assert not machine.asked and len(record(app)) == 2
    assert Path(machine.started[0][1]["stdout"].name).name == "engine-2.log"
    second = engine_of(app)
    assert second.serve(plamo(app, ctx=1024)) == theirs["url"] and len(machine.started) == 1  # (joined)
    assert second.stop() == IN_USE and not machine.asked
    assert next(e for e in record(app) if e["pid"] == theirs["pid"])["users"] == [other]


def test_a_joined_server_that_ends_while_loading_is_replaced_by_one_of_the_engine_s_own(app, machine):
    machine.procs[OTHER[0]] = ProcessInfo("C:/Python/python.exe", OTHER[1])
    entry = left_server(machine, app, plamo(app), [{"pid": OTHER[0], "started": OTHER[1], "engine": "theirs"}],
                        plan=("loading",))
    machine.servers[entry["url"]]["dies_after"] = 2
    write_record(app, [entry])
    engine = engine_of(app)
    assert engine.serve(plamo(app)) == "http://127.0.0.1:50002" and len(machine.started) == 1
    assert [e["pid"] for e in record(app)] == machine.pids


def test_a_joined_server_that_never_answers_is_left_to_the_taslation_that_uses_it(app, machine):
    machine.procs[OTHER[0]] = ProcessInfo("C:/Python/python.exe", OTHER[1])
    other = {"pid": OTHER[0], "started": OTHER[1], "engine": "theirs"}
    entry = left_server(machine, app, plamo(app), [other], plan=("loading",))
    write_record(app, [entry])
    engine = engine_of(app, clock=Clock(step=1.0))
    with pytest.raises(EngineFailed) as failed:
        engine.serve(plamo(app))
    assert failed.value.code == CODE_NO_ANSWER and not machine.asked and record(app)[0]["users"] == [other]


def test_two_engines_of_one_process_are_two_users(app, machine):
    a, b = engine_of(app), engine_of(app)
    a.serve(plamo(app))
    b.serve(plamo(app, gpu=False))
    assert not machine.asked and len(record(app)) == 2  # (b's look does not end a's server)
    assert b.serve(plamo(app)) == a.url and machine.asked == [machine.pids[1]]
    assert a.stop() == IN_USE and not machine.asked[1:]
    assert b.stop() == STOPPED and machine.asked == machine.pids[::-1] and record(app) == []


def test_finish_all_stops_what_this_process_started_and_keeps_what_would_not_stop(app, machine):
    engine = engine_of(app)
    engine.serve(plamo(app))
    machine.obeys = machine.killable = False
    assert finish_all() == [KEPT]
    entry, = record(app)
    assert entry["users"] == [] and machine.terminated == machine.pids
    assert engine.serve(plamo(app)) is None  # (ended: nothing served after it)
    machine.obeys = True
    later = engine_of(app)
    later.serve(plamo(app, gpu=False))  # (the next start's look ends it)
    assert machine.asked[-1] == entry["pid"] and [e["pid"] for e in record(app)] == [machine.pids[1]]


def test_the_end_says_what_came_of_a_server_let_go_of_before_it(app, machine):
    """A command that lets its translator go before its end (`Pipeline.release_translator`, `taslation translate`):
    the end has no server to let go of and says what came of that one (the install check reads the line); a server
    served again and let go of at the end says its own, and one that ended by itself says nothing."""
    engine = engine_of(app)
    engine.serve(plamo(app))
    assert engine.stop() == STOPPED and record(app) == []
    assert finish_all() == [STOPPED] and machine.asked == machine.pids[:1]  # (nothing asked to stop twice)
    again = engine_of(app)
    again.serve(plamo(app))
    assert again.stop() == STOPPED
    again.serve(plamo(app))
    machine.obeys = machine.killable = False
    assert again.finish() == KEPT  # (the server served at the end, not the one before)
    none = engine_of(app)
    assert none.finish() is None  # (never served: nothing to say)


def test_finish_all_gives_up_a_start_under_way(app, machine):
    machine.plan = ["loading"]
    engine = Engine(app["state"], app["exe"], idle_thread=False)
    result = {}
    worker = threading.Thread(target=lambda: result.setdefault("url", engine.serve(plamo(app))))
    worker.start()
    assert machine.first_look.wait(5)
    finish_all()
    worker.join(5)
    assert not worker.is_alive() and result == {"url": None}
    assert machine.asked == machine.pids and record(app) == []


def test_without_a_state_folder_the_record_is_the_engine_s_own(app, machine):
    engine = Engine(None, app["exe"], clock=Clock(), idle_thread=False)
    assert engine.serve(plamo(app)) == "http://127.0.0.1:50001"
    assert machine.started[0][1]["stdout"] == subprocess.DEVNULL and not (app["state"] / ls.RECORD_FILE).exists()
    assert engine.stop() == STOPPED and machine.asked == machine.pids


# ------------------------------------------------------------------ stopping
def test_the_stop_is_a_ctrl_break_then_terminate(app, machine, monkeypatch):
    waits = []
    monkeypatch.setattr(ls, "wait_exit", lambda pid, started, seconds: waits.append(seconds) or machine.wait(
        pid, started, seconds))
    engine = engine_of(app)
    engine.serve(plamo(app))
    machine.obeys = False
    assert engine.stop() == STOPPED
    assert machine.asked == machine.pids and machine.terminated == machine.pids
    assert waits[:2] == [ls.STOP_WAIT_S, ls.KILL_WAIT_S] and ls.STOP_WAIT_S + ls.KILL_WAIT_S <= 5


def test_the_request_to_stop_names_the_server_s_start(app, machine):
    """(Off Windows nothing holds a number while the stop runs: the request, SIGINT, goes only to the process that
    started then, `osys.procs.ask_to_stop`'s *started*.)"""
    engine = engine_of(app)
    engine.serve(plamo(app))
    pid = machine.pids[0]
    started = machine.procs[pid].started
    assert engine.stop() == STOPPED
    assert machine.asked_as == [(pid, started)]


@pytest.mark.parametrize("platform", ["linux", "darwin"])
def test_off_windows_the_request_to_stop_goes_only_to_the_process_that_started_then(monkeypatch, platform):
    sent = []
    monkeypatch.setattr(ls, "ask_to_stop", REAL_ASK)  # (conftest refuses the real one: here its system's part is faked)
    monkeypatch.setattr(ls.sys, "platform", platform)
    monkeypatch.setattr(ls.procs, "supported", lambda: True)
    monkeypatch.setattr(ls.procs, "same", lambda pid, started: (pid, started) == (4242, 1234))
    monkeypatch.setattr(ls.procs, "_signal", lambda pid, sig: sent.append((pid, sig)) or True)
    assert ls.ask_to_stop(4242, 1234) and sent == [(4242, ls.procs.signal.SIGINT)]
    assert not ls.ask_to_stop(4242, 999) and len(sent) == 1  # (its number is another process's now: nothing sent)


def test_a_number_given_again_between_the_list_and_the_look_is_not_taken_for_the_server_s_child(monkeypatch):
    """(Windows gives the number of a process that ended to the next one it starts, at once) A child of the list whose
    process, opened a moment later, started after the list was taken is another process: never one of the server's
    (`_family`'s *listed_at*), so the stop never ends it; one started before the list, after the server, is."""
    started = {11: 150, 12: 450, 13: 160, 21: 170}  # (12: the conhost.exe listed ended; its number given at 450)
    monkeypatch.setattr(ls, "process_info", lambda pid: ProcessInfo("x.exe", started[pid]) if pid in started else None)
    parents = {10: [11, 12, 13], 13: [21]}
    assert sorted(ls._family(parents, 10, 100, listed_at=400)) == [(11, 150), (13, 160), (21, 170)]
    assert sorted(ls._family(parents, 10, 100)) == [(11, 150), (12, 450), (13, 160), (21, 170)]  # (no list time)
    started[13] = 90  # (older than the server: another parent of that number, before it)
    assert sorted(ls._family(parents, 10, 100, listed_at=400)) == [(11, 150)]
