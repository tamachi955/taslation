"""install.ps1, uninstall.ps1 and their .cmd wrappers: they parse, expose the documented switches, and their dry runs
change nothing.

The real runs here touch only temporary copies: an uninstall of a copy deletes the copy's fake ``.venv``, ``engine``
and ``models`` (and, after a Y, a temporary data folder), with Ollama hidden from it or faked (only what TASlation
1.x left for Ollama makes either script ask it: the move away from it, `Invoke-Migration`). The questions about Python
and the GPU are put with fake ``winget``, ``py`` and ``nvidia-smi`` on a bare PATH (`_tools`); a person's answers come
from a console put into the temporary copy (`_answering`), and pip is a fake too (`_fake_venv`; setup_models.py as
well in `_whole_install`).
Every copy is sandboxed before it runs (`_sandbox`, and `_run` refuses one that is not): no Start menu, user
environment, Run key, process list, free-space reading or Ollama of this computer, and no process stopped (the
translation program a test says was left running is a line in a file, `_processes`). A whole install runs on
`_whole_install`'s fakes.
"""

from __future__ import annotations

import ast
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from taslation import __version__, llama_server
from taslation.config import OCR_MODELS, PAGE_MODELS

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ("install.ps1", "uninstall.ps1")
WRAPPERS = ("install.cmd", "uninstall.cmd")
TEXTS = "installer-texts.json"  # install.ps1's questions in other languages
PIN = "engine-pin.json"  # the translation program's release (setup_models.py and install.ps1 read it)
MODEL_BYTES = 4  # a translation model's whole size in the sandboxed copies (`_model_there` writes that much)
SWITCHES = {"install.ps1": {"Yes", "DryRun"}, "uninstall.ps1": {"Yes", "DryRun"}}
SHELLS = [s for s in ("powershell", "pwsh") if shutil.which(s)]
# Windows PowerShell 5.1 (the documented `powershell -ExecutionPolicy Bypass -File ...`) first.
RUN_SHELL = SHELLS[0] if SHELLS else None
# (tests/conftest.py refuses the engine's termination during a test: a test's own leftover is ended with the real one)
REAL_TERMINATE = llama_server.terminate

pytestmark = pytest.mark.skipif(not SHELLS, reason="neither powershell nor pwsh is installed")


def _ps(shell: str, command: str, timeout: float = 60) -> subprocess.CompletedProcess:
    return subprocess.run([shell, "-NoProfile", "-NonInteractive", "-Command", command], capture_output=True,
                          text=True, timeout=timeout, stdin=subprocess.DEVNULL)


def _parse(shell: str, script: Path) -> dict:
    command = (
        "$t = $null; $e = $null; "
        f"$a = [System.Management.Automation.Language.Parser]::ParseFile('{script}', [ref]$t, [ref]$e); "
        "$p = @(); if ($a.ParamBlock) { $p = @($a.ParamBlock.Parameters | ForEach-Object { "
        "@{ name = $_.Name.VariablePath.UserPath; type = $_.StaticType.Name } }) }; "
        "$h = Get-Help -Name '" + str(script) + "' -Full; "
        "@{ errors = @($e | ForEach-Object { $_.Message + ' (line ' + $_.Extent.StartLineNumber + ')' }); "
        "params = $p; help = @($h.parameters.parameter | ForEach-Object { $_.name }) } | ConvertTo-Json -Depth 4"
    )
    r = _ps(shell, command)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def _run(script: Path, *args: str, env: dict | None = None, timeout: float = 120) -> subprocess.CompletedProcess:
    assert SANDBOXED in script.read_text("ascii")
    # stdin from the null device: the scripts must see "no console to ask" and never wait for an answer
    return subprocess.run([RUN_SHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), *args],
                          capture_output=True, encoding="utf-8", errors="replace", timeout=timeout,
                          stdin=subprocess.DEVNULL, env=env,
                          cwd=str(script.parent.parent))  # run from outside the checkout, as a user may


def _run_cmd(script: Path, *args: str, env: dict | None = None, stdin: str | None = "\n",
             timeout: float = 120) -> subprocess.CompletedProcess:
    # the newline answers the wrapper's pause (a double-click would have a person press a key)
    if script.with_suffix(".ps1").exists():
        assert SANDBOXED in script.with_suffix(".ps1").read_text("ascii")
    return subprocess.run(["cmd", "/c", str(script), *args], capture_output=True, encoding="utf-8", errors="replace",
                          timeout=timeout, input=stdin, env=env, cwd=str(script.parent.parent))


START = "# ---------------------------------------------------------------- start\n"
SANDBOXED = "# sandboxed by the tests"


def _override(script: Path, *lines: str) -> None:
    """Puts *lines* into this temporary copy of a script, after its functions and constants and before its first step."""
    text = script.read_bytes().decode("ascii").replace("\r\n", "\n")
    assert text.count(START) == 1
    script.write_bytes(text.replace(START, "\n".join(lines) + "\n" + START).encode("ascii"))


def _sandbox(script: Path, tmp: Path) -> None:
    """This copy off the computer it runs on: `Set-UserEnv`, the Run key's writes, the start of a hidden ``ollama
    serve`` and the end of a process only write down what they would do (into ``user-env.txt``), `Get-UserEnv` reads
    ``FAKE_USER_<name>`` from the process, the Run key is ``run-key.txt`` (lines "name<TAB>command"), the running
    processes the ones ``processes.txt`` lists (lines "pid<TAB>program<TAB>start"; those of a folder too), the
    shortcut, the Startup folder and Ollama's model folder are in the temporary folder, the Ollama it would ask is
    nobody, any disk has room and any folder is short enough; the data folder is TASLATION_STATE_DIR or none, this PC's
    language FAKE_UI_CULTURE; the wait before a download's next attempt is only written down (its seconds, into
    ``waits.txt``); a translation model's file is whole at `MODEL_BYTES` (`_model_there`); the display adapters Windows
    lists are the ones ``display-adapters.json`` lists (`_adapters`; none without it); Windows' System32 is
    ``system32``, whose runtime DLLs say their version in their text (`_vc_runtime`: there and new enough unless a test
    says otherwise), and the files Windows renames at its next start are ``pending-renames.txt``'s lines."""
    menu = tmp / "start menu"
    menu.mkdir(exist_ok=True)
    if not (tmp / "system32").exists():
        _vc_runtime(tmp)
    (tmp / "startup").mkdir(exist_ok=True)
    log = tmp / "user-env.txt"
    processes = tmp / "processes.txt"
    _override(script, SANDBOXED,
              f"function Wait-BeforeRetry([int]$Seconds) {{ Add-Content -LiteralPath '{tmp / 'waits.txt'}' \"$Seconds\" }}",
              f"$ShortcutPath = '{menu / 'TASlation.lnk'}'",
              f"$StartupFolder = '{tmp / 'startup'}'",
              f"$OllamaStore = '{tmp / 'ollama store'}'",
              f"$PlamoBytes = {MODEL_BYTES}; $QwenBytes = {MODEL_BYTES}",
              "function Get-StateDir { $v = [Environment]::GetEnvironmentVariable('TASLATION_STATE_DIR'); "
              f"if ($v) {{ return $v }}; return '{tmp / 'no state'}' }}",
              "function Get-UiCulture { return [Environment]::GetEnvironmentVariable('FAKE_UI_CULTURE') }",
              f"function Get-DisplayAdapters {{ $f = '{tmp / 'display-adapters.json'}'; "
              "if (-not (Test-Path -LiteralPath $f)) { return @() }; "
              "$a = Get-Content -LiteralPath $f -Raw -Encoding UTF8 | ConvertFrom-Json; return @($a) }",
              "$OllamaUrl = 'http://127.0.0.1:9'",
              "$MaxRootLength = 100000",
              "function Get-FreeGB([string]$Path) { return 9999.0 }",
              f"function Get-VcRuntimeFolder {{ return '{tmp / 'system32'}' }}",
              "function Get-FileVersion([string]$Path) { try { return [version]((Get-Content -LiteralPath $Path -Raw)"
              ".Trim()) } catch { return $null } }",
              f"function Get-PendingRenames {{ $f = '{tmp / 'pending-renames.txt'}'; "
              "if (Test-Path -LiteralPath $f) { return @(Get-Content -LiteralPath $f) }; return @() }",
              "function Get-UserEnv([string]$Name) { return [Environment]::GetEnvironmentVariable(\"FAKE_USER_$Name\") }",
              f"function Set-UserEnv([string]$Name, [string]$Value) {{ Add-Content -LiteralPath '{log}' \"$Name=$Value\" }}",
              f"function Get-FolderProcesses([string]$Folder) {{ $f = '{processes}'; "
              "if (-not (Test-Path -LiteralPath $f)) { return @() }; $prefix = $Folder.TrimEnd('\\') + '\\'; "
              "@(foreach ($l in @(Get-Content -LiteralPath $f -Encoding UTF8)) { "
              "$p = @($l -split \"`t\"); if ($p[1].StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) { "
              "[pscustomobject]@{ Id = [int]$p[0]; Path = $p[1] } } }) }",
              f"function Get-RunValues {{ $f = '{tmp / 'run-key.txt'}'; if (Test-Path -LiteralPath $f) {{ "
              "foreach ($l in @(Get-Content -LiteralPath $f -Encoding UTF8)) { $p = @($l -split \"`t\", 2); "
              "[pscustomobject]@{ Name = $p[0]; Data = $p[1] } } } }",
              f"function Set-RunValue([string]$Name, [string]$Data) {{ Add-Content -LiteralPath '{log}' \"set the Run value $Name=$Data\" }}",
              f"function Start-HiddenServe([string]$Exe) {{ Add-Content -LiteralPath '{log}' 'started ollama serve'; return $null }}",
              f"function Stop-ProcessTree($Process, [long]$Started) {{ Add-Content -LiteralPath '{log}' \"ended process $($Process.Id)\"; "
              f"Add-Content -LiteralPath '{log}' \"  as the process started at $Started\"; "
              f"$f = '{processes}'; if (Test-Path -LiteralPath $f) {{ Set-Content -LiteralPath $f -Encoding UTF8 -Value "
              "@(Get-Content -LiteralPath $f -Encoding UTF8 | Where-Object { ($_ -split \"`t\")[0] -ne [string]$Process.Id }) } }",
              f"function Get-ProcessInfo([long]$Id) {{ $f = '{processes}'; if (-not (Test-Path -LiteralPath $f)) {{ return $null }}; "
              "foreach ($l in @(Get-Content -LiteralPath $f -Encoding UTF8)) { $p = @($l -split \"`t\"); "
              "if ($p[0] -eq [string]$Id) { return [pscustomobject]@{ Process = [pscustomobject]@{ Id = $Id; HasExited = $false }; "
              "Path = $p[1]; Started = [long]$p[2] } } }; return $null }")


# The Microsoft Visual C++ v14 Redistributable (x64): the DLLs install.ps1 looks for ($VcRuntimeDlls, cli.VC_RUNTIME_DLLS),
# the version winget's package installs, the oldest that serves torch 2.14.1 ($VcRuntimeMin) and one older
VC_DLLS = ("msvcp140.dll", "msvcp140_atomic_wait.dll", "vcruntime140.dll", "vcruntime140_1.dll", "vcruntime140_threads.dll")
VC_NEW = "14.52.37029.0"
VC_MIN = "14.44"
VC_OLD = "14.36.32532.0"  # (Visual Studio 2022 17.6's: it has every DLL, older than torch's toolset)
VC_NAME = "Microsoft Visual C++ v14 Redistributable (x64)"
VC_NAME_JA = "Microsoft Visual C++ v14 再頒布可能パッケージ (x64)"  # (Microsoft's own name for it in Japanese)
VC_QUESTION = f"Install the {VC_NAME} now (about 19 MB to download; it stays after an uninstall)?"
VC_WINGET = ("install --id Microsoft.VCRedist.2015+.x64 --exact --source winget --accept-source-agreements "
             "--accept-package-agreements")
VC_URL = "https://aka.ms/vc14/vc_redist.x64.exe"
VC_WAY = [f"Install it from {VC_URL}",
          "(Microsoft's installer for 64-bit Windows, linked on "
          "https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist)"]
NO_VC = f"Installation stopped: TASlation cannot run without the {VC_NAME}."


def _vc_runtime(tmp: Path, version: str = VC_NEW, *, missing: tuple[str, ...] = ()) -> Path:
    """The runtime's DLLs in a sandboxed copy's System32 (`_sandbox`), each at *version*, those named in *missing* not
    there. The folder."""
    system = tmp / "system32"
    system.mkdir(exist_ok=True)
    for name in VC_DLLS:
        (system / name).unlink(missing_ok=True)
        if name not in missing:
            (system / name).write_text(version)
    return system


def _env(tmp: Path, **extra: str) -> dict:
    env = dict(os.environ)
    for key in ("TASLATION_MODELS_DIR", "SELFTRANS_MODELS_DIR", "TASLATION_STATE_DIR", "SELFTRANS_STATE_DIR",
                "PYTHONUTF8", "TASLATION_UPDATING", "TASLATION_UPDATE_PAUSE",
                "TASLATION_AGREE_OCR_LICENCE", "TASLATION_AGREE_PLAMO_LICENCE"):  # (an automated check's agreements)
        env.pop(key, None)
    # no run of install.ps1 here may write the user's environment: a value there is left alone
    env.setdefault("OLLAMA_KV_CACHE_TYPE", "test")
    env.setdefault("LLAMA_ARG_CACHE_RAM", "test")
    env.update(extra)
    return env


def _hide_ollama(env: dict, tmp: Path) -> dict:
    """No ollama on PATH or in the (moved) user install folder, so the uninstaller has nothing to ask Ollama."""
    env["PATH"] = os.pathsep.join(p for p in env.get("PATH", "").split(os.pathsep) if "ollama" not in p.lower())
    local = tmp / "localappdata"
    local.mkdir(exist_ok=True)
    env["LOCALAPPDATA"] = str(local)
    return env


def _fake_checkout(tmp: Path, name: str = "checkout") -> Path:
    co = tmp / name
    (co / "taslation").mkdir(parents=True)
    for name in SCRIPTS + WRAPPERS + ("pyproject.toml", TEXTS, PIN):
        shutil.copy2(ROOT / name, co / name)
    shutil.copy2(ROOT / "taslation" / "config.py", co / "taslation" / "config.py")
    for name in SCRIPTS:
        _sandbox(co / name, tmp)
    (co / ".venv" / "Scripts").mkdir(parents=True)
    (co / ".venv" / "Scripts" / "python.exe").write_bytes(b"not a real python")
    (co / ".venv" / "pyvenv.cfg").write_text("home = nowhere\n")
    for model, files in (("manga-ocr-charspot-small", ("model.safetensors", "vocab.json", "config.json")),
                         ("manga-ocr-nar-small", ("model.safetensors", "nar_vocabulary_6817.json", "config.json")),
                         ("manga-ocr-base-CPT", ("model.safetensors", "vocab.txt", "config.json"))):
        (co / "models" / model).mkdir(parents=True)
        for name in files:
            (co / "models" / model / name).write_text("{}")
    (co / "models" / "fonts").mkdir()
    (co / "models" / "fonts" / "OFL.txt").write_text("licence")
    return co


def _pin_tag() -> str:
    return json.loads((ROOT / PIN).read_text("utf-8"))["tag"]


def _engine_there(co: Path, variant: str = "vulkan", tag: str | None = None) -> Path:
    """The translation program in the checkout as setup_models.py leaves it: llama-server.exe and its stamp (the
    release engine-pin.json names, else *tag*; the Vulkan build counts as there on a computer with or without a GPU)."""
    engine = co / "engine"
    engine.mkdir(exist_ok=True)
    (engine / "llama-server.exe").write_bytes(b"not a real server")
    (engine / "engine-installed.json").write_text(json.dumps({"tag": tag or _pin_tag(), "variant": variant}))
    return engine


def _model_there(co: Path, kind: str = "plamo") -> Path:
    """The translation model's file in the checkout's models folder, whole (`MODEL_BYTES` in a sandboxed copy)."""
    from taslation.translate.models import PLAMO, QWEN

    model = PLAMO if kind == "plamo" else QWEN
    path = co / "models" / "translators" / model.folder / model.file
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"g" * MODEL_BYTES)
    return path


def _translation_there(co: Path, kind: str = "plamo") -> None:
    """What translating needs, both there: `_engine_there` and `_model_there`."""
    _engine_there(co)
    _model_there(co, kind)


GPU = "Fake GPU, 4096 MiB, 610.88, 7.5"  # what nvidia-smi says of an NVIDIA GPU the GPU build runs on


def _adapter(name: str, maker: str, device: str, problem: int | None = 0) -> dict:
    """A display adapter as install.ps1's Get-DisplayAdapters gives it (Win32_VideoController's Name,
    AdapterCompatibility, PNPDeviceID and ConfigManagerErrorCode)."""
    return {"Name": name, "Maker": maker, "DeviceId": device, "Problem": problem}


# display adapters as Windows lists them
AMD = _adapter("AMD Radeon RX 7600", "Advanced Micro Devices, Inc.",
               "PCI\\VEN_1002&DEV_7480&SUBSYS_24161462&REV_CF\\6&1")
INTEL = _adapter("Intel(R) UHD Graphics 770", "Intel Corporation",
                 "PCI\\VEN_8086&DEV_4680&SUBSYS_7D251462&REV_0C\\3&1")
NVIDIA = _adapter("NVIDIA GeForce RTX 4060", "NVIDIA", "PCI\\VEN_10DE&DEV_2882&SUBSYS_51611458&REV_A1\\4&1")
BASIC = _adapter("Microsoft Basic Display Adapter", "(Standard display types)",  # (an AMD GPU without its driver)
                 "PCI\\VEN_1002&DEV_7480&SUBSYS_0&REV_CF\\6&1")
ARC = _adapter("Intel(R) Arc(TM) A770 Graphics", "Intel Corporation",  # (offered the build for an Intel GPU)
               "PCI\\VEN_8086&DEV_56A0&SUBSYS_10208086&REV_08\\6&2")


def _adapters(tmp: Path, *adapters: dict) -> None:
    """The display adapters a sandboxed copy's Get-DisplayAdapters lists (`_sandbox`)."""
    (tmp / "display-adapters.json").write_text(json.dumps(list(adapters)), "utf-8")


def _tools(tmp: Path, *, python: bool = True, winget: bool = True, gpu: str | None = GPU,
           ollama: bool = False) -> dict:
    """An environment whose PATH holds only Windows and fake tools, with an empty per-user program folder. The fake
    ``py`` answers once ``py-installed`` exists (the fake ``winget`` makes it and writes its arguments down) and
    refuses ``-m venv``, which ends a real run right there, before any download. A fake ``ollama`` only writes its
    arguments down; the fake ``nvidia-smi`` says *gpu* to any question, or fails (no NVIDIA GPU) for None."""
    bin_dir = tmp / "bin"
    bin_dir.mkdir()
    (bin_dir / "py.cmd").write_text(
        '@echo off\nif not exist "%~dp0py-installed" exit /b 1\nif "%2"=="-m" exit /b 5\n'
        'echo 3.13.1\necho C:\\fake\\python.exe\n')
    if python:
        (bin_dir / "py-installed").write_text("")
    if winget:
        (bin_dir / "winget.cmd").write_text('@echo off\necho %*> "%~dp0winget-args.txt"\necho.> "%~dp0py-installed"\n')
    if ollama:
        (bin_dir / "ollama.cmd").write_text('@echo off\necho %*>> "%~dp0ollama-args.txt"\n')
    smi = "@echo off\nexit /b 1\n" if gpu is None else f"@echo off\necho {gpu}\n"  # the real one is in System32
    (bin_dir / "nvidia-smi.cmd").write_text(smi)
    windows = Path(os.environ["SystemRoot"]) / "System32"
    env = _hide_ollama(_env(tmp), tmp)
    env["PATH"] = os.pathsep.join([str(bin_dir), str(windows), str(windows / "WindowsPowerShell" / "v1.0")])
    return env


def _working_python(where: Path) -> None:
    """A python.exe at ``where`` that runs: a copy of this virtual environment's launcher with its pyvenv.cfg."""
    where.mkdir(parents=True, exist_ok=True)
    shutil.copy2(sys.executable, where / "python.exe")
    (where / "pyvenv.cfg").write_text(f"home = {sys.base_prefix}\n")


def _fake_venv(co: Path, tmp: Path, torch: tuple[str, str | None] | None = None) -> Path:
    """Gives the checkout a ``.venv`` whose python runs, with ``torch`` (version, CUDA version; None for none) and a fake
    pip that writes its arguments down in the returned file, agrees to uninstall and refuses the rest, which ends a
    real run there, before any download. Set ``PYTHONPATH`` to the file's folder."""
    _working_python(co / ".venv" / "Scripts")
    fake = tmp / "fake_modules"
    fake.mkdir()
    (fake / "torch.py").write_text(
        f'__version__ = "{torch[0]}"\nclass version:\n    cuda = {torch[1]!r}\n' if torch else "raise ImportError\n")
    (fake / "pip.py").write_text(
        "import sys\nfrom pathlib import Path\n"
        'with open(Path(__file__).with_name("pip-calls.txt"), "a") as f:\n    f.write(" ".join(sys.argv[1:]) + "\\n")\n'
        'if Path(__file__).with_name("no-pip").exists():\n    sys.exit(1)\n'
        'sys.exit(0 if sys.argv[1:2] in (["uninstall"], ["--version"]) else 5)\n')
    return fake / "pip-calls.txt"


def _failing(tmp: Path) -> str:
    """Python for a stand-in: ``_failing(kind)`` is the exit code its next run of *kind* fails with (`_fail`), else 0."""
    return ("def _failing(kind):\n"
            "    import glob, os\n"
            f"    for name in sorted(glob.glob(os.path.join({str(tmp / 'fails')!r}, kind + '-*'))):\n"
            "        code = int(open(name).read())\n"
            "        os.remove(name)\n"
            "        return code\n"
            "    return 0\n")


def _fail(tmp: Path, kind: str, times: int, code: int = 1) -> None:
    """The next *times* runs of a stand-in's *kind* fail with *code*: 'reading' (setup_models.py for the reading model
    and fonts), 'engine' (setup_models.py for the translation program), 'translator' (setup_models.py for the
    translation model), 'program' (pip's install of TASlation), 'torch' (pip's install of torch, `_torch_install`)."""
    folder = tmp / "fails"
    folder.mkdir(exist_ok=True)
    for n in range(times):
        (folder / f"{kind}-{n}").write_text(str(code))


def _whole_install(co: Path, tmp: Path, *, doctor: str = "Result: ready\n", doctor_code: int = 0) -> dict:
    """A run that gets to its end: `_fake_venv` with a pip that agrees, a ``taslation`` whose doctor prints *doctor*
    and ends with *doctor_code*, a ``setup_models.py`` that only says one line and writes its arguments down (into
    ``setup-args.txt`` beside it), and a fake ``ollama`` (for a migration from 1.x); `_fail` makes the pip and the
    setup_models.py fail. The translation program and model are not there (`_translation_there`). The result is the
    environment; a run writes ``fake_modules/pip-calls.txt``."""
    calls = _fake_venv(co, tmp, ("2.14.1+cpu", None))
    (calls.parent / "pip.py").write_text(
        "import sys\nfrom pathlib import Path\n" + _failing(tmp) +
        'with open(Path(__file__).with_name("pip-calls.txt"), "a") as f:\n    f.write(" ".join(sys.argv[1:]) + "\\n")\n'
        'if "-e" in sys.argv:\n    sys.exit(_failing("program"))\n'
        'sys.exit(1 if Path(__file__).with_name("no-pip").exists() else 0)\n')
    (calls.parent / "taslation.py").write_text(
        f"import sys\nif __name__ == '__main__':\n    print({doctor!r})\n    sys.exit({doctor_code})\n")
    (co / "setup_models.py").write_text(
        "import sys\nfrom pathlib import Path\n" + _failing(tmp) +
        'with open(Path(__file__).with_name("setup-args.txt"), "a") as f:\n    f.write(" ".join(sys.argv[1:]) + "\\n")\n'
        'print("Downloading fonts ...")\n'
        'kind = "translator" if "--translator-for" in sys.argv else "engine" if "--engine" in sys.argv else "reading"\n'
        'sys.exit(_failing(kind))\n')
    env = _tools(tmp, ollama=True, gpu=None)
    env["PYTHONPATH"] = str(calls.parent)
    return env


class _Ollama(http.server.BaseHTTPRequestHandler):
    models: list[str] = []

    def do_GET(self):
        body = json.dumps({"version": "0", "models": [{"name": m} for m in self.models]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def ollama_server():
    """A stand-in for Ollama's server, for copies told to ask it (`_ollama_at`): nothing asks the real one."""
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Ollama)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


def _ollama_at(script: Path, server, *models: str) -> None:
    _Ollama.models = list(models)
    _override(script, f"$OllamaUrl = 'http://127.0.0.1:{server.server_address[1]}'")


PAGE_MODELS_QUESTION = "Download these two models?"
LANGUAGE_QUESTION = "Translate into which language?"
UPDATE_QUESTION = "Look for a new version when TASlation starts?"


def _answering(script: Path, answers: dict[str, str]) -> None:
    """Gives this temporary copy of a script a console: a question holding a key of ``answers`` gets its value and is
    printed as ``asked: <question> = <answer>``, any other question fails the run (the language and whether to look
    for a new version at the start are answered with Enter, the layout and inpainting models' question with no,
    unless they are given). Only the copy changes."""
    line = "$Interactive = (-not [Console]::IsInputRedirected) -and [Environment]::UserInteractive"
    text = script.read_bytes().decode("ascii")
    assert text.count(line) == 1
    defaults = {LANGUAGE_QUESTION: "", UPDATE_QUESTION: "", PAGE_MODELS_QUESTION: "n"}
    rules = "".join(f"if ($Prompt.Contains('{question}')) {{ Write-Host \"asked: $Prompt = {answer}\"; return '{answer}' }}; "
                    for question, answer in {**defaults, **answers}.items())
    console = f"$Interactive = $true\r\nfunction Read-Host([string]$Prompt) {{ {rules}throw \"unexpected: $Prompt\" }}"
    script.write_bytes(text.replace(line, console).encode("ascii"))


REMOVE = "Remove TASlation?"
MODEL_NAME = "taslation-plamo3-translate-2b"  # the translator for English, the default target
QWEN_NAME = "qwen3.5:4b"  # (its id: the name 1.x put into Ollama, and the server's alias now)
QWEN_SHOWN = "Qwen3.5 4B"  # (what the installer's questions and lines call it: models.QWEN.display_name)
PLAMO_QUESTION = "Do you agree to the PLaMo Community License"


def _fake_state(tmp: Path) -> Path:
    state = tmp / "state"
    (state / "cache").mkdir(parents=True)
    (state / "cache" / "Book 1.json").write_text("{}")
    (state / "series").mkdir()
    (state / "notice.json").write_text("{}")
    return state


@pytest.mark.parametrize("shell", SHELLS)
@pytest.mark.parametrize("name", SCRIPTS)
def test_script_parses_and_has_the_documented_switches(shell, name):
    info = _parse(shell, ROOT / name)
    assert info["errors"] == []
    params = info["params"]
    if isinstance(params, dict):  # ConvertTo-Json unwraps a one-element array
        params = [params]
    assert {p["name"] for p in params} == SWITCHES[name]
    assert {p["type"] for p in params} == {"SwitchParameter"}
    # every switch is documented in the comment-based help (Get-Help lists it with its .PARAMETER text)
    assert set(info["help"]) >= SWITCHES[name]


@pytest.mark.parametrize("name", SCRIPTS + WRAPPERS)
def test_scripts_are_ascii(name):
    # Windows PowerShell 5.1 reads a file without a byte order mark in the ANSI code page, and cmd its own
    data = (ROOT / name).read_bytes()
    assert all(b < 128 for b in data)


@pytest.mark.parametrize("name", WRAPPERS)
def test_wrappers_are_crlf_and_run_their_script_with_every_argument(name):
    data = (ROOT / name).read_bytes()
    assert data.count(b"\n") == data.count(b"\r\n") > 0  # cmd loses labels and lines in a file with bare LF
    text = data.decode("ascii")
    script = name.replace(".cmd", ".ps1")
    assert f'powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0{script}" %*' in text
    assert "pause" in text and "exit /b %CODE%" in text


def test_gitattributes_keep_crlf_in_a_zip_of_the_repository():
    rules = (ROOT / ".gitattributes").read_text(encoding="ascii").splitlines()
    assert "*.cmd text eol=crlf" in rules and "*.ps1 text eol=crlf" in rules


def _functions(*names: str, script: str = "install.ps1") -> str:
    """PowerShell that defines these functions as *script* has them, and nothing else of it."""
    wanted = ", ".join(f"'{n}'" for n in names)
    return (
        "$t = $null; $e = $null; "
        f"$a = [System.Management.Automation.Language.Parser]::ParseFile('{ROOT / script}', [ref]$t, [ref]$e); "
        "$fs = $a.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] "
        f"-and @({wanted}) -contains $n.Name }}, $true); foreach ($f in $fs) {{ Invoke-Expression $f.Extent.Text }}; "
    )


def _confirm(answer: str, interactive: bool, default_yes: bool, script: str = "install.ps1") -> bool:
    """Confirm-Choice taken out of a script and run with a console that gives ``answer``."""
    command = (
        _functions("Confirm-Choice", "T", script=script)
        + f"function Read-Host {{ '{answer}' }}; function Write-Info {{ }}; "
        f"$Yes = $false; $DryRun = $false; $Interactive = ${str(interactive).lower()}; "
        f"Confirm-Choice 'Sure?' ${str(default_yes).lower()}"
    )
    r = _ps(RUN_SHELL, command)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip() == "True"


@pytest.mark.parametrize("answer, default_yes, expected", [
    ("", True, True), ("y", True, True), ("YES", True, True), ("n", True, False), ("what", True, False),
    ("", False, False), ("n", False, False), ("y", False, True), ("yes", False, True),
])
def test_a_question_takes_its_answer_from_the_console(answer, default_yes, expected):
    assert _confirm(answer, True, default_yes) is expected


@pytest.mark.parametrize("default_yes", [True, False])
def test_without_a_console_every_question_is_no(default_yes):
    assert _confirm("y", False, default_yes) is False


@pytest.mark.parametrize("script", SCRIPTS)
@pytest.mark.parametrize("answer", ["y", "yes", "\uff59", "\uff39", "\uff59\uff45\uff53", "\u306f\u3044", " \u306f\u3044\u3000"])
def test_what_a_japanese_keyboard_gives_counts_as_yes(script, answer):
    assert _confirm(answer, True, False, script) is True


@pytest.mark.parametrize("script", SCRIPTS)
@pytest.mark.parametrize("answer", ["", "n", "\uff4e", "\u3044\u3044\u3048"])
def test_anything_else_is_no(script, answer):
    assert _confirm(answer, True, False, script) is False


def test_uninstall_dry_run_deletes_nothing(tmp_path):
    co = _fake_checkout(tmp_path)
    _translation_there(co)
    state = _fake_state(tmp_path)
    before = sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*"))
    r = _run(co / "uninstall.ps1", "-DryRun", "-Yes", env=_env(tmp_path, TASLATION_STATE_DIR=str(state)))
    assert r.returncode == 0, r.stdout + r.stderr
    assert sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*")) == before
    out = r.stdout
    assert "DRY RUN" in out
    assert f"would: delete the virtual environment ({co / '.venv'}" in out
    assert f"would: delete the translation program ({co / 'engine'}" in out
    assert f"would: delete the models and fonts ({co / 'models'}" in out
    assert "would: delete your data folder" not in out
    assert "This cannot be undone [y/N] n (-Yes keeps this)" in out
    assert "holds your translations, notes and settings" in out
    assert "file(s)" not in out and "pip" not in out  # no listing of the data folder, no word on pip's cache
    assert REMOVE + " [y/N] (dry run: would ask; counted as y)" in out


def test_uninstall_lists_what_goes_and_enter_leaves_everything(tmp_path):
    co = _fake_checkout(tmp_path)
    state = _fake_state(tmp_path)
    _answering(co / "uninstall.ps1", {REMOVE: ""})
    r = _run(co / "uninstall.ps1", env=_hide_ollama(_env(tmp_path, TASLATION_STATE_DIR=str(state)), tmp_path))
    assert r.returncode == 0, r.stdout + r.stderr
    assert (co / ".venv").is_dir() and (co / "models").is_dir() and (state / "notice.json").is_file()
    out = r.stdout
    assert out.index("This removes:") < out.index("the program files") < out.index("asked: ")
    assert "the translation program (engine in this folder)" in out and "translation models" in out
    assert "Start-menu shortcut" in out and "Nothing was removed." in out


def test_uninstall_without_a_console_removes_nothing(tmp_path):
    co = _fake_checkout(tmp_path)
    r = _run(co / "uninstall.ps1", env=_hide_ollama(_env(tmp_path), tmp_path))
    assert r.returncode == 0, r.stdout + r.stderr
    assert (co / ".venv").is_dir() and (co / "models").is_dir()
    assert REMOVE + " [y/N] n (no console to ask)" in r.stdout


def test_uninstall_keeps_the_data_after_a_y_to_the_first_question_only(tmp_path):
    co = _fake_checkout(tmp_path)
    state = _fake_state(tmp_path)
    _answering(co / "uninstall.ps1", {REMOVE: "y", "This cannot be undone": ""})
    r = _run(co / "uninstall.ps1", env=_hide_ollama(_env(tmp_path, TASLATION_STATE_DIR=str(state)), tmp_path))
    assert r.returncode == 0, r.stdout + r.stderr
    assert not (co / ".venv").exists()
    assert not (co / "models").exists()
    assert (state / "cache" / "Book 1.json").is_file() and (state / "notice.json").is_file()
    assert (co / "uninstall.ps1").is_file() and (co / "taslation" / "config.py").is_file()
    assert f"your data ({state})" in r.stdout  # listed under what was left
    assert "Ollama" not in r.stdout  # nothing of TASlation 1.x here, so not a word of it


def test_uninstall_yes_keeps_the_data_and_takes_the_translation_program_and_models(tmp_path):
    co = _fake_checkout(tmp_path)
    _translation_there(co)
    for name in (".engine-download", ".engine-new"):
        (co / name).mkdir()
    state = _fake_state(tmp_path)
    env = _tools(tmp_path, ollama=True)
    env["TASLATION_STATE_DIR"] = str(state)
    r = _run(co / "uninstall.ps1", "-Yes", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert not (co / ".venv").exists() and not (co / "models").exists() and not (co / "engine").exists()
    assert not (co / ".engine-download").exists() and not (co / ".engine-new").exists()
    assert (state / "cache" / "Book 1.json").is_file() and (state / "notice.json").is_file()
    assert "This cannot be undone [y/N] n (-Yes keeps this)" in r.stdout
    assert f"your data ({state})" in r.stdout
    assert f"deleted the translation program ({co / 'engine'}" in r.stdout
    assert not (tmp_path / "bin" / "winget-args.txt").exists() and not (tmp_path / "bin" / "ollama-args.txt").exists()
    assert "Ollama" not in r.stdout  # Ollama is never removed here, and nothing of 1.x is left to say


def test_uninstall_deletes_the_data_folder_after_a_y(tmp_path):
    co = _fake_checkout(tmp_path)
    state = _fake_state(tmp_path)
    env = _hide_ollama(_env(tmp_path, TASLATION_STATE_DIR=str(state)), tmp_path)
    _answering(co / "uninstall.ps1", {REMOVE: "y", "This cannot be undone": "y"})
    r = _run(co / "uninstall.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert not state.exists()
    assert not (co / ".venv").exists() and not (co / "models").exists()
    assert (co / "uninstall.ps1").is_file()
    assert f"your data folder ({state}" in r.stdout


def test_uninstall_keeps_the_data_folder_on_enter(tmp_path):
    co = _fake_checkout(tmp_path)
    state = _fake_state(tmp_path)
    env = _hide_ollama(_env(tmp_path, TASLATION_STATE_DIR=str(state)), tmp_path)
    _answering(co / "uninstall.ps1", {REMOVE: "y", "This cannot be undone": ""})
    r = _run(co / "uninstall.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert (state / "cache" / "Book 1.json").is_file()


def test_uninstall_never_deletes_the_checkout_as_a_data_folder(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _hide_ollama(_env(tmp_path, TASLATION_STATE_DIR=str(co)), tmp_path)
    _answering(co / "uninstall.ps1", {REMOVE: "y", "This cannot be undone": "y"})
    r = _run(co / "uninstall.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert (co / "uninstall.ps1").is_file() and (co / "pyproject.toml").is_file()
    assert "is not a folder this script deletes" in r.stdout


def test_install_dry_run_changes_nothing(tmp_path):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    shutil.rmtree(co / "models")
    shortcut = Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs/TASlation.lnk"
    had_shortcut = shortcut.exists()
    before = sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*"))
    r = _run(co / "install.ps1", "-DryRun", "-Yes", env=_env(tmp_path))
    if "Python is missing" in r.stdout:
        pytest.skip("no Python 3.11+ for the installer to find")
    assert r.returncode == 0, r.stdout + r.stderr
    assert sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*")) == before
    assert shortcut.exists() == had_shortcut
    out = r.stdout
    assert "[7/7]" in out and "Dry run finished; nothing was changed." in out
    assert "TASlation takes about" in out
    assert "download.pytorch.org/whl/cpu" in out
    assert "[backup]" in out
    assert "(dry run: would ask; counted as y)" in out  # the licence: a dry run goes on to show the rest
    assert re.search(r"would: python -u \S*setup_models\.py --engine (cpu|vulkan) --brief --keep-partial", out)
    assert "--translator-for English --brief --keep-partial --plamo-agreed install" in out


def test_install_dry_run_without_switches_asks_nothing(tmp_path):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    env = _hide_ollama(_env(tmp_path), tmp_path)
    r = _run(co / "install.ps1", "-DryRun", env=env)
    if "Python is missing" in r.stdout:
        pytest.skip("no Python 3.11+ for the installer to find")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "download.pytorch.org/whl/cpu" in r.stdout
    assert "dry run: would ask" in r.stdout
    assert not (co / ".venv").exists()


def test_install_offers_python_in_the_plan(tmp_path):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    r = _run(co / "install.ps1", "-DryRun", env=_tools(tmp_path, python=False))
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert "Install Python 3.13 now (about" in out and "[Y/n] (dry run: would ask; counted as y)" in out
    assert ("would: winget install --id Python.Python.3.13 --exact --source winget --scope user "
            "--accept-source-agreements --accept-package-agreements") in out
    assert "a Y also accepts the terms winget shows for it" in out  # the question says what its Y agrees to
    assert "Python 3.13 (to download" in out
    assert "[7/7]" in out


def test_install_without_winget_gives_the_python_org_way(tmp_path):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    r = _run(co / "install.ps1", "-DryRun", env=_tools(tmp_path, python=False, winget=False))
    assert r.returncode == 1
    assert "https://www.python.org/downloads/windows/" in r.stdout and "Python is missing." in r.stdout
    assert "Install Python 3.13 now" not in r.stdout


def test_install_without_a_console_installs_no_python_unasked(tmp_path):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    r = _run(co / "install.ps1", env=_tools(tmp_path, python=False))
    assert r.returncode == 3  # nobody's yes: stopped with nothing done
    assert "[Y/n] n (no console to ask" in r.stdout and NO_PYTHON in r.stdout and "[2/7]" not in r.stdout
    assert not (tmp_path / "bin" / "winget-args.txt").exists()


def test_install_finds_the_python_winget_just_installed(tmp_path):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    env = _tools(tmp_path, python=False)
    env["TASLATION_AGREE_PLAMO_LICENCE"] = "I agree to the PLaMo Community License"  # (else -Yes stops at PLaMo)
    r = _run(co / "install.ps1", "-Yes", env=env)
    assert r.returncode == 1  # the fake py ends the run at the virtual environment
    assert "y (-Yes)" in r.stdout
    assert (tmp_path / "bin" / "winget-args.txt").read_text().split() == [
        "install", "--id", "Python.Python.3.13", "--exact", "--source", "winget", "--scope", "user",
        "--accept-source-agreements", "--accept-package-agreements"]
    assert "ok: Python 3.13.1 installed" in r.stdout
    assert "could not create" in r.stdout


def test_a_person_s_yes_accepts_wingets_agreements_so_that_winget_asks_nothing_later(tmp_path):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    _answering(co / "install.ps1", {"Install Python 3.13 now": "", PLAMO_QUESTION: "y"})  # Enter takes it
    r = _run(co / "install.ps1", env=_tools(tmp_path, python=False, gpu=None))
    assert r.returncode == 1  # the fake py ends the run at the virtual environment
    assert (tmp_path / "bin" / "winget-args.txt").read_text().split() == [
        "install", "--id", "Python.Python.3.13", "--exact", "--source", "winget", "--scope", "user",
        "--accept-source-agreements", "--accept-package-agreements"]
    out = r.stdout
    assert out.index("a Y also accepts the terms winget shows for it") < out.index("asked:   Install Python 3.13 now")


@pytest.mark.skipif(sys.prefix == sys.base_prefix, reason="needs a virtual environment's launcher to copy")
def test_install_finds_python_in_the_user_folder_with_nothing_on_the_path(tmp_path):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    env = _tools(tmp_path, python=False)
    exe_dir = Path(env["LOCALAPPDATA"]) / "Programs" / "Python" / "Python313"
    _working_python(exe_dir)
    r = _run(co / "install.ps1", "-DryRun", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Install Python 3.13 now" not in r.stdout
    assert f"{exe_dir / 'python.exe'} -m venv" in r.stdout.replace("\n  ", "")


LICENCE = "Do you agree to the terms of the OCR models?"
STOPPED = "TASlation cannot read pages without the OCR models"
DECLINED = 3  # the exit code of a run stopped at a no, with nothing installed
NO_PYTHON = "Installation stopped: TASlation cannot run without Python."
NO_PLAMO = "Installation stopped: TASlation cannot translate into English without PLaMo."
ASKS_AGAIN = "Nothing was installed. To install it later, run install.cmd again: it asks again."
AGREE_LATER = "Nothing was installed. To agree later, run install.cmd again."
# the last lines of a run stopped by a failure
NOT_INSTALLED_YET = "Installation stopped: TASlation is not installed yet."
NOT_FINISHED = "Installation stopped before it was finished."
GOES_ON = "Everything installed and downloaded so far is kept: run install.cmd again, and it goes on from there."
DETAILS = 'The details are in docs\\INSTALL.md, under "If the installation stops".'


def _without_the_model(tmp: Path) -> Path:
    co = _fake_checkout(tmp)
    shutil.rmtree(co / ".venv")
    shutil.rmtree(co / "models" / "manga-ocr-charspot-small")
    return co


def _nothing_done(co: Path, r) -> None:
    assert r.returncode == DECLINED and STOPPED in r.stdout and "Nothing was installed." in r.stdout
    assert not (co / ".venv").exists() and "[2/7]" not in r.stdout
    assert not (co.parent / "start menu" / "TASlation.lnk").exists() and not (co.parent / "bin" / "winget-args.txt").exists()


def test_install_shows_the_terms_and_a_no_stops_it_with_nothing_done(tmp_path):
    co = _without_the_model(tmp_path)
    _answering(co / "install.ps1", {LICENCE: ""})  # Enter is no
    r = _run(co / "install.ps1", env=_tools(tmp_path))
    assert LICENCE + " [y/N] = " in r.stdout
    assert "NON-COMMERCIAL" in r.stdout and "CC BY-NC-SA 4.0" in r.stdout
    _nothing_done(co, r)


def test_install_goes_on_after_a_yes_to_the_licence(tmp_path):
    co = _without_the_model(tmp_path)
    _answering(co / "install.ps1", {LICENCE: "y", PLAMO_QUESTION: "y"})
    r = _run(co / "install.ps1", env=_tools(tmp_path))
    assert r.returncode == 1 and "could not create" in r.stdout  # the fake py ends the run at the virtual environment
    assert STOPPED not in r.stdout


def test_install_yes_does_not_agree_to_the_licence(tmp_path):
    co = _without_the_model(tmp_path)
    r = _run(co / "install.ps1", "-Yes", env=_tools(tmp_path))
    assert "-Yes does not agree to a licence" in r.stdout
    _nothing_done(co, r)


def test_install_without_a_console_does_not_agree_to_the_licence(tmp_path):
    co = _without_the_model(tmp_path)
    r = _run(co / "install.ps1", env=_tools(tmp_path))
    assert LICENCE + " [y/N] n (no console to ask)" in r.stdout
    _nothing_done(co, r)


@pytest.mark.parametrize("switches", [(), ("-Yes",)], ids=["plain", "with -Yes"])
def test_install_does_not_ask_about_a_model_that_is_there(tmp_path, switches):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    r = _run(co / "install.ps1", "-DryRun", *switches, env=_tools(tmp_path))
    assert r.returncode == 0, r.stdout + r.stderr
    assert LICENCE not in r.stdout and "--skip-ocr" in r.stdout


def _old_install(tmp: Path) -> Path:
    """An install from before the three readers: charspot alone."""
    co = _fake_checkout(tmp)
    shutil.rmtree(co / ".venv")
    shutil.rmtree(co / "models" / "manga-ocr-nar-small")
    shutil.rmtree(co / "models" / "manga-ocr-base-CPT")
    return co


def test_the_one_question_names_all_three_models_and_the_download(tmp_path):
    co = _old_install(tmp_path)
    r = _run(co / "install.ps1", "-DryRun", env=_tools(tmp_path))
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.count(LICENCE) == 1 and "--skip-ocr" not in r.stdout
    for model in OCR_MODELS:
        assert model.dirname in r.stdout
    assert f"about {sum(m.mb for m in OCR_MODELS) // 100 * 100} MB" in r.stdout


def test_a_no_on_an_old_install_leaves_it_reading_with_the_model_it_has(tmp_path):
    co = _old_install(tmp_path)
    _answering(co / "install.ps1", {LICENCE: "", PLAMO_QUESTION: "y"})
    r = _run(co / "install.ps1", env=_tools(tmp_path))
    assert "goes on reading with the one model it has" in r.stdout and STOPPED not in r.stdout
    assert "[3/7]" in r.stdout  # past the questions (the fake py ends it at the program folder)


def _earlier_third_reader(tmp: Path) -> Path:
    """An install of 2.2.1 or before: its third reader manga-ocr-base-CPT-flex, the new one not there yet."""
    co = _fake_checkout(tmp)
    shutil.rmtree(co / ".venv")
    shutil.rmtree(co / "models" / "manga-ocr-base-CPT")
    (co / "models" / "manga-ocr-base-CPT-flex").mkdir()
    for name in ("model.safetensors", "nar_vocabulary_6817.json", "config.json"):
        (co / "models" / "manga-ocr-base-CPT-flex" / name).write_text("{}")
    return co


def test_an_update_with_the_earlier_third_reader_is_asked_again_and_fetches_the_new_one(tmp_path):
    co = _earlier_third_reader(tmp_path)
    r = _run(co / "install.ps1", "-DryRun", env=_tools(tmp_path))
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.count(LICENCE) == 1 and "--skip-ocr" not in r.stdout and "manga-ocr-base-CPT" in r.stdout


def test_a_no_on_an_update_leaves_it_reading_with_the_three_it_has(tmp_path):
    co = _earlier_third_reader(tmp_path)
    _answering(co / "install.ps1", {LICENCE: "", PLAMO_QUESTION: "y"})
    r = _run(co / "install.ps1", env=_tools(tmp_path))
    assert "goes on reading with the models it has" in r.stdout and STOPPED not in r.stdout
    assert "the one model it has" not in r.stdout
    assert "[3/7]" in r.stdout  # past the questions (the fake py ends it at the program folder)
    assert (co / "models" / "manga-ocr-base-CPT-flex" / "model.safetensors").is_file()


def test_the_layout_and_inpainting_models_are_asked_about_and_fetched_on_a_yes(tmp_path):
    co = _without_the_model(tmp_path)
    r = _run(co / "install.ps1", "-DryRun", env=_tools(tmp_path))
    assert PAGE_MODELS_QUESTION in r.stdout and "LaMa MIT" in r.stdout
    assert "--agreed" in r.stdout and "--skip-page-models" not in r.stdout


def test_the_size_on_disk_counts_the_models():
    assert re.search(r"\$SizeModels = ([0-9.]+)", (ROOT / "install.ps1").read_text(encoding="utf-8")).group(1) == "1.2"
    assert 1.0 <= sum(m.mb for m in (*OCR_MODELS, *PAGE_MODELS)) / 1000 < 1.15  # (and the fonts)


CPU_TORCH = "install --disable-pip-version-check torch --index-url https://download.pytorch.org/whl/cpu"
CUDA_TORCH = "install --disable-pip-version-check --no-cache-dir torch --index-url https://download.pytorch.org/whl/cu126"
CPU_AGAIN = ("install --disable-pip-version-check --force-reinstall --no-deps torch "
             "--index-url https://download.pytorch.org/whl/cpu")
FELL_BACK = "The GPU build did not work on this computer, so the program files come in their CPU build instead."


def test_without_an_nvidia_gpu_the_cpu_build_comes_as_before(tmp_path):
    co = _without_the_model(tmp_path)
    r = _run(co / "install.ps1", "-DryRun", env=_tools(tmp_path, gpu=None))
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert "would: python -m pip " + CPU_TORCH in out and "torchvision" not in out
    assert "NVIDIA" not in out and "GPU build" not in out and "cu126" not in out
    assert "--agreed" in out  # the person agreed here: setup_models.py does not ask again
    assert PAGE_MODELS_QUESTION + " [y/N] (dry run" in out and "Enter here means yes" not in out


def test_an_nvidia_gpu_gets_the_gpu_build_unasked_and_its_download_is_said_first(tmp_path):
    co = _without_the_model(tmp_path)
    r = _run(co / "install.ps1", "-DryRun", env=_tools(tmp_path))
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert "ok: NVIDIA GPU: Fake GPU, 4096 MiB, driver 610.88" in out
    said = "This computer has an NVIDIA GPU, so the program files come in their GPU build: about 2.5 GB more to download."
    assert said in out and out.index(said) < out.index("No more questions.") < out.index("[3/7] Program files")
    assert "would: python -m pip " + CUDA_TORCH + " (driver 528.33 or newer), check torch.cuda on the GPU" in out
    assert "--force-reinstall --no-deps torch --index-url https://download.pytorch.org/whl/cpu" in out  # (the way back)
    assert "5.0 GB  program files, GPU build (to download)" in out
    assert PAGE_MODELS_QUESTION + " [Y/n] (dry run" in out and "so Enter here means yes" in out
    assert "?" not in out[out.index("[3/7]"):]  # nothing asked about it


@pytest.mark.parametrize("line, said", [
    ("NVIDIA GeForce RTX 5070, 12227 MiB, 610.88, 12.0",
     "come in their GPU build: about 1.9 GB more to download."),  # Blackwell: cu130
    ("Fake GPU, 4096 MiB, 525.60, 7.5",
     "The GPU build needs an NVIDIA driver of version 528.33 or newer, and this one is 525.60: the program files use "
     "their CPU build."),
    ("NVIDIA GeForce RTX 5070, 12227 MiB, 576.02, 12.0",
     "The GPU build needs an NVIDIA driver of version 580.00 or newer, and this one is 576.02"),
    ("NVIDIA Tesla K80, 11441 MiB, 470.82, 3.7",
     "This NVIDIA GPU is older than the GPU build supports: the program files use their CPU build."),
])
def test_the_gpu_and_its_driver_choose_the_build(tmp_path, line, said):
    co = _without_the_model(tmp_path)
    r = _run(co / "install.ps1", "-DryRun", env=_tools(tmp_path, gpu=line))
    assert r.returncode == 0, r.stdout + r.stderr
    assert said in r.stdout
    if "GPU build:" in said:
        assert "--index-url https://download.pytorch.org/whl/cu130 (driver 580.00 or newer)" in r.stdout
    else:
        assert "would: python -m pip " + CPU_TORCH in r.stdout and "cu1" not in r.stdout
    assert PAGE_MODELS_QUESTION + " [Y/n]" in r.stdout  # (without torch's GPU build through the Vulkan build)
    if "driver" in said:
        assert "To use the GPU, update the driver and run install.cmd again." in r.stdout


def test_a_driver_too_old_to_say_its_compute_capability_is_asked_without_it(tmp_path):
    co = _without_the_model(tmp_path)
    env = _tools(tmp_path)
    (tmp_path / "bin" / "nvidia-smi.cmd").write_text(
        '@echo off\nset "a=%*"\nif not "%a:compute_cap=%"=="%a%" exit /b 2\necho Old GPU, 2048 MiB, 472.12\n')
    r = _run(co / "install.ps1", "-DryRun", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "NVIDIA GPU: Old GPU, 2048 MiB, driver 472.12" in r.stdout
    assert "version 528.33 or newer, and this one is 472.12" in r.stdout


def _constants(*names: str) -> str:
    """install.ps1's assignments of the variables *names* ("$TorchCudaBuilds", ...), as it has them: an array to its
    end, anything else to the end of its line."""
    text = (ROOT / "install.ps1").read_text(encoding="ascii").replace("\r\n", "\n")
    out = ""
    for name in names:
        start = text.index(f"\n{name} = ") + 1
        end = text.index("})", start) + 2 if text[start:].startswith(f"{name} = @(") else text.index("\n", start)
        out += text[start:end].strip() + "\n"
    return out


def _decide(torch: str, gpu: str | None, from_update: bool = False, intel: bool | None = None,
            amd: str | None = None) -> str:
    """Get-TorchPlan as install.ps1 has it, for a torch of the kind *torch* there ('none', 'cpu', 'cuda', 'xpu',
    'rocm') and what nvidia-smi says (*gpu*; None: it does not answer), and a person's answer to the question on the
    build for an Intel GPU (*intel*; None: no fourth argument, as the run passes none before that question) or a yes to
    AMD's build for an AMD GPU of the family *amd* (its fifth): "<build> <action> <uses the GPU> <note> <index>", the
    index that of the build planned (the CUDA build's, else '-', unless it is 'xpu'; the family for 'rocm', 'rocm' for
    one kept)."""
    constants = _constants("$TorchCudaBuilds", "$TorchXpuBuild", "$TorchRocmBuild")
    gpu_value = "$null" if gpu is None else "(ConvertTo-NvidiaGpu '" + gpu + "')"
    intel_value = "" if intel is None and amd is None else f" ${str(bool(intel)).lower()}"
    amd_value = "" if amd is None else (f" ([pscustomobject]@{{ Family = '{amd}'; "
                                        f"Index = 'https://repo.amd.com/rocm/whl/{amd}/' }})")
    command = (_functions("Get-TorchPlan", "Get-CudaBuild", "ConvertTo-NvidiaGpu") + constants
               + f"$p = Get-TorchPlan ([pscustomobject]@{{ Kind = '{torch}'; Version = '' }}) {gpu_value} "
               + f"${str(from_update).lower()}{intel_value}{amd_value}; "
               + "$i = '-'; if ($p.Build -eq 'xpu') { $i = $p.Xpu.Index.Split('/')[-1] } "
               + "elseif ($p.Build -eq 'rocm') { $i = $(if ($p.Rocm.Family) { $p.Rocm.Family } else { 'rocm' }) } "
               + "elseif ($p.Cuda) { $i = $p.Cuda.Index.Split('/')[-1] }; "
               + "\"$($p.Build) $($p.Action) $($p.UsesGpu) $(if ($p.Note) { $p.Note } else { '-' }) $i\"")
    r = _ps(RUN_SHELL, command)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


TURING = "NVIDIA GeForce GTX 1660 Ti, 6144 MiB, 610.88, 7.5"


@pytest.mark.parametrize("torch, gpu, from_update, decided", [
    ("none", None, False, "cpu install False - -"),  # no NVIDIA GPU, or nvidia-smi failed: as before
    ("none", TURING, False, "cuda install True - cu126"),
    ("none", "Quadro M4000, 8126 MiB, 610.88, 5.2", False, "cuda install True - cu126"),  # Maxwell: the last cu126
    ("none", "RTX PRO 6000, 97887 MiB, 610.88, 12.0", False, "cuda install True - cu130"),  # Blackwell
    ("none", "B200, 183359 MiB, 580.65, 10.0", False, "cuda install True - cu130"),
    ("none", "RTX 5090, 32607 MiB, 576.88, 12.0", False, "cpu install False driver -"),
    ("none", "GTX 1080, 8192 MiB, 528.33, 6.1", False, "cuda install True - cu126"),  # just new enough
    ("none", "GTX 1080, 8192 MiB, 527.56, 6.1", False, "cpu install False driver -"),
    ("none", "GTX 1080, 8192 MiB, 472.12", False, "cpu install False driver -"),  # no compute_cap: the first build
    ("none", "Tesla K40, 11441 MiB, 470.82, 3.5", False, "cpu install False gpu -"),
    ("none", "Some GPU", False, "cuda install True - cu126"),  # what is not said is not held against it
    ("cpu", TURING, False, "cuda replace True - cu126"),  # install.cmd again: the CPU build makes way
    ("cpu", TURING, True, "cpu keep False update cu126"),  # an update keeps it, and says how
    ("cpu", None, False, "cpu keep False - -"),
    ("cpu", None, True, "cpu keep False - -"),
    ("cpu", "GTX 1080, 8192 MiB, 527.56, 6.1", False, "cpu keep False driver -"),
    ("cuda", TURING, False, "cuda keep True - cu126"),  # a CUDA build is kept, as always
    ("cuda", TURING, True, "cuda keep True - cu126"),
    ("cuda", None, False, "cuda keep False - -"),
])
def test_what_the_program_files_get(torch, gpu, from_update, decided):
    assert _decide(torch, gpu, from_update) == decided


@pytest.mark.parametrize("torch, gpu, from_update, intel, decided", [
    ("none", None, False, False, "cpu install False - -"),  # a no changes nothing
    ("cpu", None, False, False, "cpu keep False - -"),
    ("none", None, False, True, "xpu install True - xpu"),  # a yes on a computer without an NVIDIA GPU
    ("cpu", None, False, True, "xpu replace True - xpu"),  # install.cmd again: the CPU build makes way after a yes
    ("cpu", None, True, True, "cpu keep False - -"),  # an update never takes it
    ("none", TURING, False, True, "cuda install True - cu126"),  # beside an NVIDIA GPU a yes counts for nothing
    ("cuda", None, False, True, "cuda keep False - -"),
    ("xpu", None, False, False, "xpu keep True - xpu"),  # the build for an Intel GPU there is kept,
    ("xpu", None, True, False, "xpu keep True - xpu"),  # by an update too,
    ("xpu", TURING, False, False, "xpu keep True - xpu"),  # and never replaced by the CUDA build unasked
    ("xpu", TURING, True, False, "xpu keep True - xpu"),
])
def test_the_build_for_an_intel_gpu_comes_only_after_a_yes_and_stays(torch, gpu, from_update, intel, decided):
    assert _decide(torch, gpu, from_update, intel) == decided
    if torch == "xpu":
        assert _decide(torch, gpu, from_update) == decided  # (the plan before the question)


@pytest.mark.parametrize("torch, gpu, from_update, amd, decided", [
    ("none", None, False, None, "cpu install False - -"),  # a no (or no question) changes nothing
    ("cpu", None, False, None, "cpu keep False - -"),
    ("none", None, False, "gfx120X-all", "rocm install True - gfx120X-all"),  # a yes without an NVIDIA GPU
    ("none", None, False, "gfx1151", "rocm install True - gfx1151"),
    ("cpu", None, False, "gfx110X-all", "rocm replace True - gfx110X-all"),  # install.cmd again: the CPU build goes
    ("cpu", None, True, "gfx110X-all", "cpu keep False - -"),  # an update never takes it
    ("none", TURING, False, "gfx120X-all", "cuda install True - cu126"),  # beside an NVIDIA GPU a yes is nothing
    ("cuda", None, False, "gfx120X-all", "cuda keep False - -"),
    ("xpu", None, False, "gfx120X-all", "xpu keep True - xpu"),  # (never asked with a GPU build there)
    ("rocm", None, False, None, "rocm keep True - rocm"),  # AMD's build there is kept,
    ("rocm", None, True, None, "rocm keep True - rocm"),  # by an update too,
    ("rocm", TURING, False, None, "rocm keep True - rocm"),  # and never replaced by the CUDA build unasked
    ("rocm", TURING, True, None, "rocm keep True - rocm"),
])
def test_the_build_for_an_amd_gpu_comes_only_after_a_yes_and_stays(torch, gpu, from_update, amd, decided):
    assert _decide(torch, gpu, from_update, amd=amd) == decided
    if torch == "rocm":
        assert _decide(torch, gpu, from_update) == decided  # (the plan before the question)


@pytest.mark.parametrize("line, parsed", [
    ("NVIDIA GeForce GTX 1660 Ti, 6144 MiB, 610.88, 7.5", "NVIDIA GeForce GTX 1660 Ti|6144|610.88|610.88|7.5"),
    ("  NVIDIA RTX A2000 Laptop GPU , 4096 MiB , 566.03 , 8.6 ", "NVIDIA RTX A2000 Laptop GPU|4096|566.3|566.03|8.6"),
    ("Old GPU, 2048 MiB, 472.12", "Old GPU|2048|472.12|472.12|-"),
    ("Odd GPU, [N/A], [N/A], [N/A]", "Odd GPU|0|-||-"),
    ("", "none"),
])
def test_nvidia_smi_s_line_is_read_field_by_field(line, parsed):
    command = (_functions("ConvertTo-NvidiaGpu") + f"$g = ConvertTo-NvidiaGpu '{line}'; "
               + "if ($null -eq $g) { 'none' } else { \"$($g.Name)|$($g.MemoryMb)|$(if ($g.Driver) { $g.Driver } else { '-' })"
               + "|$($g.DriverText)|$(if ($g.Compute) { $g.Compute } else { '-' })\" }")
    r = _ps(RUN_SHELL, command)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == parsed


def test_the_gpu_is_found_without_any_network():
    text = (ROOT / "install.ps1").read_text(encoding="ascii")
    body = text[text.index("function Find-NvidiaSmi"):text.index("function Get-CudaBuild")]
    for word in ("Invoke-WebRequest", "Invoke-RestMethod", "WebClient", "http", "pip"):
        assert word not in body, word


_TORCH = '''__version__ = "2.14.1+{kind}"


class version:
    cuda = {cuda!r}


class cuda:
    @staticmethod
    def is_available():
        return {usable!r}


class _Tensor:
    def __add__(self, other):
        return self

    def sum(self):
        return self

    def item(self):
        return 4


def ones(*args, **kwargs):
    return _Tensor()
'''
# what the stand-in torch of the build for an Intel GPU has besides
_XPU = '''

class xpu:
    @staticmethod
    def is_available():
        return {usable!r}
'''
# ... and that of AMD's build for an AMD GPU (which answers through torch.cuda, with no CUDA version)
_ROCM = '''
version.hip = "7.13.0"
'''
ROCM_VERSION = "2.11.0+rocm7.13.0"  # (the stand-in's version for AMD's build)


def _torch_install(co: Path, tmp: Path, *, torch: str = "none", gpu: str | None = GPU) -> dict:
    """`_whole_install` on a computer whose nvidia-smi says *gpu*, with *torch* ('none', 'cpu', 'cuda', 'xpu' or
    'rocm') in the program files and a pip that installs a stand-in torch from the index it is given: the build named
    by the index (cu126 a CUDA 12.6 one, xpu the build for an Intel GPU, any index on repo.amd.com AMD's build for an
    AMD GPU), which runs on the GPU unless ``cuda-unusable`` (for xpu ``xpu-unusable``, for AMD's ``rocm-unusable``) is
    in fake_modules; ``cuda-pip-fails`` (``xpu-pip-fails``, ``rocm-pip-fails``) there fails that GPU build's install,
    and `_fail` with 'torch' any build's. Everything else pip is asked agrees; its calls go to ``pip-calls.txt``."""
    env = _whole_install(co, tmp)
    fake = tmp / "fake_modules"
    (fake / "pip.py").write_text(
        "import sys\nfrom pathlib import Path\n" + _failing(tmp) +
        "here = Path(__file__).parent\nargs = sys.argv[1:]\n"
        'with open(here / "pip-calls.txt", "a") as f:\n    f.write(" ".join(args) + "\\n")\n'
        'if "torch" in args and "--index-url" in args:\n'
        '    failed = _failing("torch")\n'
        '    if failed:\n        sys.exit(failed)\n'
        '    index = args[args.index("--index-url") + 1]\n'
        '    kind = "rocm" if "repo.amd.com" in index else index.rstrip("/").rsplit("/", 1)[-1]\n'
        '    gpu = kind if kind in ("xpu", "rocm") else "cuda"\n'
        '    if kind != "cpu" and (here / (gpu + "-pip-fails")).exists():\n        sys.exit(1)\n'
        '    cuda = None if kind in ("cpu", "xpu", "rocm") else kind[2:4] + "." + kind[4:]\n'
        '    usable = kind not in ("cpu", "xpu") and not (here / (gpu + "-unusable")).exists()\n'
        f'    text = {_TORCH!r}.format(kind="rocm7.13.0" if kind == "rocm" else kind, cuda=cuda, usable=usable)\n'
        '    if kind == "xpu":\n'
        f'        text += {_XPU!r}.format(usable=not (here / "xpu-unusable").exists())\n'
        '    if kind == "rocm":\n'
        f'        text = text.replace("2.14.1+", "2.11.0+") + {_ROCM!r}\n'
        '    (here / "torch.py").write_text(text)\n'
        "sys.exit(0)\n")
    if torch == "none":
        (fake / "torch.py").write_text("raise ImportError\n")
    elif torch == "xpu":
        (fake / "torch.py").write_text(_TORCH.format(kind="xpu", cuda=None, usable=False) + _XPU.format(usable=True))
    elif torch == "rocm":
        (fake / "torch.py").write_text(_TORCH.format(kind="rocm7.13.0", cuda=None, usable=True).replace(
            "2.14.1+", "2.11.0+") + _ROCM)
    else:
        kind = "cpu" if torch == "cpu" else "cu126"
        (fake / "torch.py").write_text(_TORCH.format(kind=kind, cuda=None if torch == "cpu" else "12.6",
                                                     usable=torch != "cpu"))
    smi = "@echo off\nexit /b 1\n" if gpu is None else f"@echo off\necho {gpu}\n"
    (tmp / "bin" / "nvidia-smi.cmd").write_text(smi)
    env["PYTHONDONTWRITEBYTECODE"] = "1"  # the stand-in torch changes within a second
    _translation_there(co)
    return env


def _pip_calls(tmp: Path) -> list[str]:
    path = tmp / "fake_modules" / "pip-calls.txt"
    return [line for line in path.read_text().splitlines() if " torch " in f" {line} "] if path.exists() else []


needs_venv = pytest.mark.skipif(sys.prefix == sys.base_prefix, reason="needs a virtual environment's launcher to copy")


@needs_venv
def test_a_gpu_gets_the_gpu_build_and_enter_takes_the_page_models(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _torch_install(co, tmp_path)
    _answering(co / "install.ps1", {PAGE_MODELS_QUESTION: ""})
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert "asked:   " + PAGE_MODELS_QUESTION + " [Y/n] = " in out
    assert out.index("so Enter here means yes") < out.index("asked:   " + PAGE_MODELS_QUESTION)
    reading = (co / "setup-args.txt").read_text().splitlines()[0]
    assert "--agreed" in reading and "--skip-page-models" not in reading
    assert _pip_calls(tmp_path) == [CUDA_TORCH]
    assert "Downloading the GPU build of the program files (about 2.6 GB)." in out
    assert "ok: program files ready, GPU build" in out and "TASlation is installed." in out
    assert "warning" not in out and FELL_BACK not in out


@needs_venv
def test_without_a_gpu_enter_leaves_the_page_models_out_and_the_cpu_build_comes(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _torch_install(co, tmp_path, gpu=None)
    _answering(co / "install.ps1", {PAGE_MODELS_QUESTION: ""})
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert "asked:   " + PAGE_MODELS_QUESTION + " [y/N] = " in out and "Enter here means yes" not in out
    assert "--skip-page-models" in (co / "setup-args.txt").read_text().splitlines()[0]
    assert _pip_calls(tmp_path) == [CPU_TORCH]  # exactly as before
    # nothing of a GPU but the one line on the translation program's build (CPU_CHOSEN)
    assert out.count(CPU_CHOSEN) == 1 and "GPU" not in out.replace(CPU_CHOSEN, "") and "TASlation is installed." in out


@needs_venv
@pytest.mark.parametrize("switches", [(), ("-Yes",)], ids=["no console", "with -Yes"])
def test_nobody_s_enter_takes_the_page_models_on_a_gpu_either(tmp_path, switches):
    co = _fake_checkout(tmp_path)
    env = _torch_install(co, tmp_path)
    r = _run(co / "install.ps1", *switches, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    answer = "(-Yes does not answer this" if switches else "n (no console to ask)"
    assert PAGE_MODELS_QUESTION + " [Y/n] " + answer in out
    assert "--skip-page-models" in (co / "setup-args.txt").read_text().splitlines()[0]
    assert _pip_calls(tmp_path) == [CUDA_TORCH]  # the GPU build is no question: it comes all the same


@needs_venv
def test_a_gpu_build_that_does_not_run_gives_way_to_the_cpu_build(tmp_path):
    """A GPU build that installed and does not run is replaced by the CPU build, torch alone."""
    co = _fake_checkout(tmp_path)
    env = _torch_install(co, tmp_path)
    (tmp_path / "fake_modules" / "cuda-unusable").write_text("")
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert _pip_calls(tmp_path) == [CUDA_TORCH, CPU_AGAIN]
    assert out.count("warning: " + FELL_BACK) == 1 and out.count(FELL_BACK) == 2  # (said, and listed at the end)
    assert "ok: program files ready" in out and "GPU build" not in out.split(FELL_BACK)[-1].split("warning(s)")[0]
    assert "TASlation is installed." in out and "Attempt " not in out
    assert "cpu" in (tmp_path / "fake_modules" / "torch.py").read_text()


GPU_FAILED = "the GPU build of the program files did not download (exit code 1)"


@needs_venv
def test_a_gpu_build_that_does_not_download_is_tried_three_times_and_stops_the_install(tmp_path):
    """A download that still fails stops the run, the GPU build's too: the CPU build would come from the same server,
    and the person is told to run install.cmd again rather than left with a build they did not get told of."""
    co = _fake_checkout(tmp_path)
    env = _torch_install(co, tmp_path)
    (tmp_path / "fake_modules" / "cuda-pip-fails").write_text("")
    r = _run(co / "install.ps1", env=env)
    _stopped(r, tmp_path, GPU_FAILED + "; tried 3 times. Check the network and the disk space.")
    assert _pip_calls(tmp_path) == [CUDA_TORCH] * 3 and FELL_BACK not in r.stdout
    assert _attempts_said(r.stdout) == [f"Attempt {n} of 3: {GPU_FAILED}. Trying again in 15 seconds." for n in (1, 2)]
    assert _waits(tmp_path) == [15, 15] and "[4/7]" not in r.stdout


@pytest.mark.parametrize("record, listed, left", [
    (None, "False", ["sympy"]),  # no torch at all: pip brings the CPU build as always
    (True, "True", ["functorch", "sympy", "torch", "torch-2.14.1+cu126.dist-info", "torchgen"]),  # pip's to replace
    (False, "False", ["sympy"]),  # unpacking stopped half way: no RECORD, so pip could not replace it
], ids=["none", "whole", "half unpacked"])
def test_a_gpu_build_left_half_unpacked_is_taken_out_for_the_cpu_build(tmp_path, record, listed, left):
    """Seen for real: a GPU build whose unpacking stopped (there a path too long; a full disk does the same) leaves
    torch without its RECORD file, and pip then refuses to uninstall it or to put the CPU build over it."""
    site = tmp_path / "venv" / "Lib" / "site-packages"
    (site / "sympy").mkdir(parents=True)
    if record is not None:
        info = site / "torch-2.14.1+cu126.dist-info"
        info.mkdir()
        (info / "METADATA").write_text("Name: torch\n")
        if record:
            (info / "RECORD").write_text("")
        for name in ("torch", "torchgen", "functorch"):
            (site / name / "lib").mkdir(parents=True)
            (site / name / "lib" / "part.dll").write_text("")
    command = (_functions("Clear-HalfInstalledTorch", "Write-Detail", "T")
               + f"$DryRun = $false; $VenvPy = '{tmp_path / 'venv' / 'Scripts' / 'python.exe'}'; Clear-HalfInstalledTorch")
    r = _ps(RUN_SHELL, command)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == listed
    assert sorted(p.name for p in site.iterdir()) == left


@needs_venv
def test_a_cpu_build_on_a_gpu_is_replaced_and_one_that_does_not_download_stays(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _torch_install(co, tmp_path, torch="cpu")
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert ("This computer has an NVIDIA GPU: the CPU build of the program files here is replaced by their GPU build "
            "(about 2.6 GB to download).") in r.stdout
    assert _pip_calls(tmp_path) == [CUDA_TORCH.replace("--no-cache-dir", "--no-cache-dir --force-reinstall --no-deps")]
    assert "ok: program files ready, GPU build" in r.stdout

    # a GPU build that does not download over an installation that works: the run stops, its CPU build stays as it
    # was (not fetched again), and the Start menu keeps starting it
    (tmp_path / "fake_modules" / "pip-calls.txt").unlink()
    (tmp_path / "fake_modules" / "torch.py").write_text(_TORCH.format(kind="cpu", cuda=None, usable=False))
    (tmp_path / "fake_modules" / "cuda-pip-fails").write_text("")
    _starting_taslation(tmp_path)
    r = _run(co / "install.ps1", env=env)
    _stopped(r, tmp_path, GPU_FAILED + "; tried 3 times. Check the network and the disk space.", installed=True)
    assert len(_pip_calls(tmp_path)) == 3 and FELL_BACK not in r.stdout
    assert "cpu" in (tmp_path / "fake_modules" / "torch.py").read_text()
    assert (tmp_path / "start menu" / "TASlation.lnk").is_file() and STARTS_AS_IT_IS in r.stdout


@needs_venv
@pytest.mark.parametrize("variable", ["TASLATION_UPDATING", "TASLATION_UPDATE_PAUSE"],
                         ids=["update.ps1", "an earlier update.cmd"])
def test_an_update_keeps_a_cpu_build_and_says_how_to_get_the_gpu_build(tmp_path, variable):
    co = _fake_checkout(tmp_path)
    env = _torch_install(co, tmp_path, torch="cpu")
    env[variable] = "1"
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert _pip_calls(tmp_path) == [] and "ok: already there; kept" in out
    assert "This computer has an NVIDIA GPU, but the program files here are their CPU build, which an update keeps." in out
    assert "To use the GPU, run install.cmd: it fetches their GPU build (about 2.6 GB)." in out
    assert PAGE_MODELS_QUESTION + " [Y/n] n (no console to ask)" in out  # (LaMa runs through the Vulkan build here)


@needs_venv
def test_a_cuda_build_there_is_kept_and_makes_yes_the_default(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _torch_install(co, tmp_path, torch="cuda")
    _answering(co / "install.ps1", {PAGE_MODELS_QUESTION: ""})
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert _pip_calls(tmp_path) == [] and "asked:   " + PAGE_MODELS_QUESTION + " [Y/n] = " in r.stdout
    assert "--skip-page-models" not in (co / "setup-args.txt").read_text().splitlines()[0]


@pytest.mark.skipif(sys.prefix == sys.base_prefix, reason="needs a virtual environment's launcher to copy")
@pytest.mark.parametrize("switches", [(), ("-Yes",)], ids=["plain", "with -Yes"])
def test_install_keeps_a_cuda_build(tmp_path, switches):
    co = _fake_checkout(tmp_path)
    calls = _fake_venv(co, tmp_path, ("2.14.1+cu126", "12.6"))
    env = _tools(tmp_path)
    env["PYTHONPATH"] = str(calls.parent)
    r = _run(co / "install.ps1", "-DryRun", *switches, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "CUDA build already installed (torch 2.14.1+cu126); kept" in r.stdout


INTEL_QUESTION = "Try the experimental build for the Intel GPU?"
INTEL_SAID = ["This computer has an Intel Arc GPU (Intel(R) Arc(TM) A770 Graphics). TASlation can try to read pages on "
              "it with an EXPERIMENTAL build of the program files.",
              "The project could not test it on an Intel GPU. It needs a current Intel graphics driver.",
              "It is about 1.5 GB to download instead of 0.13 GB. When it does not work, TASlation reads pages on the "
              "processor, as without it."]
XPU_TORCH = "install --disable-pip-version-check --no-cache-dir torch --index-url https://download.pytorch.org/whl/xpu"
XPU_ALONE = XPU_TORCH.replace("--no-cache-dir", "--no-cache-dir --force-reinstall --no-deps")
XPU_FAILED = "the Intel GPU build of the program files did not download (exit code 1)"
XPU_READY = "ok: program files ready, Intel GPU build (experimental)"


@pytest.mark.parametrize("adapters, offered", [
    ([ARC], "Intel(R) Arc(TM) A770 Graphics"),
    ([INTEL, ARC], "Intel(R) Arc(TM) A770 Graphics"),  # an Arc card beside the integrated GPU
    ([_adapter("Intel(R) Arc(TM) Graphics", "Intel Corporation", "PCI\\VEN_8086&DEV_7D55&SUBSYS_0&REV_08\\3&1")],
     "Intel(R) Arc(TM) Graphics"),  # a Core Ultra processor's Arc graphics
    ([INTEL], None),  # UHD Graphics
    ([_adapter("Intel(R) Iris(R) Xe Graphics", "Intel Corporation", "PCI\\VEN_8086&DEV_9A49&SUBSYS_0&REV_01\\3&1")],
     None),
    ([_adapter("Intel(R) Arc(TM) A770 Graphics", "(Standard display types)", ARC["DeviceId"])], None),  # no driver
    ([_adapter("Microsoft Basic Display Adapter", "(Standard display types)", ARC["DeviceId"])], None),
    ([_adapter(ARC["Name"], ARC["Maker"], ARC["DeviceId"], problem=43)], None),  # a device that does not work
    ([_adapter(ARC["Name"], ARC["Maker"], "ROOT\\DISPLAY\\0000")], None),  # not on the PCI bus
    ([_adapter("Intel(R) Search Graphics", "Intel Corporation", ARC["DeviceId"])], None),  # "arc" inside a word
    ([AMD, NVIDIA], None),
    ([], None),
], ids=["Arc card", "Arc beside UHD", "Core Ultra", "UHD", "Iris Xe", "Arc without its driver", "basic adapter",
        "not working", "not on the PCI bus", "a word with arc", "other makers", "none"])
def test_the_build_for_an_intel_gpu_is_offered_only_for_an_intel_arc_gpu(adapters, offered):
    listed = json.dumps(adapters)
    command = (_functions("Get-IntelArcGpu") + f"$a = '{listed}' | ConvertFrom-Json; "
               "$g = Get-IntelArcGpu @($a); if ($g) { $g.Name } else { 'none' }")
    r = _ps(RUN_SHELL, command)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == (offered or "none")


def test_an_intel_arc_gpu_without_an_nvidia_gpu_gets_one_question_whose_enter_is_no(tmp_path):
    co = _without_the_model(tmp_path)
    _adapters(tmp_path, INTEL, ARC)
    r = _run(co / "install.ps1", "-DryRun", env=_tools(tmp_path, gpu=None))
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert INTEL_QUESTION + " [y/N] (dry run: would ask; counted as n)" in out
    assert [out.index(line) for line in INTEL_SAID] == sorted(out.index(line) for line in INTEL_SAID)
    assert out.index(INTEL_SAID[-1]) < out.index(INTEL_QUESTION) < out.index(PAGE_MODELS_QUESTION) < out.index(
        "No more questions.")
    assert "would: python -m pip " + CPU_TORCH in out and "whl/xpu" not in out  # the no: as before
    assert PAGE_MODELS_QUESTION + " [Y/n] (dry run" in out  # (the models run through the Vulkan build)


def test_only_a_person_answers_the_question_on_the_intel_build(tmp_path):
    co = _without_the_model(tmp_path)
    _adapters(tmp_path, ARC)
    r = _run(co / "install.ps1", "-DryRun", "-Yes", env=_tools(tmp_path, gpu=None))
    assert r.returncode == 0, r.stdout + r.stderr
    assert INTEL_QUESTION + " [y/N] n (-Yes does not answer this: only a person does)" in r.stdout
    assert "whl/xpu" not in r.stdout


@pytest.mark.parametrize("gpu, adapters", [(GPU, (ARC, NVIDIA)), (None, (INTEL,)), (None, ())],
                         ids=["beside an NVIDIA GPU", "Intel's UHD Graphics", "no adapter listed"])
def test_no_question_on_the_intel_build_beside_an_nvidia_gpu_or_without_an_arc_gpu(tmp_path, gpu, adapters):
    co = _without_the_model(tmp_path)
    _adapters(tmp_path, *adapters)
    r = _run(co / "install.ps1", "-DryRun", env=_tools(tmp_path, gpu=gpu))
    assert r.returncode == 0, r.stdout + r.stderr
    assert INTEL_QUESTION not in r.stdout and "Intel Arc" not in r.stdout and "whl/xpu" not in r.stdout


@pytest.mark.skipif(sys.prefix == sys.base_prefix, reason="needs a virtual environment's launcher to copy")
def test_install_keeps_a_build_for_an_intel_gpu(tmp_path):
    co = _fake_checkout(tmp_path)
    calls = _fake_venv(co, tmp_path, ("2.15.0+xpu", None))
    _adapters(tmp_path, ARC)
    env = _tools(tmp_path, gpu=None)
    env["PYTHONPATH"] = str(calls.parent)
    r = _run(co / "install.ps1", "-DryRun", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Intel GPU build (experimental) already installed (torch 2.15.0+xpu); kept" in r.stdout
    assert INTEL_QUESTION not in r.stdout  # (it is there: nothing to ask)


def _intel_install(co: Path, tmp: Path, *, torch: str = "none") -> dict:
    """`_torch_install` on a computer without an NVIDIA GPU whose display adapters are Intel's UHD Graphics and an Arc
    card, with the translation program's Vulkan build there."""
    env = _torch_install(co, tmp, torch=torch, gpu=None)
    _engine_there(co, "vulkan")
    _adapters(tmp, INTEL, ARC)
    return env


@needs_venv
def test_a_yes_on_an_intel_arc_gpu_installs_its_build_and_enter_takes_the_page_models(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _intel_install(co, tmp_path)
    _answering(co / "install.ps1", {INTEL_QUESTION: "y", PAGE_MODELS_QUESTION: ""})
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert "asked:   " + INTEL_QUESTION + " [y/N] = y" in out and all(line in out for line in INTEL_SAID)
    assert "asked:   " + PAGE_MODELS_QUESTION + " [Y/n] = " in out  # TASlation's default there, as on a GPU
    assert "--skip-page-models" not in (co / "setup-args.txt").read_text().splitlines()[0]
    assert _pip_calls(tmp_path) == [XPU_TORCH]
    assert "Downloading the experimental build of the program files for the Intel GPU (about 1.5 GB)." in out
    assert XPU_READY in out and "TASlation is installed." in out
    assert "warning" not in out and FELL_BACK not in out
    assert "xpu" in (tmp_path / "fake_modules" / "torch.py").read_text()


@needs_venv
def test_enter_on_the_intel_question_leaves_everything_as_before(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _intel_install(co, tmp_path)
    _answering(co / "install.ps1", {INTEL_QUESTION: "", PAGE_MODELS_QUESTION: ""})
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert "asked:   " + INTEL_QUESTION + " [y/N] = " in out
    assert "asked:   " + PAGE_MODELS_QUESTION + " [Y/n] = " in out  # (the models run through the Vulkan build)
    assert "--skip-page-models" not in (co / "setup-args.txt").read_text().splitlines()[0]
    assert _pip_calls(tmp_path) == [CPU_TORCH] and "Intel GPU build" not in out and "TASlation is installed." in out


@needs_venv
def test_a_yes_replaces_a_cpu_build_with_torch_alone_and_then_what_it_needs_besides(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _intel_install(co, tmp_path, torch="cpu")
    _answering(co / "install.ps1", {INTEL_QUESTION: "y"})
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert _pip_calls(tmp_path) == [XPU_ALONE, XPU_TORCH]
    assert XPU_READY in r.stdout and FELL_BACK not in r.stdout


@needs_venv
@pytest.mark.parametrize("torch", ["none", "cpu"])
def test_an_intel_build_that_does_not_run_gives_way_to_the_cpu_build(tmp_path, torch):
    co = _fake_checkout(tmp_path)
    env = _intel_install(co, tmp_path, torch=torch)
    (tmp_path / "fake_modules" / "xpu-unusable").write_text("")
    _answering(co / "install.ps1", {INTEL_QUESTION: "y"})
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    first = [XPU_TORCH] if torch == "none" else [XPU_ALONE, XPU_TORCH]
    assert _pip_calls(tmp_path) == first + [CPU_AGAIN]  # torch alone again, as after the CUDA build
    assert out.count("warning: " + FELL_BACK) == 1 and XPU_READY not in out
    assert "ok: program files ready" in out and "TASlation is installed." in out
    assert "cpu" in (tmp_path / "fake_modules" / "torch.py").read_text()


@needs_venv
def test_an_intel_build_that_does_not_download_gives_way_to_the_cpu_build_without_a_stop(tmp_path):
    """Unlike the NVIDIA GPU's build, whose download failing stops the run: a person's yes to an experiment (for which
    the index may have no build for this Python) never leaves the installation unfinished."""
    co = _fake_checkout(tmp_path)
    env = _intel_install(co, tmp_path)
    (tmp_path / "fake_modules" / "xpu-pip-fails").write_text("")
    _answering(co / "install.ps1", {INTEL_QUESTION: "y"})
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert _pip_calls(tmp_path) == [XPU_TORCH] * 3 + [CPU_TORCH]  # nothing there: the CPU build as always
    assert _attempts_said(out) == [f"Attempt {n} of 3: {XPU_FAILED}. Trying again in 15 seconds." for n in (1, 2)]
    assert _waits(tmp_path) == [15, 15] and XPU_FAILED in _lines(out)
    assert out.count("warning: " + FELL_BACK) == 1 and "TASlation is installed." in out


@needs_venv
@pytest.mark.parametrize("variable", [None, "TASLATION_UPDATING"], ids=["install.cmd", "update.ps1"])
def test_a_build_for_an_intel_gpu_there_is_kept_and_nothing_is_asked_about_it(tmp_path, variable):
    co = _fake_checkout(tmp_path)
    env = _intel_install(co, tmp_path, torch="xpu")
    if variable:
        env[variable] = "1"
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert _pip_calls(tmp_path) == [] and "ok: already there; kept" in out
    assert INTEL_QUESTION not in out and "Intel Arc" not in out
    assert PAGE_MODELS_QUESTION + " [Y/n] n (no console to ask)" in out


@needs_venv
def test_an_update_never_asks_about_the_intel_build(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _intel_install(co, tmp_path, torch="cpu")
    env["TASLATION_UPDATING"] = "1"
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert _pip_calls(tmp_path) == [] and INTEL_QUESTION not in r.stdout and "ok: already there; kept" in r.stdout


AMD_MAKER = "Advanced Micro Devices, Inc."
RX9070 = _adapter("AMD Radeon RX 9070 XT", AMD_MAKER, "PCI\\VEN_1002&DEV_7550&SUBSYS_24171462&REV_C0\\6&1")
RYZEN_AI = _adapter("AMD Radeon(TM) 890M Graphics", AMD_MAKER, "PCI\\VEN_1002&DEV_150E&SUBSYS_0&REV_C1\\3&1")
AMD_QUESTION = "Try the experimental build for the AMD GPU?"
AMD_SAID = ["This computer has an AMD GPU (AMD Radeon RX 9070 XT). TASlation can try to read pages on it with an "
            "EXPERIMENTAL build of the program files, made by AMD.",
            "The project could not test it on an AMD GPU. It comes from AMD's own server (repo.amd.com) as a preview, "
            "and it needs a current AMD graphics driver.",
            "It is about 2.1 GB to download instead of 0.13 GB. When it does not work, TASlation reads pages on the "
            "processor, as without it."]
ROCM_TORCH = ("install --disable-pip-version-check --no-cache-dir torch "
              "--index-url https://repo.amd.com/rocm/whl/gfx120X-all/")
ROCM_ALONE = ROCM_TORCH.replace("--no-cache-dir", "--no-cache-dir --force-reinstall --no-deps")
ROCM_FAILED = "the AMD GPU build of the program files did not download (exit code 1)"
ROCM_READY = "ok: program files ready, AMD GPU build (experimental)"


def _amd_gpu(*adapters: dict) -> str:
    """Get-AmdRocmGpu as install.ps1 has it, of these display adapters: "<name>|<family>|<discrete>|<index>", or
    'none'."""
    command = (_functions("Get-AmdRocmGpu") + _constants("$TorchRocmBuild", "$AmdRocmFamilies")
               + f"$a = '{json.dumps(list(adapters))}' | ConvertFrom-Json; $g = Get-AmdRocmGpu @($a); "
               + "if ($g) { \"$($g.Name)|$($g.Family)|$($g.Discrete)|$($g.Index)\" } else { 'none' }")
    r = _ps(RUN_SHELL, command)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def _amd(name: str, **changed) -> dict:
    """An AMD display adapter named *name*, with AMD's driver, working, on the PCI bus (*changed*: other fields)."""
    return {**_adapter(name, AMD_MAKER, "PCI\\VEN_1002&DEV_7480&SUBSYS_0&REV_C0\\6&1"), **changed}


@pytest.mark.parametrize("name, family", [
    ("AMD Radeon RX 9070 XT", "gfx120X-all"),
    ("AMD Radeon RX 9070", "gfx120X-all"),
    ("AMD Radeon RX 9060 XT", "gfx120X-all"),
    ("AMD Radeon RX 7900 XTX", "gfx110X-all"),
    ("AMD Radeon RX 7900 XT", "gfx110X-all"),
    ("AMD Radeon RX 7900 GRE", "gfx110X-all"),
    ("AMD Radeon RX 7800 XT", "gfx110X-all"),
    ("AMD Radeon RX 7700 XT", "gfx110X-all"),
    ("AMD Radeon RX 7650 GRE", "gfx110X-all"),
    ("AMD Radeon RX 7600 XT", "gfx110X-all"),
    ("AMD Radeon RX 7600", "gfx110X-all"),
    ("AMD Radeon(TM) 8060S Graphics", "gfx1151"),
    ("AMD Radeon(TM) 8050S Graphics", "gfx1151"),
    ("AMD Radeon(TM) 890M Graphics", "gfx1150"),
    ("AMD Radeon 880M Graphics", "gfx1150"),
    # not offered: older families, the 700M-class integrated GPUs, the laptop RX 7000, PRO cards, names not listed
    ("AMD Radeon RX 6800 XT", None),
    ("AMD Radeon RX 6600", None),
    ("AMD Radeon RX 5700 XT", None),
    ("AMD Radeon(TM) 780M Graphics", None),
    ("AMD Radeon(TM) 760M Graphics", None),
    ("AMD Radeon(TM) 860M Graphics", None),
    ("AMD Radeon RX 7600M XT", None),
    ("AMD Radeon RX 7700S", None),
    ("AMD Radeon RX 9070 GRE", None),
    ("AMD Radeon RX 9060", None),
    ("AMD Radeon PRO W7900", None),
    ("AMD Radeon AI PRO R9700", None),
    ("AMD Radeon(TM) Graphics", None),
    ("AMD Radeon RX 79000", None),
])
def test_the_build_for_an_amd_gpu_is_offered_by_the_name_s_family(name, family):
    shown = _amd_gpu(_amd(name))
    if family is None:
        assert shown == "none"
    else:
        discrete = family.endswith("-all")
        assert shown == f"{name}|{family}|{discrete}|https://repo.amd.com/rocm/whl/{family}/"


@pytest.mark.parametrize("adapter", [
    _amd("AMD Radeon RX 9070 XT", Maker="(Standard display types)"),  # Windows' basic driver
    _amd("Microsoft Basic Display Adapter", Maker="(Standard display types)"),
    _amd("AMD Radeon RX 9070 XT", Problem=43),  # a device that does not work
    _amd("AMD Radeon RX 9070 XT", DeviceId="ROOT\\DISPLAY\\0000"),  # not on the PCI bus
    _adapter("AMD Radeon RX 9070 XT", AMD_MAKER, "PCI\\VEN_8086&DEV_7480&SUBSYS_0&REV_C0\\6&1"),  # not AMD's vendor
], ids=["no driver", "basic adapter", "not working", "not on the PCI bus", "another vendor"])
def test_the_build_for_an_amd_gpu_needs_amd_s_driver_and_a_working_device(adapter):
    assert _amd_gpu(adapter) == "none"


def test_a_card_comes_before_the_processor_s_graphics_and_other_makers_are_not_looked_at():
    assert _amd_gpu(RYZEN_AI, RX9070).split("|")[:2] == ["AMD Radeon RX 9070 XT", "gfx120X-all"]
    assert _amd_gpu(INTEL, ARC, NVIDIA).split("|")[0] == "none"
    assert _amd_gpu(_amd("AMD Radeon RX 9070 XT", Problem=None)).startswith("AMD Radeon RX 9070 XT|")  # (not said)


@pytest.mark.parametrize("amd, arc, chosen", [
    (RX9070, ARC, "rocm"),  # a Radeon card beside an Arc: the AMD GPU's
    (RX9070, _adapter("Intel(R) Arc(TM) Graphics", "Intel Corporation", "PCI\\VEN_8086&DEV_7D55&SUBSYS_0&REV_08\\3&1"),
     "rocm"),
    (RYZEN_AI, ARC, "xpu"),  # an AMD processor's graphics beside an Arc: the Arc is the card
    (RX9070, None, "rocm"),
    (RYZEN_AI, None, "rocm"),
    (None, ARC, "xpu"),
    (None, None, ""),
], ids=["Radeon card and Arc card", "Radeon card and Arc graphics", "Ryzen AI and Arc card", "Radeon card",
        "Ryzen AI", "Arc", "neither"])
def test_with_both_gpus_one_question_at_most_for_the_card(amd, arc, chosen):
    adapters = json.dumps([a for a in (amd, arc) if a is not None])
    command = (_functions("Select-ExperimentalBuild", "Get-AmdRocmGpu", "Get-IntelArcGpu")
               + _constants("$TorchRocmBuild", "$AmdRocmFamilies")
               + f"$a = '{adapters}' | ConvertFrom-Json; "
               + "\"[$(Select-ExperimentalBuild (Get-AmdRocmGpu @($a)) (Get-IntelArcGpu @($a)))]\"")
    r = _ps(RUN_SHELL, command)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == f"[{chosen}]"


def test_an_amd_gpu_without_an_nvidia_gpu_gets_one_question_whose_enter_is_no(tmp_path):
    co = _without_the_model(tmp_path)
    _adapters(tmp_path, RX9070)
    r = _run(co / "install.ps1", "-DryRun", env=_tools(tmp_path, gpu=None))
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert AMD_QUESTION + " [y/N] (dry run: would ask; counted as n)" in out
    assert [out.index(line) for line in AMD_SAID] == sorted(out.index(line) for line in AMD_SAID)
    assert out.index(AMD_SAID[-1]) < out.index(AMD_QUESTION) < out.index(PAGE_MODELS_QUESTION) < out.index(
        "No more questions.")
    assert "would: python -m pip " + CPU_TORCH in out and "repo.amd.com/rocm" not in out  # the no: as before
    assert PAGE_MODELS_QUESTION + " [Y/n] (dry run" in out and INTEL_QUESTION not in out


def test_only_a_person_answers_the_question_on_the_amd_build(tmp_path):
    co = _without_the_model(tmp_path)
    _adapters(tmp_path, RX9070)
    r = _run(co / "install.ps1", "-DryRun", "-Yes", env=_tools(tmp_path, gpu=None))
    assert r.returncode == 0, r.stdout + r.stderr
    assert AMD_QUESTION + " [y/N] n (-Yes does not answer this: only a person does)" in r.stdout
    assert "repo.amd.com/rocm" not in r.stdout


@pytest.mark.parametrize("gpu, adapters", [(GPU, (RX9070, NVIDIA)), (None, (_amd("AMD Radeon RX 6800 XT"),)),
                                           (None, (_amd("AMD Radeon(TM) 780M Graphics"),)), (None, ())],
                         ids=["beside an NVIDIA GPU", "an RX 6000 card", "a 780M", "no adapter listed"])
def test_no_question_on_the_amd_build_beside_an_nvidia_gpu_or_without_a_gpu_of_its_list(tmp_path, gpu, adapters):
    co = _without_the_model(tmp_path)
    _adapters(tmp_path, *adapters)
    r = _run(co / "install.ps1", "-DryRun", env=_tools(tmp_path, gpu=gpu))
    assert r.returncode == 0, r.stdout + r.stderr
    assert AMD_QUESTION not in r.stdout and "repo.amd.com" not in r.stdout


@pytest.mark.parametrize("adapters, asked, not_asked", [
    ((ARC, RX9070), AMD_QUESTION, INTEL_QUESTION),
    ((RYZEN_AI, ARC), INTEL_QUESTION, AMD_QUESTION),
], ids=["a Radeon card and an Arc card", "Ryzen AI graphics and an Arc card"])
def test_with_an_amd_gpu_and_an_intel_arc_gpu_only_one_question_comes(tmp_path, adapters, asked, not_asked):
    co = _without_the_model(tmp_path)
    _adapters(tmp_path, *adapters)
    r = _run(co / "install.ps1", "-DryRun", env=_tools(tmp_path, gpu=None))
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.count(asked + " [y/N]") == 1 and not_asked not in r.stdout


@pytest.mark.skipif(sys.prefix == sys.base_prefix, reason="needs a virtual environment's launcher to copy")
def test_install_keeps_a_build_for_an_amd_gpu(tmp_path):
    co = _fake_checkout(tmp_path)
    calls = _fake_venv(co, tmp_path, (ROCM_VERSION, None))
    _adapters(tmp_path, RX9070)
    env = _tools(tmp_path, gpu=None)
    env["PYTHONPATH"] = str(calls.parent)
    r = _run(co / "install.ps1", "-DryRun", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert f"AMD GPU build (experimental) already installed (torch {ROCM_VERSION}); kept" in r.stdout
    assert AMD_QUESTION not in r.stdout  # (it is there: nothing to ask)


def _amd_install(co: Path, tmp: Path, *, torch: str = "none") -> dict:
    """`_torch_install` on a computer without an NVIDIA GPU whose display adapter is a Radeon RX 9070 XT, with the
    translation program's Vulkan build there."""
    env = _torch_install(co, tmp, torch=torch, gpu=None)
    _engine_there(co, "vulkan")
    _adapters(tmp, RX9070)
    return env


@needs_venv
def test_a_yes_on_an_amd_gpu_installs_amd_s_build_over_the_cpu_build_and_enter_takes_the_page_models(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _amd_install(co, tmp_path)
    _answering(co / "install.ps1", {AMD_QUESTION: "y", PAGE_MODELS_QUESTION: ""})
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert "asked:   " + AMD_QUESTION + " [y/N] = y" in out and all(line in out for line in AMD_SAID)
    assert "asked:   " + PAGE_MODELS_QUESTION + " [Y/n] = " in out  # TASlation's default there, as on a GPU
    assert "--skip-page-models" not in (co / "setup-args.txt").read_text().splitlines()[0]
    # what torch needs comes with the CPU build from PyTorch's index, then AMD's torch alone and AMD's runtime from
    # AMD's index alone (never PyPI beside it)
    assert _pip_calls(tmp_path) == [CPU_TORCH, ROCM_ALONE, ROCM_TORCH]
    assert not any("--extra-index-url" in call for call in _pip_calls(tmp_path))
    assert "Downloading the experimental build of the program files for the AMD GPU (about 2.1 GB)." in out
    assert ROCM_READY in out and "TASlation is installed." in out
    assert "warning" not in out and FELL_BACK not in out
    assert ROCM_VERSION in (tmp_path / "fake_modules" / "torch.py").read_text()


@needs_venv
def test_enter_on_the_amd_question_leaves_everything_as_before(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _amd_install(co, tmp_path)
    _answering(co / "install.ps1", {AMD_QUESTION: "", PAGE_MODELS_QUESTION: ""})
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert "asked:   " + AMD_QUESTION + " [y/N] = " in out
    assert "asked:   " + PAGE_MODELS_QUESTION + " [Y/n] = " in out  # (the models run through the Vulkan build)
    assert "--skip-page-models" not in (co / "setup-args.txt").read_text().splitlines()[0]
    assert _pip_calls(tmp_path) == [CPU_TORCH] and "AMD GPU build" not in out and "TASlation is installed." in out


@needs_venv
def test_a_yes_on_an_amd_gpu_replaces_a_cpu_build_with_torch_alone_and_then_amd_s_runtime(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _amd_install(co, tmp_path, torch="cpu")
    _answering(co / "install.ps1", {AMD_QUESTION: "y"})
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert _pip_calls(tmp_path) == [ROCM_ALONE, ROCM_TORCH]
    assert ROCM_READY in r.stdout and FELL_BACK not in r.stdout


@needs_venv
@pytest.mark.parametrize("torch", ["none", "cpu"])
def test_an_amd_build_that_does_not_run_gives_way_to_the_cpu_build(tmp_path, torch):
    co = _fake_checkout(tmp_path)
    env = _amd_install(co, tmp_path, torch=torch)
    (tmp_path / "fake_modules" / "rocm-unusable").write_text("")
    _answering(co / "install.ps1", {AMD_QUESTION: "y"})
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    first = [CPU_TORCH] if torch == "none" else []
    assert _pip_calls(tmp_path) == first + [ROCM_ALONE, ROCM_TORCH, CPU_AGAIN]  # torch alone again
    assert out.count("warning: " + FELL_BACK) == 1 and ROCM_READY not in out
    assert "ok: program files ready" in out and "TASlation is installed." in out
    assert "cpu" in (tmp_path / "fake_modules" / "torch.py").read_text()


@needs_venv
@pytest.mark.parametrize("torch", ["none", "cpu"])
def test_an_amd_build_that_does_not_download_gives_way_to_the_cpu_build_without_a_stop(tmp_path, torch):
    """As the Intel GPU's: a person's yes to an experiment (whose index may have nothing for this Python, or be
    unreachable) never leaves the installation unfinished; the CPU build there (put in first where none was) stays."""
    co = _fake_checkout(tmp_path)
    env = _amd_install(co, tmp_path, torch=torch)
    (tmp_path / "fake_modules" / "rocm-pip-fails").write_text("")
    _answering(co / "install.ps1", {AMD_QUESTION: "y"})
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    first = [CPU_TORCH] if torch == "none" else []
    assert _pip_calls(tmp_path) == first + [ROCM_ALONE] * 3  # the CPU build there is not fetched again
    assert _attempts_said(out) == [f"Attempt {n} of 3: {ROCM_FAILED}. Trying again in 15 seconds." for n in (1, 2)]
    assert _waits(tmp_path) == [15, 15] and ROCM_FAILED in _lines(out)
    assert out.count("warning: " + FELL_BACK) == 1 and "TASlation is installed." in out
    assert "cpu" in (tmp_path / "fake_modules" / "torch.py").read_text()


@needs_venv
@pytest.mark.parametrize("variable", [None, "TASLATION_UPDATING"], ids=["install.cmd", "update.ps1"])
def test_a_build_for_an_amd_gpu_there_is_kept_and_nothing_is_asked_about_it(tmp_path, variable):
    co = _fake_checkout(tmp_path)
    env = _amd_install(co, tmp_path, torch="rocm")
    if variable:
        env[variable] = "1"
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert _pip_calls(tmp_path) == [] and "ok: already there; kept" in out
    assert AMD_QUESTION not in out and "repo.amd.com" not in out
    assert PAGE_MODELS_QUESTION + " [Y/n] n (no console to ask)" in out


@needs_venv
def test_an_update_never_asks_about_the_amd_build(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _amd_install(co, tmp_path, torch="cpu")
    env["TASLATION_UPDATING"] = "1"
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert _pip_calls(tmp_path) == [] and AMD_QUESTION not in r.stdout and "ok: already there; kept" in r.stdout


def test_every_server_pip_is_given_is_named_in_the_help():
    """The help's list of what is downloaded from where names the host of every index pip is given (PyTorch's,
    AMD's), and so do docs/INSTALL.md and its Japanese master."""
    text = (ROOT / "install.ps1").read_text(encoding="ascii")
    help_text = text[:text.index("#>")]
    constants = _constants("$TorchCpuIndex", "$TorchCudaBuilds", "$TorchXpuBuild", "$TorchRocmBuild")
    hosts = set(re.findall(r"'https://([^/']+)/", constants))
    assert hosts == {"download.pytorch.org", "repo.amd.com"}
    for host in hosts:
        assert host in help_text, host
        for doc in ("docs/INSTALL.md", "docs/INSTALL.ja.md"):
            assert host in (ROOT / doc).read_text(encoding="utf-8"), (doc, host)


def test_install_dry_run_counts_the_shortcut_and_says_how_to_start(tmp_path):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    r = _run(co / "install.ps1", "-DryRun", env=_tools(tmp_path))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Start menu?" not in r.stdout  # it is simply made
    assert "would: create the Start-menu shortcut" in r.stdout
    assert "To start it: open the Start menu and choose TASlation." in r.stdout
    assert "uninstall.cmd" in r.stdout


def _spaced_copy(tmp: Path) -> Path:
    (tmp / "unpacked").mkdir()
    # a Japanese name with a space, no .git in it
    folder = _fake_checkout(tmp / "unpacked", "\u7ffb\u8a33 taslation-main")
    shutil.rmtree(folder / ".venv")
    shutil.rmtree(folder / "models")
    return folder


def test_install_cmd_runs_from_a_folder_with_a_space_and_japanese(tmp_path):
    folder = _spaced_copy(tmp_path)
    before = sorted(p.relative_to(tmp_path) for p in folder.rglob("*"))
    r = _run_cmd(folder / "install.cmd", "-DryRun", env=_tools(tmp_path))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Dry run finished; nothing was changed." in r.stdout and "[7/7]" in r.stdout
    assert r.stdout.rstrip().endswith(". . .")  # the pause keeps the window open
    assert sorted(p.relative_to(tmp_path) for p in folder.rglob("*")) == before


def test_uninstall_cmd_runs_from_a_folder_with_a_space_and_japanese(tmp_path):
    folder = _spaced_copy(tmp_path)
    r = _run_cmd(folder / "uninstall.cmd", "-DryRun", env=_tools(tmp_path), stdin=None)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Left in place" in r.stdout and "winget uninstall Python.Python.3.13" in r.stdout


def test_install_cmd_passes_arguments_and_the_exit_code_on(tmp_path):
    folder = _spaced_copy(tmp_path)
    r = _run_cmd(folder / "install.cmd", "-DryRun", env=_tools(tmp_path, python=False, winget=False))
    assert r.returncode == 1
    assert "DRY RUN" in r.stdout and "Python is missing." in r.stdout


def test_install_cmd_does_not_wait_with_yes(tmp_path):
    folder = _spaced_copy(tmp_path)
    r = _run_cmd(folder / "install.cmd", "-DryRun", "-Yes", env=_tools(tmp_path))
    assert r.returncode == 0, r.stdout + r.stderr
    assert not r.stdout.rstrip().endswith(". . .")


def test_install_cmd_opened_inside_the_zip_says_to_unpack(tmp_path):
    # Explorer opens a file inside a ZIP alone in a temporary folder
    alone = tmp_path / "alone"
    alone.mkdir()
    shutil.copy2(ROOT / "install.cmd", alone / "install.cmd")
    r = _run_cmd(alone / "install.cmd")
    assert r.returncode == 1 and "Unpack the whole ZIP" in r.stdout


def test_what_the_translator_needs_is_taken_with_enter():
    text = (ROOT / "install.ps1").read_text(encoding="ascii")
    assert re.search(r"now \(about \{2:N1\} GB\)\?'\) -f \$model\.Shown, \$language\.Name, \$model\.GB\) \$true", text)


def test_only_one_line_of_each_script_can_write_the_user_environment():
    for name in SCRIPTS:
        lines = [line for line in (ROOT / name).read_text(encoding="ascii").splitlines() if "SetEnvironmentVariable" in line]
        assert len(lines) == 1 and lines[0].startswith("function Set-UserEnv("), name
    assert "setx" not in (ROOT / "install.ps1").read_text(encoding="ascii")  # nothing for the reader to type


# ---- the console call


def _console(tmp: Path, parent: str, *arguments: str) -> tuple[int, float]:
    """`Invoke-Console` on ``python <parent> <arguments>``: its result and how long it took."""
    folder = tmp / "with a space"
    folder.mkdir()
    (folder / "parent.py").write_text(parent)
    quoted = ", ".join("'" + a + "'" for a in (str(folder / "parent.py"), *arguments))
    command = (_functions("Invoke-Console", "Join-Arguments", "T", *HELD_START)
               + "function Write-Info { }; $ErrorActionPreference = 'Stop'; "
               + f"$w = [Diagnostics.Stopwatch]::StartNew(); $c = Invoke-Console '{sys.executable}' @({quoted}); "
               + "$w.Stop(); \"$c $($w.Elapsed.TotalSeconds)\"")
    r = _ps(RUN_SHELL, command, timeout=60)
    assert r.returncode == 0, r.stderr
    code, seconds = r.stdout.split()[-2:]
    return int(code), float(seconds.replace(",", "."))


def test_the_console_call_does_not_wait_for_what_a_program_leaves_running(tmp_path):
    # as Ollama's installer leaves the tray app: Start-Process -Wait in Windows PowerShell 5.1 would take the 12 seconds
    code, seconds = _console(tmp_path, (
        "import subprocess, sys\n"
        "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(12)'], stdin=subprocess.DEVNULL, "
        "stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
        "sys.exit(7)\n"))
    assert code == 7 and seconds < 8


def test_the_console_call_keeps_arguments_whole(tmp_path):
    seen = tmp_path / "seen.json"
    code, _ = _console(tmp_path, (
        "import json, sys\n"
        f"open(r'{seen}', 'w').write(json.dumps(sys.argv[1:]))\n"), "plain", "a b", "C:\\with space\\", 'C:\\x y[backup]')
    assert code == 0
    assert json.loads(seen.read_text()) == ["plain", "a b", "C:\\with space\\", "C:\\x y[backup]"]


# ---- the process start that keeps the exit code (Start-HeldProcess)
HELD_START = ("Start-HeldProcess", "Get-InnermostMessage")
BASE_PYTHON = Path(getattr(sys, "_base_executable", "") or sys.executable)
BASE_PYTHONW = BASE_PYTHON.with_name("pythonw.exe")
# how Invoke-Console started a program before (Start-Process -NoNewWindow -PassThru, the handle taken after it)
FORMER_CONSOLE_CALL = (
    "function Invoke-FormerConsole([string]$Exe, [string[]]$Arguments) { "
    "  $found = @(Get-Command -Name $Exe -CommandType Application -ErrorAction SilentlyContinue); "
    "  if ($found.Count -gt 0) { $Exe = $found[0].Source }; "
    "  $p = Start-Process -FilePath $Exe -ArgumentList (Join-Arguments $Arguments) -NoNewWindow -PassThru; "
    "  $null = $p.Handle; $p.WaitForExit(); return $p.ExitCode }; ")


@pytest.mark.parametrize("shell", SHELLS)
def test_a_program_that_ended_before_its_exit_code_is_read_keeps_it(shell, tmp_path):
    """The race the Ollama 1.x test lost now and then, made certain by a wait of 800 ms between the start and the
    look: Windows PowerShell 5.1's Start-Process -PassThru object (the handle taken after the program ended) has no
    exit code; Start-HeldProcess's has it, on the console and through ShellExecute, in both PowerShells."""
    stub = tmp_path / "ends at once.cmd"
    stub.write_text("@echo off\r\nexit /b 7\r\n", "ascii")
    command = (
        _functions(*HELD_START)
        + f"$p = Start-HeldProcess '{stub}' 'uninstall --id x' -Console; Start-Sleep -Milliseconds 800; "
        "$p.WaitForExit(); \"held console [$($p.ExitCode)]\"; "
        + f"$p = Start-HeldProcess '{BASE_PYTHONW}' '-c \"import sys; sys.exit(5)\"'; Start-Sleep -Milliseconds 800; "
        "$p.WaitForExit(); \"held shell [$($p.ExitCode)]\"; "
        + f"$q = Start-Process -FilePath '{stub}' -ArgumentList 'uninstall --id x' -NoNewWindow -PassThru; "
        "Start-Sleep -Milliseconds 800; $null = $q.Handle; $q.WaitForExit(); \"former [$($q.ExitCode)]\""
    )
    r = _ps(shell, command)
    assert r.returncode == 0, r.stdout + r.stderr
    said = r.stdout.splitlines()
    assert said[:2] == ["held console [7]", "held shell [5]"]
    assert said[2] == ("former []" if shell == "powershell" else "former [7]")  # (the race itself, as it was)


def _child_report(tmp_path: Path) -> tuple[Path, Path]:
    """A program that says what it was given (its command line as Windows has it, its arguments, its folder, a
    variable of this PowerShell's, whether it shares the PowerShell's console) into report.json, a line on stdout and
    one on stderr, and ends with 5; and a .cmd that runs it with its own arguments."""
    report = tmp_path / "report.json"
    child = tmp_path / "child.py"
    child.write_text(
        "import ctypes, json, os, sys\n"
        "k = ctypes.WinDLL('kernel32')\n"
        "k.GetCommandLineW.restype = ctypes.c_wchar_p\n"
        "ids = (ctypes.c_uint * 64)()\n"
        "n = k.GetConsoleProcessList(ids, 64)\n"
        f"json.dump({{'line': k.GetCommandLineW(), 'argv': sys.argv[1:], 'cwd': os.getcwd(),\n"
        "           'var': os.environ.get('TASLATION_TEST_VARIABLE'),\n"
        "           'shared': int(os.environ.get('TASLATION_TEST_SHELL', '0')) in list(ids)[:n]},\n"
        f"          open(r'{report}', 'w', encoding='utf-8'))\n"
        "print('child: on stdout', flush=True)\n"
        "print('child: on stderr', file=sys.stderr, flush=True)\n"
        "sys.exit(5)\n", "utf-8")
    wrapper = tmp_path / "child wrapper.cmd"
    wrapper.write_text(f'@echo off\r\n"{BASE_PYTHON}" "{child}" %*\r\nexit /b %ERRORLEVEL%\r\n', "ascii")
    return report, wrapper


CONSOLE_ARGUMENTS = ["plain", "a b", 'say "hi"', "C:\\with space\\", "", "back\\\\slash\\", 'q\\"q', "x y[backup]",
                     "\u65e5\u672c \u8a9e"]


@pytest.mark.parametrize("shell", SHELLS)
@pytest.mark.parametrize("through", ["program", "cmd"])
def test_the_console_call_gives_a_program_what_start_process_gave_it(shell, through, tmp_path):
    """Byte for byte as Start-Process -NoNewWindow started it: the same command line (Join-Arguments' quoting of blanks,
    quotes, backslashes, an empty argument, Japanese), the current folder of the PowerShell (not the process's own),
    its environment, its console (shared: Ctrl+C reaches both), its stdout and stderr, and the exit code."""
    report, wrapper = _child_report(tmp_path)
    folder = tmp_path / "current folder"
    folder.mkdir()
    exe = str(BASE_PYTHON) if through == "program" else str(wrapper)
    arguments = ([str(tmp_path / "child.py")] if through == "program" else []) + CONSOLE_ARGUMENTS
    listed = ", ".join("'" + a.replace("'", "''") + "'" for a in arguments)
    runs = {}
    for name, call in (("former", "Invoke-FormerConsole"), ("held", "Invoke-Console")):
        command = (
            _functions("Invoke-Console", "Join-Arguments", "T", *HELD_START) + FORMER_CONSOLE_CALL
            + "function Write-Info([string]$s) { Write-Host \"info: $s\" }; "
            "$env:TASLATION_TEST_VARIABLE = 'a value of this PowerShell''s'; $env:TASLATION_TEST_SHELL = \"$PID\"; "
            f"Set-Location -LiteralPath '{folder}'; "
            f"$c = {call} '{exe}' @({listed}); \"exit code [$c]\""
        )
        r = _ps(shell, command)
        assert r.returncode == 0, r.stdout + r.stderr
        runs[name] = (r.stdout, r.stderr, json.loads(report.read_text("utf-8")))
        report.unlink()
    assert runs["held"][:2] == runs["former"][:2]
    for key, value in runs["former"][2].items():
        assert runs["held"][2][key] == value, key
    out, err, seen = runs["held"]
    assert out.splitlines() == ["child: on stdout", "exit code [5]"] and err.strip() == "child: on stderr"
    assert seen["argv"] == CONSOLE_ARGUMENTS and seen["cwd"] == str(folder)
    assert seen["var"] == "a value of this PowerShell's" and seen["shared"] is True


@pytest.mark.parametrize("shell", SHELLS)
@pytest.mark.parametrize("form", ["folder", "hidden"])
def test_a_program_started_as_windows_starts_one_gets_what_start_process_gave_it(shell, form, tmp_path):
    """The other way (ShellExecute: update.ps1's start of TASlation with its folder, install.ps1's hidden ollama
    serve), on pythonw.exe, which shows no window: the same command line, folder and environment as Start-Process gave
    it, and its exit code."""
    report = tmp_path / "report.json"
    child = tmp_path / "child.py"
    child.write_text(
        "import ctypes, json, os, sys\n"
        "k = ctypes.WinDLL('kernel32')\n"
        "k.GetCommandLineW.restype = ctypes.c_wchar_p\n"
        "json.dump({'line': k.GetCommandLineW(), 'cwd': os.getcwd(), 'var': os.environ.get('TASLATION_TEST_VARIABLE')},"
        f" open(r'{report}', 'w', encoding='utf-8'))\n"
        "sys.exit(4)\n", "utf-8")
    folder = tmp_path / "its folder"
    folder.mkdir()
    arguments = f"{child} gui" if form == "folder" else f"{child} serve"
    former = (f"-WorkingDirectory '{folder}'" if form == "folder" else "-WindowStyle Hidden")
    held = (f"'{folder}'" if form == "folder" else "-Hidden")
    seen = {}
    for name, start in (
            ("former", f"$p = Start-Process -FilePath '{BASE_PYTHONW}' -ArgumentList '{arguments}' {former} -PassThru; "
                       "$null = $p.Handle"),
            ("held", f"$p = Start-HeldProcess '{BASE_PYTHONW}' '{arguments}' {held}")):
        command = (_functions(*HELD_START) + "$env:TASLATION_TEST_VARIABLE = 'of this PowerShell'; "
                   f"Set-Location -LiteralPath '{tmp_path}'; {start}; $p.WaitForExit(); \"exit code [$($p.ExitCode)]\"")
        r = _ps(shell, command)
        assert r.returncode == 0, r.stdout + r.stderr
        seen[name] = json.loads(report.read_text("utf-8"))
        report.unlink()
        if name == "held":
            assert r.stdout.strip() == "exit code [4]"
    assert seen["held"] == seen["former"]
    assert seen["held"]["cwd"] == str(folder if form == "folder" else tmp_path)
    assert seen["held"]["var"] == "of this PowerShell"


@pytest.mark.parametrize("shell", SHELLS)
def test_a_program_that_cannot_start_is_said_in_windows_own_words(shell, tmp_path):
    # (Windows' words are in its language: written to a file in UTF-8, as the PowerShell's own output may be in
    # another code page than this process reads)
    said = tmp_path / "said.txt"
    command = (_functions("Invoke-Console", "Join-Arguments", "T", *HELD_START)
               + f"function Write-Info([string]$s) {{ [IO.File]::WriteAllText('{said}', $s) }}; "
               f"$c = Invoke-Console '{tmp_path / 'not there.exe'}' @('x'); \"exit code [$c]\"")
    r = _ps(shell, command)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.strip() == "exit code [-1]"
    info = said.read_text("utf-8")
    start = f"could not run {tmp_path / 'not there.exe'}: "
    assert info.startswith(start) and len(info) > len(start) and "Exception calling" not in info


@pytest.mark.parametrize("shell", SHELLS)
def test_the_hidden_ollama_serve_starts_in_the_current_folder_without_ollama_s_cloud_and_is_held(shell, tmp_path):
    """Start-HiddenServe on a stand-in that runs no window (pythonw.exe running ``serve``, a script of the test's in
    the current folder): OLLAMA_NO_CLOUD=1 for it alone, the folder, its exit code read 800 ms after it ended."""
    seen = tmp_path / "serve-saw.txt"
    (tmp_path / "serve").write_text(
        f"import os, sys\nopen(r'{seen}', 'w').write(os.environ.get('OLLAMA_NO_CLOUD', '-') + ' ' + os.getcwd())\n"
        "sys.exit(3)\n", "utf-8")
    command = (_functions("Start-HiddenServe", "T", *HELD_START)
               + "function Write-Detail([string]$s) { Write-Host \"detail: $s\" }; $env:OLLAMA_NO_CLOUD = $null; "
               f"Set-Location -LiteralPath '{tmp_path}'; $p = Start-HiddenServe '{BASE_PYTHONW}'; "
               "Start-Sleep -Milliseconds 800; $p.WaitForExit(); "
               "\"exit code [$($p.ExitCode)] after: [$env:OLLAMA_NO_CLOUD]\"")
    r = _ps(shell, command)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.strip() == "exit code [3] after: []"
    assert seen.read_text() == f"1 {tmp_path}"


def test_install_and_update_start_programs_alike_and_never_with_start_process():
    for name in HELD_START:
        assert _function_text("install.ps1", name) == _function_text("update.ps1", name), name
    for script in SCRIPTS + ("update.ps1",):
        code = [line.split("#", 1)[0] for line in (ROOT / script).read_text("ascii").splitlines()]
        assert not [line for line in code if "Start-Process" in line], script


# ---- a folder or user name outside the ANSI code page


def _korean_copy(tmp: Path) -> Path:
    return _fake_checkout(tmp, "\ud55c\uae00 \ud3f4\ub354")


@pytest.mark.skipif(sys.prefix == sys.base_prefix, reason="needs a virtual environment's launcher to copy")
def test_a_folder_outside_the_code_page_is_not_a_broken_install(tmp_path):
    co = _korean_copy(tmp_path)
    _fake_venv(co, tmp_path, ("2.14.1+cpu", None))
    env = _tools(tmp_path)
    env["PYTHONPATH"] = str(tmp_path / "fake_modules")
    r = _run(co / "install.ps1", "-DryRun", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "does not run" not in r.stdout and "program files found" in r.stdout
    assert str(co) in r.stdout  # and the screen shows the name


@pytest.mark.skipif(sys.prefix == sys.base_prefix, reason="needs a virtual environment's launcher to copy")
def test_a_whole_install_in_such_a_folder_gets_to_the_end(tmp_path):
    co = _korean_copy(tmp_path)
    env = _whole_install(co, tmp_path)
    _translation_there(co)
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "TASlation is installed." in r.stdout


# ---- every question first


def test_every_question_comes_before_the_first_download(tmp_path):
    co = _without_the_model(tmp_path)
    questions = ("Do you agree", "Install Python 3.13 now", PLAMO_QUESTION)
    _answering(co / "install.ps1", {q: "y" for q in questions})
    r = _run(co / "install.ps1", env=_tools(tmp_path, python=False, gpu=None))
    out = r.stdout
    places = [out.index("asked:   " + q) for q in (LANGUAGE_QUESTION, *questions)] + [
        out.index("No more questions."), out.index("[3/7] Program files"), out.index("could not create")]
    assert places == sorted(places)
    assert "minutes, depending on your connection" in out and "You can leave it running." in out
    assert (tmp_path / "bin" / "winget-args.txt").is_file()  # Python comes after the last answer


def test_python_is_not_installed_after_a_no(tmp_path):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    _answering(co / "install.ps1", {"Install Python 3.13 now": "n"})
    r = _run(co / "install.ps1", env=_tools(tmp_path, python=False))
    assert r.returncode == DECLINED and "[2/7]" not in r.stdout
    assert not (tmp_path / "bin" / "winget-args.txt").exists()
    # the way to install it by hand, then what was declined, that nothing was installed and that a next run asks again
    lines = [line.strip() for line in r.stdout.splitlines() if line.strip()]
    assert lines[-4:] == ["Install it from https://www.python.org/downloads/windows/",
                          "(the 64-bit Windows installer; tick 'Add python.exe to PATH'), then run install.cmd again.",
                          NO_PYTHON, ASKS_AGAIN]
    assert PLAMO_QUESTION not in r.stdout and not (tmp_path / "start menu" / "TASlation.lnk").exists()


# ---- a whole install


READER_NEVER_SEES = (".venv", "winget", "Ollama", "setup_models", "doctor", "editable", "CUDA", "config.py",
                     "> python", "python.exe", "PyTorch", "backup")
ENGINE_MISSING = "Translation program: MISSING (llama-server.exe under C:\\x\\engine)"  # doctor's, as cli writes it
NOT_READY = "TASlation cannot translate yet: run install.cmd again."  # the end's line when it cannot, by default


def _last_line(out: str) -> str:
    return [line for line in out.splitlines() if line.strip()][-1]


@pytest.mark.skipif(sys.prefix == sys.base_prefix, reason="needs a virtual environment's launcher to copy")
def test_a_whole_install_says_nothing_of_its_insides_and_ends_ready(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _whole_install(co, tmp_path)
    _answering(co / "install.ps1", {PLAMO_QUESTION: "y"})  # (neither the translation program nor the model is there)
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert [word for word in READER_NEVER_SEES if word in out] == []
    for title in ("This computer", "Disk space", "Program files", "TASlation and its parts", "Reading model and fonts",
                  "The translation program and the translation model", "Final check"):
        assert title in out
    assert out.index("Final check") < out.index("ok: ready") < out.index("TASlation is installed.")
    assert f"Version: {__version__}, files dated " in out and "cannot translate yet" not in out
    assert (tmp_path / "start menu" / "TASlation.lnk").is_file()
    assert not (tmp_path / "bin" / "ollama-args.txt").exists()
    reading, engine, translator = (co / "setup_models.py").with_name("setup-args.txt").read_text().splitlines()
    assert "--brief" in reading and "--skip-ocr" in reading
    assert "--skip-page-models" in reading and "They are left out" in out  # a no goes on without them
    assert engine.endswith("--engine cpu --brief --keep-partial")  # (no NVIDIA GPU: the CPU build)
    assert translator.endswith("--translator-for English --brief --keep-partial --plamo-agreed install")
    assert f"translation program (llama.cpp {_pin_tag()}, cpu) (to download)" in out
    assert "-e" in (tmp_path / "fake_modules" / "pip-calls.txt").read_text()
    assert "Attempt " not in out and not (tmp_path / "waits.txt").exists()


@pytest.mark.skipif(sys.prefix == sys.base_prefix, reason="needs a virtual environment's launcher to copy")
def test_what_is_missing_is_all_the_final_check_shows(tmp_path):
    co = _fake_checkout(tmp_path)
    doctor = ("taslation 0.1.0  python 3.13  win32\nConfig file: none\n"
              "Translation program: MISSING (llama-server.exe under C:\\x\\engine) -> run install.cmd again\n"
              f"  translation model '{MODEL_NAME}' for English (translator_model \"auto\"): NOT INSTALLED -> run "
              "install.cmd again\n  it did not start: the server ended at once\n"
              "Result: something is missing (see above)")
    env = _whole_install(co, tmp_path, doctor=doctor, doctor_code=1)
    _translation_there(co)
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert "Translation program: MISSING (llama-server.exe under" in out and "): NOT INSTALLED -> run" in out
    assert "it did not start: the server ended at once" in out
    assert "Config file" not in out and "Result:" not in out
    assert NOT_READY in out
    assert "TASlation is installed." not in out
    assert "could not use the GPU" not in out


GPU_UNUSABLE = ("Translation program: C:\\x\\engine\\llama-server.exe\n"
                "  answers: 'taslation-plamo3-translate-2b' on the processor, started in 2.1 s\n"
                "  the GPU could not be used: CUDA error: the provided PTX was compiled with an unsupported "
                "toolchain.\n"
                "Result: ready")


DRIVER_ADVICE = ["The translation program could not use the GPU:",
                 "The {0} graphics driver may be too old for it. Until then TASlation translates on the processor, "
                 "which is slower.",
                 "Updating the {0} graphics driver lets it use the GPU; run install.cmd again afterwards to check."]


@needs_venv
@pytest.mark.parametrize("culture", ["", "ja-JP"])
@pytest.mark.parametrize("build", ["nvidia", "amd"], ids=["the Vulkan build for an NVIDIA GPU",
                                                          "the Vulkan build for an AMD GPU"])
def test_a_translation_program_that_could_not_use_the_gpu_is_said_once_with_the_driver(tmp_path, culture, build):
    """The graphics driver named is that of the GPU maker the Vulkan build was chosen for: NVIDIA's where nvidia-smi
    answers (one translation program for every GPU since 2.13.0), else the maker of the GPU Windows lists."""
    co = _fake_checkout(tmp_path)
    env = _whole_install(co, tmp_path, doctor=GPU_UNUSABLE)
    env["FAKE_UI_CULTURE"] = culture
    _translation_there(co)
    if build == "nvidia":  # (with PyTorch's GPU build there, which an NVIDIA GPU gets)
        (tmp_path / "bin" / "nvidia-smi.cmd").write_text(f"@echo off\necho {GPU}\n")
        (tmp_path / "fake_modules" / "torch.py").write_text(
            '__version__ = "2.14.1+cu126"\nclass version:\n    cuda = "12.6"\n')
    else:
        _adapters(tmp_path, INTEL, AMD)
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    maker = "NVIDIA" if build == "nvidia" else "AMD"
    said = [_texts()[line]["ja"] if culture else line for line in DRIVER_ADVICE]
    said = [line.replace("{0}", maker) for line in said]
    lines = _lines(out)
    at = lines.index(said[0])
    assert lines[at:at + 4] == [said[0], "CUDA error: the provided PTX was compiled with an unsupported toolchain.",
                                said[1], said[2]]
    assert out.count(said[1]) == 1  # once, and no warning: TASlation translates
    assert not re.search(r"warning\(s\):|警告 \d+ 件:", out)  # (the warnings' count, in either language)
    ready = "OK: 準備ができました" if culture else "ok: ready"  # (the final check's: doctor's exit code said ready)
    assert out.index(ready) < out.index(said[0])


def _lines(out: str) -> list[str]:
    return [line.strip() for line in out.splitlines() if line.strip()]


def _declined(r, tmp: Path, why: str, again: str) -> None:
    """A run stopped at a no: what was declined, that nothing was installed and how to be asked again, last; nothing
    downloaded, installed or made before it."""
    assert r.returncode == DECLINED and _lines(r.stdout)[-2:] == [why, again], r.stdout + r.stderr
    assert "[2/7]" not in r.stdout and "No more questions." not in r.stdout
    for made in ("fake_modules/pip-calls.txt", "checkout/setup-args.txt", "bin/winget-args.txt", "bin/ollama-args.txt",
                 "start menu/TASlation.lnk", "waits.txt"):
        assert not (tmp / made).exists(), made


STARTS_AS_IT_IS = "TASlation starts from the Start menu as it is now, without what this run did not install."
DOES_NOT_START = ("TASlation does not start as it is now, so its Start-menu shortcut is removed: the installation makes "
                  "it again when it gets to its end.")
REFUSED_GOES_ON = ("Everything installed and downloaded so far is kept: the installation that update.cmd runs goes on "
                   "from there.")
REFUSED_ADVICE = ("the publisher's server refused the download or no longer has the file. Running install.cmd again will "
                  "not help: update TASlation (download its newest copy and run update.cmd), or see the project's "
                  "issues page.")
NETWORK = "Check the network and the disk space."


def _stopped(r, tmp: Path, error: str, *, code: int = 1, again: str = GOES_ON, installed: bool = False) -> list[str]:
    """A run stopped by a failure: *error* said, then its last lines: that TASlation is not installed yet (*installed*:
    that the run over an earlier installation did not finish, and whether that one starts), that what is there is kept
    and how the next run goes on (*again*), and where the details are; no shortcut made, and nothing of the end of a
    run that got there. Its lines."""
    lines = _lines(r.stdout)
    assert r.returncode == code, r.stdout + r.stderr
    assert "error: " + error in lines, r.stdout
    head = NOT_FINISHED if installed else NOT_INSTALLED_YET
    assert (lines[-4:-3] if installed else lines[-3:-2]) == [head] and lines[-2:] == [again, DETAILS], lines[-6:]
    assert lines.index("error: " + error) < lines.index(head)
    assert "TASlation is installed." not in r.stdout and "[7/7]" not in r.stdout and "cannot translate yet" not in r.stdout
    if not installed:
        assert not (tmp / "start menu" / "TASlation.lnk").exists()
    return lines


def _attempts_said(out: str) -> list[str]:
    return [line for line in _lines(out) if line.startswith("Attempt ")]


def _waits(tmp: Path) -> list[int]:
    path = tmp / "waits.txt"
    return [int(s) for s in path.read_text().split()] if path.exists() else []


def _starting_taslation(tmp: Path) -> None:
    """`_whole_install`'s stand-in ``taslation`` as a package whose command line and window import, so that a stopped
    run finds that TASlation starts as it is now (its doctor says ready)."""
    fake = tmp / "fake_modules"
    (fake / "taslation.py").unlink(missing_ok=True)
    (fake / "taslation" / "ui").mkdir(parents=True, exist_ok=True)
    for name in ("__init__.py", "cli.py", "ui/__init__.py", "ui/app.py"):
        (fake / "taslation" / name).write_text("")
    (fake / "taslation" / "__main__.py").write_text("import sys\nprint('Result: ready')\nsys.exit(0)\n")


def _setup_ending(co: Path, reading: int, translator: int) -> None:
    """A stand-in setup_models.py that ends with *reading* for the reading model and fonts, *translator* for the
    translator model (writing its arguments down as `_whole_install`'s)."""
    (co / "setup_models.py").write_text(
        "import sys\nfrom pathlib import Path\n"
        'with open(Path(__file__).with_name("setup-args.txt"), "a") as f:\n    f.write(" ".join(sys.argv[1:]) + "\\n")\n'
        f"sys.exit({translator} if '--translator-for' in sys.argv else {reading})\n")


@needs_venv
def test_with_warnings_the_last_line_still_says_it_cannot_translate_yet(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _whole_install(co, tmp_path, doctor=ENGINE_MISSING, doctor_code=1)
    _translation_there(co)
    (co / "copy").mkdir()  # (a copy one level too deep: a warning)
    for name in ("install.ps1", "pyproject.toml"):
        (co / "copy" / name).write_text("")
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr  # it got to its end: what is done is kept, and the end says so
    out = r.stdout
    assert out.index(NOT_READY) < out.index("1 warning(s):") < out.rindex(NOT_READY)
    assert _last_line(out).strip() == NOT_READY and out.count(NOT_READY) == 2


# The steps that download, each as a run of `_whole_install` (`_torch_install` for PyTorch) where the step's stand-in
# fails (`_fail`): what failed, as the run says it.
FAILING_STEPS = {
    "reading": "the reading model or the fonts did not download (exit code 1)",
    "engine": "the translation program did not install (exit code 1)",
    "translator": "the translation model did not install (exit code 1)",
    "program": "TASlation and its parts did not install (exit code 1)",
    "torch": "the program files did not download (exit code 1)",
}


def _failing_install(co: Path, tmp: Path, step: str, times: int, **whole) -> dict:
    if step == "torch":
        env = _torch_install(co, tmp, gpu=None)  # the CPU build: none is there yet
    else:
        env = _whole_install(co, tmp, **whole)
        if step == "translator":
            _engine_there(co)
        elif step == "engine":
            _model_there(co)
        else:
            _translation_there(co)
    if step == "translator":
        _answering(co / "install.ps1", {PLAMO_QUESTION: "y"})
    _fail(tmp, step, times)
    return env


def _runs_of(co: Path, tmp: Path, step: str) -> int:
    """How often the stand-in of *step* ran."""
    if step in ("reading", "engine", "translator"):
        args = (co / "setup-args.txt").read_text().splitlines()
        kinds = ["translator" if "--translator-for" in a else "engine" if "--engine" in a else "reading" for a in args]
        return kinds.count(step)
    calls = (tmp / "fake_modules" / "pip-calls.txt").read_text().splitlines()
    return sum((" torch " in f" {c} ") if step == "torch" else (" -e " in f" {c} ") for c in calls)


@needs_venv
@pytest.mark.parametrize("step", FAILING_STEPS)
@pytest.mark.parametrize("times", [1, 2])
def test_a_download_that_fails_once_or_twice_is_tried_again_and_the_install_gets_to_its_end(tmp_path,
                                                                                            step, times):
    co = _fake_checkout(tmp_path)
    env = _failing_install(co, tmp_path, step, times)
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert _attempts_said(out) == [f"Attempt {n} of 3: {FAILING_STEPS[step]}. Trying again in 15 seconds."
                                   for n in range(1, times + 1)]
    assert _waits(tmp_path) == [15] * times and _runs_of(co, tmp_path, step) == times + 1
    assert "TASlation is installed." in out and (tmp_path / "start menu" / "TASlation.lnk").is_file()
    assert "error:" not in out and "Installation stopped" not in out


@needs_venv
@pytest.mark.parametrize("step", FAILING_STEPS)
@pytest.mark.parametrize("switches", [(), ("-Yes",)], ids=["a person's run", "with -Yes"])
def test_a_download_that_fails_three_times_stops_the_install_and_says_what_to_do(tmp_path, step,
                                                                                switches):
    co = _fake_checkout(tmp_path)
    env = _failing_install(co, tmp_path, step, 3)
    if switches:
        env["TASLATION_AGREE_PLAMO_LICENCE"] = "I agree to the PLaMo Community License"
    r = _run(co / "install.ps1", *switches, env=env)
    lines = _stopped(r, tmp_path, f"{FAILING_STEPS[step]}; tried 3 times. {NETWORK}")
    last = lines[lines.index(f"error: {FAILING_STEPS[step]}; tried 3 times. {NETWORK}") + 1]
    assert last.startswith("last command: ") and ("--translator-for" in last) == (step == "translator")  # the step's
    assert ("--engine" in last) == (step == "engine")
    assert _attempts_said(r.stdout) == [f"Attempt {n} of 3: {FAILING_STEPS[step]}. Trying again in 15 seconds."
                                        for n in (1, 2)]
    assert _waits(tmp_path) == [15, 15] and _runs_of(co, tmp_path, step) == 3
    assert "Final check" not in r.stdout


@needs_venv
@pytest.mark.parametrize("step", ["reading", "engine", "translator"])
def test_a_download_the_server_refuses_stops_at_once_and_says_running_again_will_not_help(tmp_path,
                                                                                         step):
    """A refusal (HTTP 401, 403, 404, 410: setup_models.py's exit code 5) is not tried again."""
    co = _fake_checkout(tmp_path)
    env = _failing_install(co, tmp_path, step, 0)
    _fail(tmp_path, step, 3, code=5)  # (it would refuse every time)
    r = _run(co / "install.ps1", env=env)
    what = {"reading": "the reading model or the fonts did not download",
            "engine": "the translation program did not download",
            "translator": "the translation model did not install"}[step]
    _stopped(r, tmp_path, f"{what}: {REFUSED_ADVICE}", code=5, again=REFUSED_GOES_ON)
    assert _runs_of(co, tmp_path, step) == 1 and _attempts_said(r.stdout) == [] and _waits(tmp_path) == []
    assert "exit code 5" not in r.stdout and NETWORK not in r.stdout


def test_the_attempts_are_three_fifteen_seconds_apart():
    text = (ROOT / "install.ps1").read_text(encoding="ascii")
    assert "$Attempts = 3" in text and "$RetryWaitS = 15" in text
    assert "function Wait-BeforeRetry([int]$Seconds) { Start-Sleep -Seconds $Seconds }" in text


# ---- pip, quietly: its lines only when it fails, its downloads' progress as the installer's own line

# what pip printed in the owner's run of step 4 (in kind), and one line on stderr after them
PIP_SAYS = ["Obtaining file:///C:/the/checkout", "  Installing build dependencies: started",
            "Requirement already satisfied: numpy>=1.26 in c:\\the\\checkout\\.venv\\lib\\site-packages (2.1.3)",
            "Building wheels for collected packages: taslation", "Successfully installed taslation-2.0.0"]
PIP_WARNS = "WARNING: a line pip wrote on stderr"
# A pip that says PIP_SAYS (and PIP_WARNS on stderr) for any install, with its version for --version and, when the
# variable PIP_PROGRESS_BAR asks for raw progress, the progress of a 40 MB file and of a small one; it writes down its
# arguments (pip-calls.txt) and the variable (pip-bar.txt), knows no headless OpenCV, and fails its installs of
# TASlation as `_fail` says ('program').
CHATTY_PIP = r'''
here = Path(__file__).parent
args = sys.argv[1:]
with open(here / "pip-calls.txt", "a") as f:
    f.write(" ".join(args) + "\n")
with open(here / "pip-bar.txt", "a") as f:
    f.write(args[0] + "=" + os.environ.get("PIP_PROGRESS_BAR", "") + "\n")
if args == ["--version"]:
    print("pip VERSION from C:\\fake\\pip (python 3.13)")
    sys.exit(0)
if args[:1] == ["show"]:
    sys.exit(1)
for line in SAYS:
    print(line, flush=True)
if os.environ.get("PIP_PROGRESS_BAR") == "raw":
    print("  Downloading https://files.example/packages/opencv_python-4.10.0.84-cp37-abi3-win_amd64.whl (40.0 MB)")
    for done in (0, 4000000, 20000000, 21000000, 40000000):
        print(f"Progress {done} of 40000000", flush=True)
    print("Progress 0 of 500000", flush=True)
print(WARNS, file=sys.stderr, flush=True)
sys.exit(_failing("program") if "-e" in args else 0)
'''


def _chatty_pip(tmp: Path, version: str = "24.3.1") -> None:
    """`_whole_install`'s pip replaced by `CHATTY_PIP` of *version*."""
    (tmp / "fake_modules" / "pip.py").write_text(
        "import os, sys\nfrom pathlib import Path\n" + _failing(tmp)
        + CHATTY_PIP.replace("VERSION", version).replace("SAYS", repr(PIP_SAYS)).replace("WARNS", repr(PIP_WARNS)))


def _pip_bar(tmp: Path) -> list[str]:
    return (tmp / "fake_modules" / "pip-bar.txt").read_text().splitlines()


# the installer's line for each step of 10 % in a pipe (0, 10, 50: 52 is the same step, 100); the small file's none
PROGRESS = [f"opencv_python  {p:>3} %  ({d:.1f} of 40.0 MB)" for p, d in ((0, 0), (10, 4), (50, 20), (100, 40))]
# pip's calls in a whole install: the repair check's version (step 3), the headless OpenCV looked for, the version
# asked for the progress, and TASlation's install
PIP_CALLS = ["--version", "show --disable-pip-version-check opencv-python-headless", "--version", "install"]
TAKES_A_WHILE = "This takes a while: nothing more is shown until it is done."


@needs_venv
def test_pip_that_works_shows_nothing_of_its_own_and_its_download_s_progress_as_one_line(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _whole_install(co, tmp_path)
    _translation_there(co)
    _chatty_pip(tmp_path)
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    lines = _lines(r.stdout)
    step = lines.index("[4/7] TASlation and its parts")
    # pip's own lines, none; its 40 MB file's progress as the installer's line (a line every 10 % in a pipe; in a
    # console one line written over and taken off again), the small file's none; then the installer's one line
    assert lines[step + 1:step + 6] == [*PROGRESS, "ok: installed"], lines[step:step + 8]
    for said in PIP_SAYS + [PIP_WARNS, "Progress ", "Downloading https"]:
        assert said.strip() not in r.stdout + r.stderr, said
    assert TAKES_A_WHILE not in r.stdout
    # raw progress asked of pip for its install alone, through the variable (its command line as it was)
    assert _pip_bar(tmp_path) == ["--version=", "show=", "--version=", "install=raw"]
    assert (tmp_path / "fake_modules" / "pip-calls.txt").read_text().splitlines() == [
        *PIP_CALLS[:-1], f"install --disable-pip-version-check -e {co}[backup]"]


@needs_venv
def test_a_pip_without_raw_progress_gets_one_line_that_it_takes_a_while(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _whole_install(co, tmp_path)
    _translation_there(co)
    _chatty_pip(tmp_path, version="23.2.1")  # (before 24.1: no --progress-bar raw; asked for it, pip would refuse)
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    lines = _lines(r.stdout)
    step = lines.index("[4/7] TASlation and its parts")
    assert lines[step + 1:step + 3] == [TAKES_A_WHILE, "ok: installed"]
    assert _pip_bar(tmp_path) == ["--version=", "show=", "--version=", "install="] and "Progress" not in r.stdout


@needs_venv
def test_pip_that_fails_shows_all_it_printed_under_each_attempt_and_under_the_stop(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _failing_install(co, tmp_path, "program", 3)
    _chatty_pip(tmp_path)
    r = _run(co / "install.ps1", env=env)
    error = f"{FAILING_STEPS['program']}; tried 3 times. {NETWORK}"
    lines = _stopped(r, tmp_path, error)
    # (all it printed but its progress: its lines, the file it downloaded, the line on stderr)
    printed = [line.strip() for line in PIP_SAYS] + [PIP_WARNS, "Downloading https://files.example/packages/"
                                                     "opencv_python-4.10.0.84-cp37-abi3-win_amd64.whl (40.0 MB)"]
    at = lines.index("error: " + error)
    assert lines[at + 1] == f"last command: python.exe -m pip install --disable-pip-version-check -e {co}[backup]"
    assert lines[at + 2] == "What pip printed:" and sorted(lines[at + 3:at + 10]) == sorted(printed)
    assert lines[at + 10] == NOT_INSTALLED_YET  # (then the stop's own last lines)
    for n in (1, 2):
        attempt = lines.index(f"Attempt {n} of 3: {FAILING_STEPS['program']}. Trying again in 15 seconds.")
        assert lines[attempt + 1] == "What pip printed:" and sorted(lines[attempt + 2:attempt + 9]) == sorted(printed)
    assert "Progress " not in r.stdout and lines.count("What pip printed:") == 3
    # every pip line is indented under its header: four spaces, as pip printed it after them
    assert "\n    Obtaining file:///C:/the/checkout" in r.stdout.replace("\r\n", "\n")


@needs_venv
def test_in_japanese_step_4_says_its_one_line_and_setup_models_is_given_the_texts(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _whole_install(co, tmp_path)  # (neither the translation program nor the model there: all three runs)
    env["FAKE_UI_CULTURE"] = "ja-JP"
    env["TASLATION_AGREE_PLAMO_LICENCE"] = "I agree to the PLaMo Community License"
    _chatty_pip(tmp_path)
    r = _run(co / "install.ps1", "-Yes", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    texts = _texts()
    lines = _lines(r.stdout)
    step = lines.index("[4/7] " + texts["TASlation and its parts"]["ja"])
    progress = [line.replace(" of ", " / ") for line in PROGRESS]
    assert lines[step + 1:step + 6] == [*progress, "OK: " + texts["installed"]["ja"]]
    for said in PIP_SAYS + [PIP_WARNS]:
        assert said.strip() not in r.stdout
    # setup_models.py's three runs, each with the texts and the language last
    reading, engine, translator = (co / "setup-args.txt").read_text("utf-8").splitlines()
    for args in (reading, engine, translator):
        assert args.endswith(f" --texts {co / TEXTS} --language ja"), args
    assert "--translator-for English --brief --keep-partial --plamo-agreed " in translator
    assert "--engine cpu --brief --keep-partial --texts " in engine and "--agreed --brief" in reading


def _winget_failing(tmp: Path, times: int, then: str) -> Path:
    """A fake winget that fails its first *times* runs (exit code 1, installing nothing), then runs the lines *then*;
    each run's arguments go into the returned file."""
    bin_dir = tmp / "bin"
    for n in range(times):
        (bin_dir / f"winget-fail-{n}").write_text("")
    (bin_dir / "winget.cmd").write_text(
        '@echo off\necho %*>> "%~dp0winget-args.txt"\n'
        'for %%f in ("%~dp0winget-fail-*") do (del "%%~f" & exit /b 1)\n' + then)
    return bin_dir / "winget-args.txt"


PYTHON_FAILED = "Python 3.13 did not install (winget's exit code 1)"


@pytest.mark.parametrize("times", [2, 3])
def test_python_that_winget_does_not_install_is_tried_again_and_then_stops_the_install(tmp_path, times):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    env = _tools(tmp_path, python=False)
    args = _winget_failing(tmp_path, times, 'echo.> "%~dp0py-installed"\n')
    env[PLAMO_CONSENT] = PLAMO_SENTENCE
    r = _run(co / "install.ps1", "-Yes", env=env)
    assert len(args.read_text().splitlines()) == min(times + 1, 3) and _waits(tmp_path) == [15] * min(times, 2)
    assert _attempts_said(r.stdout)[:2] == [f"Attempt {n} of 3: {PYTHON_FAILED}. Trying again in 15 seconds." for n in (1, 2)]
    if times == 2:
        assert r.returncode == 1 and "ok: Python 3.13.1 installed" in r.stdout and "could not create" in r.stdout
        return  # (the fake py ends the run at the program folder)
    lines = _stopped(r, tmp_path, f"{PYTHON_FAILED}; tried 3 times. {NETWORK}")
    assert "Install it from https://www.python.org/downloads/windows/" in lines  # the other way, said before the stop


# ---- Microsoft's C++ runtime, the Microsoft Visual C++ v14 Redistributable (x64), which PyTorch and the translation
# program load from System32: asked for and installed as Python is, where it is missing or too old; nothing said where
# it serves


def _vc_winget(tmp: Path, code: int = 0, *, installs: bool = True, version: str = VC_NEW) -> Path:
    """A fake winget (after `_tools`) whose runs for Microsoft.VCRedist.2015+.x64 put the runtime's DLLs at *version*
    into the sandbox's System32 when *installs*, and end with *code*; its runs for Python are `_tools`' fake's. Each
    run's arguments go into the returned file."""
    system = tmp / "system32"
    puts = "".join(f'>"{system / name}" echo {version}\n' for name in VC_DLLS) if installs else ""
    (tmp / "bin" / "winget.cmd").write_text(
        '@echo off\necho %*>> "%~dp0winget-calls.txt"\n'
        'echo %*| findstr /c:"VCRedist" >nul || goto python\n' + puts + f"exit /b {code}\n"
        ':python\necho %*> "%~dp0winget-args.txt"\necho.> "%~dp0py-installed"\n')
    return tmp / "bin" / "winget-calls.txt"


def _calls(path: Path) -> list[list[str]]:
    return [line.split() for line in path.read_text().splitlines()] if path.exists() else []


PYTHON_WINGET = ("install --id Python.Python.3.13 --exact --source winget --scope user --accept-source-agreements "
                 "--accept-package-agreements")
VC_SAID = {"missing": f"TASlation needs the {VC_NAME}, and this computer does not have it.",
           "old": f"TASlation needs the {VC_NAME} in version {VC_MIN} or newer, and this computer has version {VC_OLD}."}
VC_HOW = ("It is installed with winget for the whole computer, so Windows asks for your permission; a Y also accepts "
          "the terms winget shows for it.")
VC_INSTALLED = f"ok: {VC_NAME} installed (version {VC_NEW})"
VC_PERMISSION = f"Installation stopped: Windows' permission to install the {VC_NAME} was not given."
VC_RESTART = f"Windows needs a restart to finish installing the {VC_NAME}: restart the computer first."


def _vc_missing_or_old(tmp: Path, state: str) -> None:
    if state == "missing":
        _vc_runtime(tmp, missing=("msvcp140_atomic_wait.dll", "vcruntime140_threads.dll"))  # (an older one's set)
    else:
        _vc_runtime(tmp, VC_OLD)


def _python_there(tmp: Path) -> tuple[Path, dict, Path]:
    """A fresh checkout on `_tools` (Python there; its ``py`` ends a real run at the program folder, after the runtime's
    install) with `_vc_winget`, PLaMo's licence agreed to for a -Yes run: the checkout, the environment and the
    file of winget's runs."""
    co = _fake_checkout(tmp)
    shutil.rmtree(co / ".venv")
    env = _tools(tmp, gpu=None)
    env[PLAMO_CONSENT] = PLAMO_SENTENCE
    return co, env, _vc_winget(tmp)


def test_a_computer_with_the_runtime_hears_nothing_of_it(tmp_path):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    env = _tools(tmp_path)
    for switches in (["-DryRun"], []):  # (the plan, and a run that goes on to the next question)
        r = _run(co / "install.ps1", *switches, env=env)
        assert "[1/7]" in r.stdout and PLAMO_QUESTION in r.stdout, r.stdout + r.stderr
        assert "Visual C++" not in r.stdout and "VCRedist" not in r.stdout and "Windows asks" not in r.stdout, r.stdout


@pytest.mark.parametrize("state", ["missing", "old"])
def test_a_missing_or_old_runtime_is_said_offered_and_installed_in_the_plan(tmp_path, state):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    _vc_missing_or_old(tmp_path, state)
    r = _run(co / "install.ps1", "-DryRun", env=_tools(tmp_path))
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    lines = _lines(out)
    asked = f"{VC_QUESTION} [Y/n] (dry run: would ask; counted as y)"
    plan = f"dry run, would: winget {VC_WINGET}"
    places = [lines.index(VC_SAID[state]), lines.index(VC_HOW), lines.index(asked), out.index("[2/7] Disk space"),
              out.index(f"GB  {VC_NAME} (to download)"), out.index(plan), out.index("No more questions."),
              out.index("[3/7] Program files"), out.index("[7/7]")]
    assert places == sorted(places)
    if state == "missing":  # (which DLLs, where: a dry run's detail)
        assert (f"detail: msvcp140_atomic_wait.dll, vcruntime140_threads.dll not found in {tmp_path / 'system32'}"
                in lines)


def test_without_winget_a_missing_runtime_stops_the_install_with_microsoft_s_way(tmp_path):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    _vc_runtime(tmp_path, missing=VC_DLLS)
    r = _run(co / "install.ps1", env=_tools(tmp_path, winget=False))
    lines = _stopped(r, tmp_path, f"the {VC_NAME} is missing.")
    assert lines.index(VC_WAY[0]) + 1 == lines.index(VC_WAY[1]) < lines.index(f"error: the {VC_NAME} is missing.")
    assert VC_QUESTION not in r.stdout and "[2/7]" not in r.stdout


def test_without_a_console_the_runtime_is_not_installed_unasked(tmp_path):
    co, env, calls = _python_there(tmp_path)
    _vc_runtime(tmp_path, VC_OLD)
    r = _run(co / "install.ps1", env=env)
    _declined(r, tmp_path, NO_VC, ASKS_AGAIN)
    assert f"{VC_QUESTION} [Y/n] n (no console to ask)" in r.stdout and _calls(calls) == []


def test_the_runtime_is_not_installed_after_a_no(tmp_path):
    co, env, calls = _python_there(tmp_path)
    _vc_runtime(tmp_path, missing=VC_DLLS)
    _answering(co / "install.ps1", {VC_QUESTION: "n"})
    r = _run(co / "install.ps1", env=env)
    _declined(r, tmp_path, NO_VC, ASKS_AGAIN)
    # Microsoft's way to install it by hand, then what was declined, that nothing was installed and that a next run asks
    assert _lines(r.stdout)[-4:] == [*VC_WAY, NO_VC, ASKS_AGAIN]
    assert PLAMO_QUESTION not in r.stdout and _calls(calls) == []


def test_a_yes_installs_the_runtime_first_while_the_person_who_answered_is_there(tmp_path):
    """Enter is yes; winget installs it after the last question and before "No more questions" (Windows asks for its
    permission then), before Python and anything else."""
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    env = _tools(tmp_path, python=False, gpu=None)
    calls = _vc_winget(tmp_path)
    _vc_runtime(tmp_path, missing=VC_DLLS)
    _answering(co / "install.ps1", {"Install Python 3.13 now": "", VC_QUESTION: "", PLAMO_QUESTION: "y"})
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 1, r.stdout + r.stderr  # the fake py ends the run at the program folder
    out = r.stdout
    assert _calls(calls) == [VC_WINGET.split(), PYTHON_WINGET.split()]
    places = [out.index("asked:   Install Python 3.13 now"), out.index(VC_HOW), out.index("asked:   " + VC_QUESTION),
              out.index("asked:   " + PLAMO_QUESTION), out.index(f"GB  {VC_NAME} (to download)"),
              out.index(f"Installing the {VC_NAME}: Windows asks for your permission."), out.index(VC_INSTALLED),
              out.index("No more questions."), out.index("[3/7] Program files"), out.index("ok: Python 3.13.1 installed")]
    assert places == sorted(places)
    assert "restart" not in out


@pytest.mark.parametrize("state", ["missing", "old"])
def test_yes_installs_the_runtime_as_it_installs_python(tmp_path, state):
    co, env, calls = _python_there(tmp_path)
    _vc_missing_or_old(tmp_path, state)
    r = _run(co / "install.ps1", "-Yes", env=env)
    assert r.returncode == 1 and "could not create" in r.stdout, r.stdout + r.stderr  # (the fake py's end)
    assert f"{VC_QUESTION} [Y/n] y (-Yes)" in r.stdout and VC_INSTALLED in r.stdout
    assert _calls(calls) == [VC_WINGET.split()] and _waits(tmp_path) == []


@pytest.mark.parametrize("code", [-1978334964, 1602, 1223], ids=["winget's cancelled", "1602", "1223"])
def test_windows_permission_not_given_stops_the_install_before_anything_is_installed(tmp_path, code):
    co, env, calls = _python_there(tmp_path)
    _vc_winget(tmp_path, code, installs=False)
    _vc_runtime(tmp_path, missing=VC_DLLS)
    r = _run(co / "install.ps1", "-Yes", env=env)
    assert r.returncode == DECLINED and _lines(r.stdout)[-4:] == [*VC_WAY, VC_PERMISSION, ASKS_AGAIN], r.stdout
    assert len(_calls(calls)) == 1 and _waits(tmp_path) == []  # (not asked again: a no is a no)
    assert "No more questions." not in r.stdout and "[3/7]" not in r.stdout


@pytest.mark.parametrize("code", [3010, 0, -1978334967], ids=["3010", "a DLL waiting for the restart", "winget's"])
def test_a_restart_windows_needs_first_is_said_and_stops_the_install(tmp_path, code):
    co, env, calls = _python_there(tmp_path)
    _vc_winget(tmp_path, code, installs=False)
    _vc_runtime(tmp_path, VC_OLD)
    if code == 0:  # (the installer's 3010, which winget counts as success for this package: a DLL that was in use)
        (tmp_path / "pending-renames.txt").write_text("\\??\\C:\\Config.Msi\\x.rbf\n\n\\??\\C:\\Windows\\system32\\msvcp140.dll\n")
    r = _run(co / "install.ps1", "-Yes", env=env)
    lines = _stopped(r, tmp_path, VC_RESTART)
    assert len(_calls(calls)) == 1 and _waits(tmp_path) == [] and "[3/7]" not in lines


def test_a_restart_wanted_after_the_runtime_is_in_place_is_said_and_the_install_goes_on(tmp_path):
    co, env, calls = _python_there(tmp_path)
    _vc_winget(tmp_path, 3010)
    _vc_runtime(tmp_path, VC_OLD)
    r = _run(co / "install.ps1", "-Yes", env=env)
    lines = _lines(r.stdout)
    assert lines.index(VC_INSTALLED) + 1 == lines.index(
        "Windows wants a restart to finish it: restart the computer when this installation has ended.")
    assert r.returncode == 1 and "could not create" in r.stdout  # (the fake py's end, after it)


@pytest.mark.parametrize("times", [2, 3])
def test_a_runtime_winget_does_not_install_is_tried_again_and_then_stops_the_install(tmp_path, times):
    co, env, _calls_file = _python_there(tmp_path)
    puts = "".join(f'>"{tmp_path / "system32" / name}" echo {VC_NEW}\n' for name in VC_DLLS)
    args = _winget_failing(tmp_path, times, puts)
    _vc_runtime(tmp_path, missing=VC_DLLS)
    r = _run(co / "install.ps1", "-Yes", env=env)
    failed = f"the {VC_NAME} did not install (winget's exit code 1)"
    assert len(args.read_text().splitlines()) == min(times + 1, 3) and _waits(tmp_path) == [15] * min(times, 2)
    assert _attempts_said(r.stdout)[:2] == [f"Attempt {n} of 3: {failed}. Trying again in 15 seconds." for n in (1, 2)]
    if times == 2:
        assert r.returncode == 1 and VC_INSTALLED in r.stdout and "could not create" in r.stdout
        return
    lines = _stopped(r, tmp_path, f"{failed}; tried 3 times. {NETWORK}")
    assert lines.index(VC_WAY[0]) < lines.index(f"error: {failed}; tried 3 times. {NETWORK}")  # the way, before the stop


def test_a_runtime_still_missing_after_winget_says_it_succeeded_stops_at_once(tmp_path):
    """winget found nothing to do (or installed it) and the files are still not there: another attempt would change
    nothing; Microsoft's installer repairs it."""
    co, env, calls = _python_there(tmp_path)
    _vc_winget(tmp_path, -1978335189, installs=False)  # (winget's UPDATE_NOT_APPLICABLE: its record says installed)
    _vc_runtime(tmp_path, missing=("vcruntime140_threads.dll",))
    r = _run(co / "install.ps1", "-Yes", env=env)
    error = (f"after winget (exit code -1978335189), the {VC_NAME} in {tmp_path / 'system32'} is still missing or "
             f"older than version {VC_MIN}.")
    lines = _stopped(r, tmp_path, error)
    assert lines.index(VC_WAY[0]) < lines.index("error: " + error)
    assert len(_calls(calls)) == 1 and _waits(tmp_path) == []


@pytest.mark.parametrize("culture", ["", "ja-JP"])
def test_the_runtime_s_lines_come_in_this_pc_s_language_with_microsoft_s_name_for_it(tmp_path, culture):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    _vc_runtime(tmp_path, VC_OLD)
    env = _tools(tmp_path)
    env["FAKE_UI_CULTURE"] = culture
    r = _run(co / "install.ps1", "-DryRun", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    texts = _texts()
    said = [VC_SAID["old"].replace(VC_NAME, "{0}").replace(VC_MIN, "{1}").replace(VC_OLD, "{2}"), VC_HOW,
            VC_QUESTION.replace(VC_NAME, "{0}")]
    if culture:
        said = [texts[line]["ja"] for line in said]
        assert texts["Microsoft Visual C++ v14 Redistributable (x64)"]["ja"] == VC_NAME_JA
    name = VC_NAME_JA if culture else VC_NAME
    for line in said:
        assert line.format(name, VC_MIN, VC_OLD) in r.stdout
    assert f"{name}" in r.stdout and (culture == "") == (VC_NAME in r.stdout)


# the final check where PyTorch does not start for the runtime: doctor's lines (taslation/cli.py)
TORCH_126 = ('  torch         MISSING ([WinError 126] The specified module could not be found. Error loading '
             '"C:\\x\\.venv\\Lib\\site-packages\\torch\\lib\\c10.dll" or one of its dependencies.)')


def _pe(linker: tuple[int, int]) -> bytes:
    """The start of a 64-bit DLL's file as a linker of version *linker* (major, minor) writes it: its DOS header, PE
    signature, file header and the optional header's first bytes."""
    head = bytearray(512)
    head[0:2] = b"MZ"
    head[0x3C:0x40] = (0x80).to_bytes(4, "little")
    head[0x80:0x84] = b"PE\0\0"
    head[0x84:0x86] = (0x8664).to_bytes(2, "little")  # (x64)
    head[0x98:0x9A] = (0x20B).to_bytes(2, "little")  # (PE32+)
    head[0x9A], head[0x9B] = linker
    return bytes(head)


@needs_venv
@pytest.mark.parametrize("state", ["missing", "old"])
def test_the_final_check_names_the_runtime_when_pytorch_cannot_start_for_it(tmp_path, state):
    """Step 1 found the runtime good enough, and PyTorch does not start at the end: a DLL gone meanwhile, or the
    PyTorch the run installed built by a newer toolset than the runtime there (Get-VcRuntimeNeed reads it). The cause
    in this PC's language, in place of doctor's lines on it; the rest of doctor's lines as they are."""
    co = _fake_checkout(tmp_path)
    runtime_line = (f"{VC_NAME}: MISSING (vcruntime140_threads.dll not in C:\\Windows\\System32) -> run install.cmd "
                    f"again to install it, or install it from {VC_URL}")
    doctor = "\n".join(([runtime_line] if state == "missing" else []) +
                       [TORCH_126, ENGINE_MISSING, "Result: something is missing (see above)"])
    env = _whole_install(co, tmp_path, doctor=doctor, doctor_code=1)
    _translation_there(co)
    torch_cpu = co / ".venv" / "Lib" / "site-packages" / "torch" / "lib" / "torch_cpu.dll"
    if state == "missing":
        change = f"import os\nos.remove({str(tmp_path / 'system32' / 'vcruntime140_threads.dll')!r})\n"
    else:
        change = (f"from pathlib import Path\np = Path({str(torch_cpu)!r})\np.parent.mkdir(parents=True, exist_ok=True)\n"
                  f"p.write_bytes({_pe((14, 53))!r})\n")
    (tmp_path / "fake_modules" / "taslation.py").write_text(
        f"import sys\nif __name__ == '__main__':\n" + "".join(f"    {line}\n" for line in change.splitlines()) +
        f"    print({doctor!r})\n    sys.exit(1)\n")
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    lines = _lines(r.stdout)
    cause = {"missing": (f"The program files cannot start: the {VC_NAME} is missing (vcruntime140_threads.dll not in "
                         f"{tmp_path / 'system32'})."),
             "old": (f"The program files cannot start: they need the {VC_NAME} in version 14.53 or newer, and this "
                     f"computer has version {VC_NEW}.")}[state]
    at = lines.index("Not ready yet:")
    assert lines[at:at + 4] == ["Not ready yet:", cause,
                                f"Run install.cmd again, which offers to install it, or install it from {VC_URL}",
                                ENGINE_MISSING]
    assert "WinError" not in r.stdout and "-> run install.cmd again to install it" not in r.stdout
    assert NOT_READY in lines and "TASlation is installed." not in lines


@needs_venv
def test_pytorch_that_does_not_start_for_another_reason_is_said_as_doctor_says_it(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _whole_install(co, tmp_path, doctor=f"{TORCH_126}\nResult: something is missing (see above)", doctor_code=1)
    _translation_there(co)
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    lines = _lines(r.stdout)
    assert lines[lines.index("Not ready yet:") + 1] == TORCH_126.strip() and "Visual C++" not in r.stdout


# install.ps1's own look at the runtime, unsandboxed: its constants and functions as they are (`_vc_functions`)
WOW64_SHELL = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "SysWOW64" / "WindowsPowerShell" / "v1.0" / "powershell.exe"


def _vc_functions(*names: str) -> str:
    """install.ps1's constants on the runtime and its functions *names*, as they are there, for a probe."""
    text = (ROOT / "install.ps1").read_text("ascii").replace("\r\n", "\n")
    parts = ["Set-StrictMode -Version 2.0\n$ErrorActionPreference = 'Stop'\n",
             re.search(r"^\$VcRuntimeDlls = .*?\)\n", text, re.M | re.S).group(0),
             re.search(r"^\$VcRuntimeMin = .*\n", text, re.M).group(0),
             re.search(r"^\$VcRuntimeRestartCodes = .*\n", text, re.M).group(0)]
    for name in names:
        parts.append(re.search(rf"^function {name}\b.*?^\}}\n", text, re.M | re.S).group(0))
    return "".join(parts)


def test_doctor_and_the_installer_look_for_the_same_runtime_and_give_the_same_address():
    from taslation import cli

    text = (ROOT / "install.ps1").read_text("ascii")
    dlls = re.search(r"^\$VcRuntimeDlls = @\((.*?)\)", text, re.M | re.S).group(1)
    assert tuple(re.findall(r"'([^']+)'", dlls)) == cli.VC_RUNTIME_DLLS == VC_DLLS
    assert f"$VcRuntimeUrl = '{cli.VC_RUNTIME_URL}'" in text and cli.VC_RUNTIME_URL == VC_URL
    # doctor's line as the final check finds it (MISSING) and puts it aside for the cause in this PC's language
    assert "MISSING" in cli.VC_RUNTIME_MISSING and cli.VC_RUNTIME_MISSING.startswith(VC_NAME + ": ")
    assert "'^\\s*torch\\s+MISSING|^Microsoft Visual C\\+\\+ v14 Redistributable'" in text


def test_install_ps1_reads_the_linker_s_version_and_what_pytorch_needs_from_it(tmp_path):
    lib = tmp_path / ".venv" / "Lib" / "site-packages" / "torch" / "lib"
    lib.mkdir(parents=True)
    (tmp_path / "text.dll").write_text("not a DLL")
    probe = _vc_functions("Get-LinkerVersion", "Get-VcRuntimeNeed") + f"$Venv = '{tmp_path / '.venv'}'\n"
    cases = []
    for linker in ((14, 53), (14, 0), (14, 42), None):  # (14.0: what an lld-link build says)
        (lib / "torch_cpu.dll").unlink(missing_ok=True)
        if linker:
            (lib / "torch_cpu.dll").write_bytes(_pe(linker))
        r = _ps(RUN_SHELL, probe + f"\"$(Get-LinkerVersion '{lib / 'torch_cpu.dll'}')|$(Get-VcRuntimeNeed)\"")
        assert r.returncode == 0 and not r.stderr.strip(), r.stdout + r.stderr
        cases.append(r.stdout.strip())
    assert cases == ["14.53|14.53", "14.0|14.44", "14.42|14.44", "|14.44"]
    r = _ps(RUN_SHELL, probe + f"\"$(Get-LinkerVersion '{tmp_path / 'text.dll'}')|\"")
    assert r.stdout.strip() == "|"
    real = Path(sys.prefix) / "Lib" / "site-packages" / "torch" / "lib" / "torch_cpu.dll"  # (this environment's torch)
    if real.is_file():
        head = real.read_bytes()[:4096]
        pe = int.from_bytes(head[0x3C:0x40], "little")
        r = _ps(RUN_SHELL, probe + f"\"$(Get-LinkerVersion '{real}')\"")
        assert r.stdout.strip() == f"{head[pe + 26]}.{head[pe + 27]}"


def test_a_restart_is_wanted_by_the_exit_code_or_by_a_runtime_dll_waiting_for_it():
    probe = _vc_functions("Test-VcRuntimeRestart") + "$script:pending = @()\nfunction Get-PendingRenames { $script:pending }\n"
    checks = [("3010", "@()"), ("1641", "@()"), ("-1978334967", "@()"), ("0", "@()"), ("1", "@()"),
              ("0", "@('\\??\\C:\\Windows\\system32\\MSVCP140.dll', '')"), ("0", "@('\\??\\C:\\Windows\\system32\\other.dll', '')")]
    r = _ps(RUN_SHELL, probe + "".join(f"$script:pending = {pending}; [string](Test-VcRuntimeRestart {code})\n"
                                       for code, pending in checks))
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.split() == ["True", "True", "True", "False", "False", "True", "False"]


MACHINE_PROBE = """
$folder = Get-VcRuntimeFolder
$bytes = [IO.File]::ReadAllBytes((Join-Path $folder 'msvcp140.dll'))
$pe = [BitConverter]::ToInt32($bytes, 0x3C)
$state = Get-VcRuntimeState ([version]'14.0')
$time = Measure-Command { $null = Get-VcRuntimeState ([version]'14.42') }
"{0}|{1}|{2:X4}|{3}|{4}|{5}" -f [Environment]::Is64BitProcess, $folder, [BitConverter]::ToUInt16($bytes, $pe + 4), $state.State, $state.Oldest, [int]$time.TotalMilliseconds
"""


@pytest.mark.skipif(not (Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "msvcp140.dll").is_file(),
                    reason="this computer has no msvcp140.dll in System32")
@pytest.mark.skipif(not WOW64_SHELL.is_file(), reason="no 32-bit Windows PowerShell here")
def test_a_32_bit_powershell_looks_at_the_64_bit_system32_as_a_64_bit_one_does():
    """install.cmd started by a 32-bit program runs the 32-bit Windows PowerShell, which is shown SysWOW64 as System32:
    the look goes through Sysnative and finds the 64-bit DLLs PyTorch loads (machine 8664), as the 64-bit one finds
    them in System32. Read-only, on this computer's own files; and the look takes no time worth a word."""
    probe = _vc_functions("Get-VcRuntimeFolder", "Get-FileVersion", "Get-VcRuntimeState") + MACHINE_PROBE
    seen = {}
    for shell in (RUN_SHELL, str(WOW64_SHELL)):
        r = _ps(shell, probe)
        assert r.returncode == 0 and not r.stderr.strip(), r.stdout + r.stderr
        seen[shell] = r.stdout.strip().split("|")
    bits64, bits32 = seen[RUN_SHELL], seen[str(WOW64_SHELL)]
    windows = os.environ.get("SystemRoot", r"C:\Windows")
    assert bits64[:3] == ["True", os.path.join(windows, "System32"), "8664"]
    assert bits32[:3] == ["False", os.path.join(windows, "Sysnative"), "8664"]
    assert bits64[3:5] == bits32[3:5] and bits64[3] in ("ok", "missing")  # (the same files, the same versions)
    assert int(bits64[5]) < 250 and int(bits32[5]) < 250, (bits64, bits32)  # milliseconds


UPDATE_NOT_FINISHED = ("The update is not finished: the new version's files are already copied over the old version's, "
                       "which are not kept.")
UPDATE_GOES_ON = ("Everything installed and downloaded so far is kept: run update.cmd again with the same ZIP, and it "
                  "goes on from there.")


def _installed_before(co: Path, tmp: Path) -> dict:
    """An installation that got to its end (`_whole_install`, its shortcut made): the environment for a run after it."""
    env = _whole_install(co, tmp)
    _translation_there(co)
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0 and (tmp / "start menu" / "TASlation.lnk").is_file(), r.stdout + r.stderr
    return env


@needs_venv
@pytest.mark.parametrize("starts", [True, False], ids=["it starts as it is", "it does not start"])
def test_a_stopped_update_says_so_and_keeps_the_shortcut_only_while_taslation_starts(tmp_path, starts):
    """update.cmd has copied the new files when its install stops: the old version is gone, and the Start menu keeps
    TASlation only while it starts as it is now."""
    co = _fake_checkout(tmp_path)
    env = _installed_before(co, tmp_path)
    if starts:
        _starting_taslation(tmp_path)
    _fail(tmp_path, "program", 3)  # the new version's parts do not download
    env["TASLATION_UPDATING"] = "1"
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "error: " + f"{FAILING_STEPS['program']}; tried 3 times. {NETWORK}" in _lines(r.stdout)
    assert _lines(r.stdout)[-5:] == [NOT_FINISHED, UPDATE_NOT_FINISHED, STARTS_AS_IT_IS if starts else DOES_NOT_START,
                                     UPDATE_GOES_ON, DETAILS]
    assert (tmp_path / "start menu" / "TASlation.lnk").is_file() == starts


@needs_venv
def test_a_stop_over_an_installation_that_starts_leaves_its_shortcut(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _installed_before(co, tmp_path)
    _starting_taslation(tmp_path)
    _fail(tmp_path, "reading", 3)
    r = _run(co / "install.ps1", env=env)
    lines = _stopped(r, tmp_path, f"{FAILING_STEPS['reading']}; tried 3 times. {NETWORK}", installed=True)
    assert lines[-3] == STARTS_AS_IT_IS and (tmp_path / "start menu" / "TASlation.lnk").is_file()
    assert UPDATE_NOT_FINISHED not in lines


@needs_venv
def test_a_no_in_an_update_says_the_update_is_not_finished_and_asks_again_next_time(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _installed_before(co, tmp_path)
    _starting_taslation(tmp_path)
    shutil.rmtree(co / "models" / "translators")  # (the new version's model is not there: PLaMo's question, no console)
    (tmp_path / "fake_modules" / "pip-calls.txt").unlink()
    env["TASLATION_UPDATING"] = "1"
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == DECLINED, r.stdout + r.stderr
    assert _lines(r.stdout)[-4:] == [NO_PLAMO, UPDATE_NOT_FINISHED, STARTS_AS_IT_IS,
                                     "To finish it, run update.cmd again with the same ZIP: it asks again."]
    assert "[2/7]" not in r.stdout and not (tmp_path / "fake_modules" / "pip-calls.txt").exists()
    assert (tmp_path / "start menu" / "TASlation.lnk").is_file()


@needs_venv
@pytest.mark.parametrize("ending", ["declined", "failed", "refused"])
def test_the_last_lines_are_in_japanese_on_a_japanese_pc(tmp_path, ending):
    ja = {english: texts["ja"] for english, texts in _texts().items()}
    co = _fake_checkout(tmp_path)
    env = _failing_install(co, tmp_path, "translator", 0)
    env["FAKE_UI_CULTURE"] = "ja-JP"
    if ending != "declined":  # (-Yes agrees to PLaMo's licence only through its variable: no question in Japanese)
        env[PLAMO_CONSENT] = PLAMO_SENTENCE
        _fail(tmp_path, "translator", 3, code=5 if ending == "refused" else 1)
    r = _run(co / "install.ps1", "-Yes", env=env)
    lines = _lines(r.stdout)
    if ending == "declined":
        assert r.returncode == DECLINED
        assert lines[-2:] == [ja["Installation stopped: TASlation cannot translate into {0} without PLaMo."].format("English"),
                              ja[AGREE_LATER]]
        return
    if ending == "failed":
        what = ja["the translation model did not install (exit code {0})"].format(1)
        error = ja["{0}; tried {1} times. {2}"].format(what, 3, ja[NETWORK])
        again = ja[GOES_ON]
        assert ja["Attempt {0} of {1}: {2}. Trying again in {3} seconds."].format(1, 3, what, 15) in lines
    else:
        error = ja["{0}: " + REFUSED_ADVICE].format(ja["the translation model did not install"])
        again = ja[REFUSED_GOES_ON]
    assert r.returncode == (5 if ending == "refused" else 1), r.stdout + r.stderr
    assert ja["error"] + ": " + error in lines and lines[-3:] == [ja[NOT_INSTALLED_YET], again, ja[DETAILS]]


@pytest.mark.skipif(sys.prefix == sys.base_prefix, reason="needs a virtual environment's launcher to copy")
def test_details_are_there_in_a_dry_run(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _whole_install(co, tmp_path)
    _translation_there(co)
    r = _run(co / "install.ps1", "-DryRun", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "CPU build already installed" in r.stdout and "for English (the language from built-in)" in r.stdout
    assert "goes to" in r.stdout and "taslation doctor" in r.stdout


# ---- window closed while the program folder was made


def test_a_program_folder_without_pip_is_repaired_before_any_download(tmp_path):
    if sys.prefix == sys.base_prefix:
        pytest.skip("needs a virtual environment's launcher to copy")
    co = _fake_checkout(tmp_path)
    env = _whole_install(co, tmp_path)
    _translation_there(co)
    fake = tmp_path / "fake_modules"
    (fake / "no-pip").write_text("")
    (fake / "ensurepip.py").write_text(
        "from pathlib import Path\nPath(__file__).with_name('no-pip').unlink()\n"
        "Path(__file__).with_name('ensurepip-ran').write_text('')\n")
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert (fake / "ensurepip-ran").is_file() and "Repairing them." in r.stdout
    assert "check the network" not in r.stdout.lower() and "TASlation is installed." in r.stdout


def test_a_program_folder_pip_cannot_be_put_into_is_made_again(tmp_path):
    if sys.prefix == sys.base_prefix:
        pytest.skip("needs a virtual environment's launcher to copy")
    co = _fake_checkout(tmp_path)
    env = _whole_install(co, tmp_path)
    _translation_there(co)
    fake = tmp_path / "fake_modules"
    (fake / "no-pip").write_text("")
    (fake / "ensurepip.py").write_text("raise SystemExit(1)\n")
    (co / ".venv" / "leftover").write_text("")
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 1  # the fake py refuses to make it
    assert "could not create" in r.stdout and not (co / ".venv").exists()


# ---- failures


def _low_disk(script: Path) -> None:
    _override(script, "function Get-FreeGB([string]$Path) { return 0.1 }")


@pytest.mark.parametrize("switches", [(), ("-Yes",)], ids=["no console", "with -Yes"])
def test_too_little_disk_stops_before_any_download(tmp_path, switches):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    _low_disk(co / "install.ps1")
    _translation_there(co)  # (nothing to agree to: the disk is the question)
    r = _run(co / "install.ps1", *switches, env=_tools(tmp_path, gpu=None, ollama=True))
    assert r.returncode == 1 and "too little disk space" in r.stdout and "[3/7]" not in r.stdout
    assert not (tmp_path / "bin" / "winget-args.txt").exists()
    assert _lines(r.stdout)[-3:] == [NOT_INSTALLED_YET, GOES_ON, DETAILS]


def test_a_person_may_go_on_with_too_little_disk(tmp_path):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    _low_disk(co / "install.ps1")
    _answering(co / "install.ps1", {PLAMO_QUESTION: "y", "Go on anyway": "y"})
    r = _run(co / "install.ps1", env=_tools(tmp_path, gpu=None))
    assert "[3/7]" in r.stdout and "could not create" in r.stdout  # the fake py ends it


def _short_limit(script: Path, enabled: bool) -> None:
    _override(script, "$MaxRootLength = 5", f"function Test-LongPathsEnabled {{ return ${str(enabled).lower()} }}")


def test_a_long_path_stops_with_a_plain_message(tmp_path):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    _short_limit(co / "install.ps1", False)
    r = _run(co / "install.ps1", "-DryRun", env=_tools(tmp_path))
    assert r.returncode == 1 and "path is too long" in r.stdout and "somewhere shorter" in r.stdout


def test_a_long_path_is_fine_with_long_paths_enabled(tmp_path):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    _short_limit(co / "install.ps1", True)
    r = _run(co / "install.ps1", "-DryRun", env=_tools(tmp_path))
    assert r.returncode == 0 and "too long" not in r.stdout


def test_the_real_limit_leaves_room_for_the_longest_file():
    """The root, a backslash and the longest file in .venv (154 characters, measured in torch 2.15.0's CPU wheel) stay
    under 260, the length at which Windows without long paths no longer opens a file."""
    text = (ROOT / "install.ps1").read_text(encoding="ascii")
    assert "$MaxRootLength = 100" in text and 100 + 1 + 154 < 260


@pytest.mark.parametrize("nested", ["taslation-main", "taslation-1.0", "copy"])
def test_an_update_copied_one_level_too_deep_is_warned_about(tmp_path, nested):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    (co / nested).mkdir()
    (co / nested / "install.ps1").write_text("")
    (co / nested / "pyproject.toml").write_text("")
    r = _run(co / "install.ps1", "-DryRun", env=_tools(tmp_path))
    assert r.returncode == 0, r.stdout + r.stderr
    assert f"The folder {nested} inside this one holds another copy" in r.stdout
    assert "choose Replace" in r.stdout


def test_no_nested_copy_no_warning(tmp_path):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    r = _run(co / "install.ps1", "-DryRun", env=_tools(tmp_path))
    assert "another copy" not in r.stdout


# ---- the translator model the language needs


def test_plamo_s_licence_is_shown_and_its_agreement_passed_on(tmp_path):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    r = _run(co / "install.ps1", "-DryRun", env=_tools(tmp_path, ollama=True, gpu=None))
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert "PLaMo Community License" in out and "non-commercial use is free" in out and "article 5" in out
    assert "https://plamo.preferredai.jp/info/plamo-community-license-en" in out
    assert PLAMO_QUESTION + " (PLaMo is then downloaded)? [y/N] (dry run: would ask; counted as y)" in out
    assert "--translator-for English --brief --keep-partial --plamo-agreed install" in out
    assert "translation model PLaMo 3 Translate 2B (to download)" in out


@pytest.mark.parametrize("switches", [(), ("-Yes",)], ids=["no console", "with -Yes"])
def test_nobody_s_yes_agrees_to_plamo_and_the_install_stops(tmp_path, switches):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    r = _run(co / "install.ps1", *switches, env=_tools(tmp_path, ollama=True, gpu=None))
    out = r.stdout
    assert PLAMO_QUESTION in out
    _declined(r, tmp_path, NO_PLAMO, AGREE_LATER)
    assert not (co / ".venv").exists()
    if switches:
        assert "-Yes does not agree to a licence" in out


@needs_venv
@pytest.mark.parametrize("cmd", [False, True], ids=["a person's no", "install.cmd -Yes"])
def test_a_no_to_plamo_installs_nothing_and_says_so_last(tmp_path, cmd):
    co = _fake_checkout(tmp_path)
    env = _whole_install(co, tmp_path, doctor=ENGINE_MISSING, doctor_code=1)
    _engine_there(co)
    if cmd:  # (-Yes agrees to no licence; the wrapper passes the exit code on and does not wait)
        r = _run_cmd(co / "install.cmd", "-Yes", env=env)
    else:
        _answering(co / "install.ps1", {PLAMO_QUESTION: ""})  # Enter is no
        r = _run(co / "install.ps1", env=env)
        assert PLAMO_QUESTION + " (PLaMo is then downloaded)? [y/N] = " in r.stdout
    _declined(r, tmp_path, NO_PLAMO, AGREE_LATER)


@pytest.mark.parametrize("turkish_says", ["n", "no console"])
def test_a_no_to_the_qwen_model_stops_the_install_too(tmp_path, turkish_says):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    env = _tools(tmp_path, ollama=True, gpu=None)
    env["FAKE_UI_CULTURE"] = "tr-TR"  # (the window's Turkish: Qwen)
    if turkish_says == "n":
        _answering(co / "install.ps1", {"Download the translation model": "n"})
    r = _run(co / "install.ps1", env=env)
    _declined(r, tmp_path,
              "Installation stopped: TASlation cannot translate into Turkish without the translation model "
              f"{QWEN_SHOWN}.",
              ASKS_AGAIN)


# ---- an automated check's agreement to the licences: with -Yes only, by a variable holding an exact sentence


OCR_CONSENT = "TASLATION_AGREE_OCR_LICENCE"
OCR_SENTENCE = "I agree to CC BY-NC-SA 4.0"
PLAMO_CONSENT = "TASLATION_AGREE_PLAMO_LICENCE"
PLAMO_SENTENCE = "I agree to the PLaMo Community License"
OCR_AGREED = ("CC BY-NC-SA 4.0 (https://creativecommons.org/licenses/by-nc-sa/4.0/) is agreed to through "
              "TASLATION_AGREE_OCR_LICENCE, by whoever set that variable.")
PLAMO_AGREED = ("The PLaMo Community License (https://plamo.preferredai.jp/info/plamo-community-license-en, "
                "https://plamo.preferredai.jp/info/plamo-community-license-ja) is agreed to through "
                "TASLATION_AGREE_PLAMO_LICENCE, by whoever set that variable.")
YES_DOES_NOT_AGREE = "[y/N] (-Yes does not agree to a licence; run install.cmd and answer it yourself)"
PLAMO_ASKED = PLAMO_QUESTION + " (PLaMo is then downloaded)?"


def _not_agreed(name: str) -> str:
    return f"[y/N] n ({name} is set, but not to the sentence in install.ps1's help that agrees: not agreed)"


def test_the_exact_sentence_with_yes_agrees_to_the_ocr_licence_and_says_by_whom(tmp_path):
    co = _without_the_model(tmp_path)
    env = _tools(tmp_path, gpu=None)
    env[OCR_CONSENT] = OCR_SENTENCE
    r = _run(co / "install.ps1", "-Yes", env=env)
    out = r.stdout
    assert STOPPED not in out
    # the licence as the question shows it, the answer that counts and by whom, with its name and address again
    assert out.index("Their licence is CC BY-NC-SA 4.0:") < out.index("  https://creativecommons.org/licenses/by-nc-sa/4.0/")
    assert out.index("https://creativecommons.org/licenses/by-nc-sa/4.0/") < out.index(LICENCE + " [y/N] y (" + OCR_CONSENT + ")")
    assert "  " + OCR_AGREED in out
    # that variable is for this licence only: PLaMo's is not agreed to, and the run stops there with nothing done
    assert PLAMO_ASKED + " " + YES_DOES_NOT_AGREE in out and PLAMO_AGREED not in out
    _declined(r, tmp_path, NO_PLAMO, AGREE_LATER)


def test_both_sentences_with_yes_go_past_the_questions(tmp_path):
    co = _without_the_model(tmp_path)
    env = _tools(tmp_path, gpu=None)
    env[OCR_CONSENT] = OCR_SENTENCE
    env[PLAMO_CONSENT] = PLAMO_SENTENCE
    r = _run(co / "install.ps1", "-Yes", env=env)
    assert r.returncode == 1 and "could not create" in r.stdout  # the fake py ends the run there
    assert "  " + OCR_AGREED in r.stdout and "  " + PLAMO_AGREED in r.stdout and "[3/7]" in r.stdout


@pytest.mark.parametrize("value", [OCR_SENTENCE.lower(), OCR_SENTENCE + " ", " " + OCR_SENTENCE, OCR_SENTENCE + ".",
                                   "yes", "y", "1", "true", PLAMO_SENTENCE],
                         ids=["lower case", "a space after", "a space before", "a full stop", "yes", "y", "1", "true",
                              "the other licence's"])
def test_any_other_value_agrees_to_nothing_and_the_run_says_so(tmp_path, value):
    co = _without_the_model(tmp_path)
    env = _tools(tmp_path)
    env[OCR_CONSENT] = value
    r = _run(co / "install.ps1", "-Yes", env=env)
    assert LICENCE + " " + _not_agreed(OCR_CONSENT) in r.stdout and OCR_AGREED not in r.stdout
    _nothing_done(co, r)


def test_an_empty_value_is_no_value_and_yes_goes_on_as_before(tmp_path):
    co = _without_the_model(tmp_path)
    env = _tools(tmp_path)
    env[OCR_CONSENT] = ""  # (Windows keeps no empty variable: the process has none)
    r = _run(co / "install.ps1", "-Yes", env=env)
    assert LICENCE + " " + YES_DOES_NOT_AGREE in r.stdout and OCR_CONSENT not in r.stdout
    _nothing_done(co, r)


def test_yes_alone_says_nothing_of_the_variables(tmp_path):
    co = _without_the_model(tmp_path)
    r = _run(co / "install.ps1", "-Yes", env=_tools(tmp_path))
    assert LICENCE + " " + YES_DOES_NOT_AGREE in r.stdout
    assert OCR_CONSENT not in r.stdout and PLAMO_CONSENT not in r.stdout
    _nothing_done(co, r)


@pytest.mark.parametrize("console", [False, True], ids=["no console", "a person at the console"])
def test_without_yes_the_sentence_is_ignored_and_a_person_is_asked(tmp_path, console):
    co = _without_the_model(tmp_path)
    if console:
        _answering(co / "install.ps1", {LICENCE: ""})  # Enter is no, whatever the variable says
    env = _tools(tmp_path)
    env[OCR_CONSENT] = OCR_SENTENCE
    env[PLAMO_CONSENT] = PLAMO_SENTENCE
    r = _run(co / "install.ps1", env=env)
    out = r.stdout
    assert (LICENCE + " [y/N] = " if console else LICENCE + " [y/N] n (no console to ask)") in out
    assert OCR_CONSENT not in out and OCR_AGREED not in out
    _nothing_done(co, r)


@needs_venv
def test_the_exact_sentence_with_yes_agrees_to_plamo_and_the_record_says_where(tmp_path):
    co = _fake_checkout(tmp_path)  # (the OCR models are there: no question about them, whatever their variable says)
    env = _whole_install(co, tmp_path)
    _engine_there(co)  # the model is not there yet
    env[PLAMO_CONSENT] = PLAMO_SENTENCE
    env[OCR_CONSENT] = "anything"
    r = _run(co / "install.ps1", "-Yes", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert LICENCE not in out and OCR_CONSENT not in out
    assert out.index("https://plamo.preferredai.jp/info/plamo-community-license-ja") < out.index(
        PLAMO_ASKED + " [y/N] y (" + PLAMO_CONSENT + ")") < out.index("  " + PLAMO_AGREED)
    assert "TASlation is installed." in out
    translator = (co / "setup_models.py").with_name("setup-args.txt").read_text().splitlines()[-1]
    assert translator.endswith(f"--translator-for English --brief --keep-partial --plamo-agreed {PLAMO_CONSENT}")


@pytest.mark.parametrize("value", [PLAMO_SENTENCE.upper(), OCR_SENTENCE, "I agree"], ids=["capitals", "the OCR one", "short"])
def test_a_wrong_sentence_for_plamo_stops_the_install_and_says_so(tmp_path, value):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    env = _tools(tmp_path, ollama=True, gpu=None)
    env[PLAMO_CONSENT] = value
    r = _run(co / "install.ps1", "-Yes", env=env)
    out = r.stdout
    assert PLAMO_ASKED + " " + _not_agreed(PLAMO_CONSENT) in out and PLAMO_AGREED not in out
    _declined(r, tmp_path, NO_PLAMO, AGREE_LATER)


def test_each_licence_has_its_own_variable(tmp_path):
    co = _without_the_model(tmp_path)
    env = _tools(tmp_path)
    env[PLAMO_CONSENT] = PLAMO_SENTENCE  # PLaMo's agreement says nothing of the OCR models
    r = _run(co / "install.ps1", "-Yes", env=env)
    assert LICENCE + " " + YES_DOES_NOT_AGREE in r.stdout
    _nothing_done(co, r)


@pytest.mark.parametrize("agrees", [True, False], ids=["the sentences", "other values"])
def test_a_dry_run_says_what_the_variables_would_do(tmp_path, agrees):
    co = _without_the_model(tmp_path)
    env = _tools(tmp_path, ollama=True, gpu=None)
    env[OCR_CONSENT] = OCR_SENTENCE if agrees else "no"
    env[PLAMO_CONSENT] = PLAMO_SENTENCE if agrees else "no"
    before = sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*"))
    r = _run(co / "install.ps1", "-DryRun", "-Yes", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    if agrees:
        assert (LICENCE + f" [y/N] (dry run: {OCR_CONSENT} holds the sentence that agrees, so a real run counts it "
                "as y)") in out
        assert (PLAMO_ASKED + f" [y/N] (dry run: {PLAMO_CONSENT} holds the sentence that agrees, so a real run "
                "counts it as y)") in out
        assert f"--keep-partial --plamo-agreed {PLAMO_CONSENT}" in out
    else:
        for question, name in ((LICENCE, OCR_CONSENT), (PLAMO_ASKED, PLAMO_CONSENT)):
            assert (question + f" [y/N] (dry run: {name} is set, but not to the sentence that agrees, so a real run "
                    "counts it as n; counted as y)") in out
        assert "--keep-partial --plamo-agreed install" in out
    assert OCR_AGREED not in out and PLAMO_AGREED not in out  # nothing is agreed to in a dry run
    assert "Dry run finished; nothing was changed." in out
    assert sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*")) == before


def test_a_dry_run_without_yes_ignores_the_variables(tmp_path):
    co = _without_the_model(tmp_path)
    env = _tools(tmp_path, ollama=True, gpu=None)
    env[OCR_CONSENT] = OCR_SENTENCE
    env[PLAMO_CONSENT] = PLAMO_SENTENCE
    r = _run(co / "install.ps1", "-DryRun", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert LICENCE + " [y/N] (dry run: would ask; counted as y)" in r.stdout
    assert PLAMO_ASKED + " [y/N] (dry run: would ask; counted as y)" in r.stdout
    assert OCR_CONSENT not in r.stdout and PLAMO_CONSENT not in r.stdout


def test_the_help_says_who_agrees_through_the_variables():
    text = (ROOT / "install.ps1").read_text(encoding="ascii")
    head = " ".join(text[:text.index("[CmdletBinding()]")].split())
    assert f'{OCR_CONSENT} = "{OCR_SENTENCE}"' in head and f'{PLAMO_CONSENT} = "{PLAMO_SENTENCE}"' in head
    assert "whoever has read the licence and agrees to it sets its variable to its exact sentence" in head
    assert "setting it is that person's agreement" in head and "any other value agrees to nothing" in head
    assert "A run without -Yes asks the person and ignores both." in head
    yes = head[head.index(".PARAMETER Yes"):head.index(".PARAMETER DryRun")]
    assert "by itself never agrees to the OCR models' licence nor to PLaMo's" in yes
    assert "For automated checks by someone who has read and agrees to the licences" in yes
    assert "setting the variable is that person's agreement" in yes
    # the sentences install.ps1 compares with are the ones the help gives
    assert f"$OcrConsentVar = '{OCR_CONSENT}'" in text and f"$OcrConsentText = '{OCR_SENTENCE}'" in text
    assert f"$PlamoConsentVar = '{PLAMO_CONSENT}'" in text and f"$PlamoConsentText = '{PLAMO_SENTENCE}'" in text


@pytest.mark.parametrize("where", ["ui.json", "toml", "culture"])
def test_turkish_takes_qwen_with_its_own_question(tmp_path, where):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    env = _tools(tmp_path, ollama=True, gpu=None)
    if where == "ui.json":
        state = tmp_path / "state"
        state.mkdir()
        (state / "ui.json").write_text(json.dumps({"translation": {"language": "Turkish"}}), "utf-8")
        env["TASLATION_STATE_DIR"] = str(state)
    elif where == "toml":
        (co / "taslation.toml").write_text('target_language = "Turkish"\n', "utf-8")
    else:
        env["FAKE_UI_CULTURE"] = "tr-TR"
    r = _run(co / "install.ps1", "-DryRun", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert "Download the translation model Qwen3.5 4B for Turkish now (about 2.7 GB)? [Y/n]" in out
    assert "PLaMo" not in out and "--translator-for Turkish --brief --keep-partial" in out


def test_a_portuguese_pc_starts_with_qwen():
    command = _functions("Get-TargetLanguage", "Get-TomlValue", "Get-StateDir", "Get-WindowTarget", "Get-LanguageCode") + (
        f"$Root = '{ROOT / 'nowhere'}'; function Get-UiCulture {{ 'pt-BR' }}; "
        "$env:TASLATION_STATE_DIR = 'C:\\nowhere-state'; (Get-TargetLanguage).Name")
    r = _ps(RUN_SHELL, command)
    assert r.stdout.strip() == "Portuguese (Brazil)", r.stderr


def test_the_script_picks_the_translator_as_taslation_does():
    from taslation.translate.models import model_for_language
    from taslation.ui.constants import LANGUAGES

    from taslation.translate.models import PLAMO_CODES, QWEN_LANGUAGES

    text = (ROOT / "install.ps1").read_text(encoding="ascii")
    constants = "".join(line + "; " for line in text.splitlines()
                        if line.startswith(("$SizeQwen =", "$SizePlamo =", "$PlamoName =", "$QwenName =",
                                             "$QwenLanguages =", "$PlamoFolder =", "$PlamoFile =", "$PlamoBytes =", "$QwenFolder =",
                                             "$QwenFile =", "$QwenBytes =")))
    plamo = re.search(r"^\$PlamoLanguages = @\((.*?)\)$", text, re.M | re.S)
    assert plamo, "install.ps1 lists the languages PLaMo writes"
    constants += "$PlamoLanguages = @(" + " ".join(plamo.group(1).split()) + "); "
    # the window's names, the other spellings models.py knows, codes, odd spacing and case, and a language PLaMo lacks
    languages = [*LANGUAGES, *sorted(QWEN_LANGUAGES), *sorted(PLAMO_CODES), "zh-hant", "en", "  Portuguese  (Brazil) ",
                 "TURKISH", "Klingon"]
    names = ", ".join("'" + language.replace("'", "''") + "'" for language in languages)
    command = _functions("Get-Translator") + constants + f"foreach ($l in @({names})) {{ (Get-Translator $l).Name }}"
    r = _ps(RUN_SHELL, command)
    assert r.returncode == 0, r.stderr
    assert r.stdout.split() == [model_for_language(language).id for language in languages]


def test_the_script_keeps_each_model_where_and_as_large_as_taslation_does():
    """The folder, file name, size and size on disk of each translation model are models.py's (Test-ModelFile finds the
    file the window and doctor find, setup_models.py fetches and checks it)."""
    from taslation.translate.models import PLAMO, QWEN

    text = (ROOT / "install.ps1").read_text(encoding="ascii")
    constants = "".join(line + "; " for line in text.splitlines()
                        if re.match(r"\$(Size|Plamo|Qwen)\w* = ", line) and "@(" not in line)
    command = (_functions("Get-Translator") + constants
               + "$PlamoLanguages = @('english'); $QwenLanguages = @('turkish'); "
               "foreach ($l in 'English', 'Turkish') { $m = Get-Translator $l; "
               "\"$($m.Name)|$($m.Folder)|$($m.File)|$($m.Bytes)|$($m.GB)\" }")
    r = _ps(RUN_SHELL, command)
    assert r.returncode == 0, r.stderr
    assert r.stdout.split() == [f"{m.id}|{m.folder}|{m.file}|{m.size_bytes}|{m.size_gb}" for m in (PLAMO, QWEN)]
    assert "$TranslatorsDir = 'translators'" in text


@needs_venv
@pytest.mark.parametrize("size", [MODEL_BYTES, MODEL_BYTES - 1], ids=["whole", "a download that broke"])
def test_a_model_file_counts_as_there_only_at_its_size(tmp_path, size):
    co = _fake_checkout(tmp_path)
    env = _whole_install(co, tmp_path)
    _engine_there(co)
    _model_there(co).write_bytes(b"g" * size)
    r = _run(co / "install.ps1", env=env)  # (no console: PLaMo's question stops a run that needs the model)
    if size == MODEL_BYTES:
        assert r.returncode == 0 and "ok: translation model PLaMo 3 Translate 2B found" in r.stdout, r.stdout + r.stderr
        assert PLAMO_QUESTION not in r.stdout
    else:
        assert r.returncode == DECLINED and PLAMO_QUESTION in r.stdout, r.stdout + r.stderr


# ---- the move from TASlation 1.x, which translated through Ollama


def _user_env_log(tmp: Path) -> list[str]:
    log = tmp / "user-env.txt"
    return log.read_text().splitlines() if log.exists() else []


def _stored(tmp: Path, *names: str) -> None:
    """Ollama's model folder (the sandbox's) with a manifest for each of *names*, as Ollama 0.40 keeps them."""
    for name in names:
        model, _, tag = name.partition(":")
        path = tmp / "ollama store" / "manifests-v2" / "ollama.com" / "library" / model / (tag or "latest")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}")


def _one_x(co: Path, tmp: Path, *markers: str, record: tuple[str, ...] = (), engine: bool = True) -> dict:
    """A 1.x installation for a run over it: `_whole_install` with the translation program (unless not *engine*) and
    model of 2.0 in place, *markers* of what 1.x's install did (a marker's lines: the autostart marker lists a Run
    value), and a record in a data folder of its own saying which models 1.x installed into Ollama (*record*)."""
    env = _whole_install(co, tmp)
    if engine:
        _engine_there(co)
    _model_there(co)
    for marker in markers:
        lines = {".kv-cache-by-install": "q8_0", ".cache-ram-by-install": "0",
                 ".ollama-autostart-by-install": "about\nrun\tOllamaServe\tollama app.exe"}.get(marker, "about")
        (co / marker).write_text(lines + "\n", "utf-8")
    state = tmp / "state"
    state.mkdir(exist_ok=True)
    (state / "translator_models.json").write_text(json.dumps(
        {"licences": {}, "installed": {name: {"size_gb": 3.3} for name in record}}), "utf-8")
    env["TASLATION_STATE_DIR"] = str(state)
    return env


MIGRATION_SAID = ("TASlation 1.x translated through Ollama. This version has its own translation program and does not "
                  "use Ollama.")
REMOVE_OLLAMA = "Uninstall Ollama too?"
OLLAMA_UNINSTALL = ["uninstall", "--id", "Ollama.Ollama", "--exact", "--accept-source-agreements"]
# the move from 1.x, which no version from 2.0.0 on undoes: a person's yes first
MOVE = "Update this installation of TASlation 1.x to"
CANNOT_UNDO = "This cannot be undone: a TASlation updated to 2.0.0 or later cannot be put back to 1.x."
NOT_MOVED = "Installation stopped: this installation of TASlation 1.x is not updated to this version."
PUT_BACK = ("The files of TASlation 1.0.1 that the update had replaced are put back from the folder .previous, and the "
            "files it added are deleted.")
UPDATE_LATER = "To update it later, run update.cmd yourself and answer its questions."


@needs_venv
def test_a_1x_installation_moves_over_once_the_translation_program_and_model_are_there(tmp_path, ollama_server):
    co = _fake_checkout(tmp_path)
    env = _one_x(co, tmp_path, ".kv-cache-by-install", ".cache-ram-by-install", ".ollama-autostart-by-install",
                 record=(QWEN_NAME,))
    env.update(FAKE_USER_OLLAMA_KV_CACHE_TYPE="q8_0", FAKE_USER_LLAMA_ARG_CACHE_RAM="0")
    _ollama_at(co / "install.ps1", ollama_server, f"{MODEL_NAME}:latest", QWEN_NAME, "llama3:8b")
    _answering(co / "install.ps1", {MOVE: "y", REMOVE_OLLAMA: ""})  # Enter: the person's Ollama stays
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert (out.index(MIGRATION_SAID) < out.index(CANNOT_UNDO) < out.index("asked:   " + MOVE)
            < out.index("asked:   " + REMOVE_OLLAMA) < out.index("No more questions."))
    pin = json.loads((ROOT / PIN).read_text("utf-8"))
    size = sum(f["bytes"] for f in pin["variants"]["cpu"]) / 1e9
    assert (f"It needs the translation program for this computer (llama.cpp {pin['tag']}, cpu, about "
            f"{size:.2f} GB) and the translation model PLaMo 3 Translate 2B (about 1.8 GB); what is not here "
            "yet is downloaded.") in out
    assert f"asked:   {MOVE} {__version__}? [y/N] = y" in out
    assert f"TASlation's own models are removed from Ollama ({MODEL_NAME}, {QWEN_NAME}); your other models stay." in out
    assert ("Its uninstaller (winget uninstall Ollama.Ollama) may also delete the models in Ollama's model folder."
            in out)
    # after the translation program and model, TASlation's two models go (the person's third stays)
    assert (tmp_path / "bin" / "ollama-args.txt").read_text().split("\n")[:2] == [f"rm {MODEL_NAME}", f"rm {QWEN_NAME}"]
    assert out.index("translation program already there") < out.index(f"ok: removed TASlation's model {MODEL_NAME}")
    record = json.loads((tmp_path / "state" / "translator_models.json").read_text("utf-8"))
    assert "installed" not in record and "licences" in record  # (the record's other tables stay)
    # 1.x's settings cleared while they still had its values, its start with Windows put back, the person's no kept
    assert _user_env_log(tmp_path) == ["OLLAMA_KV_CACHE_TYPE=", "LLAMA_ARG_CACHE_RAM=",
                                       "set the Run value OllamaServe=ollama app.exe"]
    assert "ok: cleared OLLAMA_KV_CACHE_TYPE=q8_0, which TASlation 1.x had set for Ollama" in out
    for marker in (".kv-cache-by-install", ".cache-ram-by-install", ".ollama-autostart-by-install"):
        assert not (co / marker).exists(), marker
    assert (co / ".ollama-kept-by-install").is_file()
    assert not (tmp_path / "bin" / "winget-args.txt").exists() and "TASlation is installed." in out


@needs_venv
def test_after_a_no_the_question_about_ollama_does_not_come_again(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _one_x(co, tmp_path, ".cache-ram-by-install", ".ollama-kept-by-install")
    env["FAKE_USER_LLAMA_ARG_CACHE_RAM"] = "1"  # changed since: the person's value
    _answering(co / "install.ps1", {MOVE: "y"})
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert MIGRATION_SAID in r.stdout and REMOVE_OLLAMA not in r.stdout
    assert _user_env_log(tmp_path) == [] and not (co / ".cache-ram-by-install").exists()
    assert (co / ".ollama-kept-by-install").is_file() and not (tmp_path / "bin" / "winget-args.txt").exists()


@needs_venv
@pytest.mark.parametrize("answer", ["y", None], ids=["a person's yes", "-Yes"])
def test_only_a_person_s_yes_uninstalls_an_ollama_that_was_there_before(tmp_path, answer):
    """A person's yes to the move and to the question about Ollama uninstalls it; -Yes answers neither: the run stops
    at the move with nothing changed, before the question about Ollama."""
    co = _fake_checkout(tmp_path)
    env = _one_x(co, tmp_path, ".cache-ram-by-install")
    if answer:
        _answering(co / "install.ps1", {MOVE: answer, REMOVE_OLLAMA: answer})
    r = _run(co / "install.ps1", *([] if answer else ["-Yes"]), env=env)
    winget = tmp_path / "bin" / "winget-args.txt"
    if answer:
        assert r.returncode == 0, r.stdout + r.stderr
        assert winget.read_text().split() == OLLAMA_UNINSTALL and "ok: Ollama uninstalled" in r.stdout
    else:
        assert r.returncode == DECLINED, r.stdout + r.stderr
        assert f"{MOVE} {__version__}? [y/N] n (-Yes does not answer this: only a person does)" in r.stdout
        assert _lines(r.stdout)[-2:] == [NOT_MOVED, ASKS_AGAIN] and REMOVE_OLLAMA not in r.stdout
        assert not winget.exists() and (co / ".cache-ram-by-install").is_file()
        assert not (tmp_path / "fake_modules" / "pip-calls.txt").exists() and _user_env_log(tmp_path) == []
    assert not (co / ".ollama-kept-by-install").exists()  # nobody said no


@needs_venv
def test_an_ollama_1x_installed_is_uninstalled_without_a_question_and_a_model_left_is_said(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _one_x(co, tmp_path, ".ollama-by-install", ".ollama-autostart-by-install")
    _stored(tmp_path, MODEL_NAME)  # (its server does not answer, and none started for the run answers either)
    _answering(co / "install.ps1", {MOVE: "y"})
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert REMOVE_OLLAMA not in out
    assert "Ollama was installed by TASlation's install for TASlation alone, and is uninstalled" in out
    assert "started ollama serve" in _user_env_log(tmp_path)  # (the sandbox's hidden server, which never answers)
    assert (f"TASlation's model {MODEL_NAME} could not be removed from Ollama: Ollama's server did not answer. To "
            f"remove it yourself: ollama rm {MODEL_NAME}") in out
    assert (tmp_path / "bin" / "winget-args.txt").read_text().split() == OLLAMA_UNINSTALL
    assert not (co / ".ollama-by-install").exists() and not (co / ".ollama-autostart-by-install").exists()
    assert "1 warning(s):" in out and "TASlation is installed." in out  # (a model left in Ollama is no stop)


@needs_venv
def test_without_anything_of_1x_ollama_is_not_mentioned(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _whole_install(co, tmp_path)  # (an Ollama with the person's own models)
    _translation_there(co)
    _stored(tmp_path, "llama3:8b", QWEN_NAME)  # (Qwen without 1.x's record: the person's)
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Ollama" not in r.stdout and not (tmp_path / "bin" / "ollama-args.txt").exists()


def test_a_dry_run_plans_the_move_and_changes_nothing(tmp_path):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")  # (its python does not run: a dry run plans a new one)
    _translation_there(co)
    for marker, value in ((".kv-cache-by-install", "q8_0"), (".ollama-by-install", "about")):
        (co / marker).write_text(value + "\n")
    _stored(tmp_path, MODEL_NAME)
    env = _tools(tmp_path, ollama=True, gpu=None)
    env["FAKE_USER_OLLAMA_KV_CACHE_TYPE"] = "q8_0"
    before = sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*"))
    r = _run(co / "install.ps1", "-DryRun", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert f"{MOVE} {__version__}? [y/N] (dry run: would ask; counted as y)" in out and CANNOT_UNDO in out
    assert f"would: ollama rm {MODEL_NAME}" in out
    assert f"would: clear OLLAMA_KV_CACHE_TYPE=q8_0 for this user, and delete {co / '.kv-cache-by-install'}" in out
    assert "would: winget " + " ".join(OLLAMA_UNINSTALL) in out
    assert sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*")) == before and _user_env_log(tmp_path) == []


def test_the_markers_are_kept_by_an_update_and_ignored_by_git():
    update = (ROOT / "update.ps1").read_text(encoding="ascii")
    ignored = (ROOT / ".gitignore").read_text(encoding="ascii").splitlines()
    for marker in (".kv-cache-by-install", ".cache-ram-by-install", ".ollama-by-install",
                   ".ollama-autostart-by-install", ".ollama-kept-by-install"):
        assert f"'{marker}'" in update and marker in ignored
    for folder in ("engine", ".engine-download", ".engine-new", ".engine-old"):
        assert f"'{folder}'" in update and f"/{folder}/" in ignored
    # what install.ps1 never deletes when it puts the files of 1.x back is what update.ps1 never copies
    install = (ROOT / "install.ps1").read_text(encoding="ascii")
    assert (_list_constant(install, "UpdateKeptNames").replace("$UpdateKeptNames", "$KeptNames")
            == _list_constant(update, "KeptNames"))


def test_the_installer_never_deletes_ollama_s_model_folder_nor_starts_ollama_s_app():
    text = (ROOT / "install.ps1").read_text(encoding="ascii")
    for line in text.splitlines():
        if "Remove-Item" in line:
            assert "OllamaStore" not in line and ".ollama" not in line, line
    assert "'ollama app.exe'" in text and "Start-Process -FilePath $app" not in text
    assert ("$OllamaUninstallArgs = @('uninstall', '--id', 'Ollama.Ollama', '--exact', '--accept-source-agreements')"
            in text)


def _set_version(co: Path, version: str) -> None:
    project = co / "pyproject.toml"
    text = project.read_text("utf-8")
    assert text.count(f'version = "{__version__}"') == 1
    project.write_text(text.replace(f'version = "{__version__}"', f'version = "{version}"'), "utf-8")


def _snapshot(folder: Path) -> dict[str, bytes]:
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()}


def _updated_by(co: Path, kept: str = "1.0.1", to: str = "2.0.0") -> dict[str, bytes]:
    """The checkout as an update from *kept* leaves it before it runs this install.ps1 - the update.ps1 of 1.0.1 (its
    Save-Previous, which this version's keeps as it was): this version, *to* in pyproject.toml, copied over the files of
    *kept*, which are in .previous\\files, with the note of the version kept, the version coming and the files that
    update added (engine-pin.json and a folder of its own); a program file of *kept* this version lacks is gone, kept
    there too. Returns the folder as it was before that update, byte for byte."""
    _set_version(co, to)
    (co / "taslation" / "server").mkdir()
    (co / "taslation" / "server" / "start.py").write_text("new in this version\n")
    old = {"install.ps1": b"the old install.ps1\r\n", "install.cmd": b"@echo the old install.cmd\r\n",
           "pyproject.toml": (ROOT / "pyproject.toml").read_bytes().replace(
               f'version = "{__version__}"'.encode(), f'version = "{kept}"'.encode()),
           "taslation/config.py": b"# the old config\n", "taslation/ollama_start.py": b"# only in the old version\n"}
    added = ("engine-pin.json", "taslation/server/start.py")
    before = _snapshot(co)
    for rel in added:
        del before[rel]
    before.update(old)
    for rel, data in old.items():
        (co / ".previous" / "files" / rel).parent.mkdir(parents=True, exist_ok=True)
        (co / ".previous" / "files" / rel).write_bytes(data)
    (co / ".previous" / "previous-version.txt").write_text("\n".join(
        [f"TASlation {kept}, files dated 2026-11-23, kept on 2026-12-02 10:00 before the update to {to}.",
         "update.cmd -Back puts these files back and deletes the files that update added.",
         f"version: {kept}", "kept: 2026-12-02 10:00", f"to: {to}"]
        + [f"added: {rel.replace('/', chr(92))}" for rel in added]) + "\n", "utf-8-sig")
    return before


@needs_venv
@pytest.mark.parametrize("way", ["Enter", "-Yes", "no console"])
def test_the_install_of_an_update_from_1x_asks_first_and_a_no_puts_1x_back_byte_for_byte(tmp_path, way):
    """TASlation 1.x's update copies this version over its own files (kept in .previous) and runs this install.ps1,
    which asks before anything is changed (default no; -Yes and a run without a console are a no). A no puts the files
    of 1.x back and deletes what the update added: the folder is byte for byte as 1.x had it (its earlier .previous
    aside, which that update replaced), with nothing installed, removed from Ollama or set, the shortcut left as it is,
    and the last lines say how to update later."""
    co = _fake_checkout(tmp_path)
    env = _one_x(co, tmp_path, ".kv-cache-by-install", record=(QWEN_NAME,), engine=False)
    env.update(TASLATION_UPDATING="1", FAKE_USER_OLLAMA_KV_CACHE_TYPE="q8_0")
    shortcut = tmp_path / "start menu" / "TASlation.lnk"
    shortcut.write_bytes(b"1.x's shortcut")
    if way == "Enter":
        _answering(co / "install.ps1", {MOVE: ""})
    before = _updated_by(co)
    r = _run(co / "install.ps1", *(["-Yes"] if way == "-Yes" else []), env=env)
    assert r.returncode == DECLINED, r.stdout + r.stderr
    out = r.stdout
    said = {"Enter": f"asked:   {MOVE} 2.0.0? [y/N] = ",
            "-Yes": f"{MOVE} 2.0.0? [y/N] n (-Yes does not answer this: only a person does)",
            "no console": f"{MOVE} 2.0.0? [y/N] n (no console to ask)"}[way]
    assert out.index(MIGRATION_SAID) < out.index(CANNOT_UNDO) < out.index(said)
    assert _lines(out)[-3:] == [NOT_MOVED, PUT_BACK, UPDATE_LATER]
    assert _snapshot(co) == before and not (co / ".previous").exists() and not (co / "taslation" / "server").exists()
    assert shortcut.read_bytes() == b"1.x's shortcut" and _user_env_log(tmp_path) == []
    for made in ("fake_modules/pip-calls.txt", "checkout/setup-args.txt", "bin/winget-args.txt", "bin/ollama-args.txt"):
        assert not (tmp_path / made).exists(), made
    assert "[2/7]" not in out and "-Back" not in out


@needs_venv
def test_any_stop_before_anything_is_changed_in_an_update_from_1x_puts_1x_back(tmp_path):
    """Not only the question about the move: a no to PLaMo's licence (its model is not there yet), asked before it,
    puts the files of 1.x back the same way."""
    co = _fake_checkout(tmp_path)
    env = _one_x(co, tmp_path, ".kv-cache-by-install", engine=False)
    (co / "models" / "translators").rename(tmp_path / "moved translators")  # (the model is not there)
    env["TASLATION_UPDATING"] = "1"
    before = _updated_by(co)
    r = _run(co / "install.ps1", env=env)  # (no console: the licence is not agreed to)
    assert r.returncode == DECLINED, r.stdout + r.stderr
    assert _lines(r.stdout)[-3:] == [NO_PLAMO, PUT_BACK, UPDATE_LATER] and MOVE not in r.stdout
    assert _snapshot(co) == before and not (co / ".previous").exists()


@needs_venv
@pytest.mark.parametrize("kept, asked", [("1.0.1", True), ("0.9.4", True), ("2.0.0", False)])
def test_only_an_update_from_below_2_0_0_is_asked_about(tmp_path, kept, asked):
    """The install of an update between versions of 2.x asks nothing about 1.x and keeps the earlier version for -Back;
    one from below 2.0.0 asks, also with nothing of 1.x found in Ollama or among the markers."""
    co = _fake_checkout(tmp_path)
    env = _whole_install(co, tmp_path)
    _translation_there(co)
    env["TASLATION_UPDATING"] = "1"
    before = _updated_by(co, kept=kept, to="2.1.0")
    r = _run(co / "install.ps1", env=env)  # (no console)
    assert (MOVE in r.stdout) == asked and (CANNOT_UNDO in r.stdout) == asked, r.stdout
    if asked:
        assert r.returncode == DECLINED and f"{MOVE} 2.1.0? [y/N] n (no console to ask)" in r.stdout
        assert _snapshot(co) == before
    else:
        assert r.returncode == 0, r.stdout + r.stderr
        assert "version: 2.0.0" in (co / ".previous" / "previous-version.txt").read_text("utf-8-sig")
        assert "TASlation is installed." in r.stdout


@needs_venv
@pytest.mark.parametrize("ending", ["moved", "a download failed"])
def test_after_a_yes_1x_is_moved_and_its_files_kept_go_or_a_later_stop_says_they_do_not_go_back(tmp_path, ending):
    """After a person's yes the run changes things: once the move is made the files of 1.x kept in .previous are
    deleted (no version from 2.0.0 on goes back to them); a stop after the yes (a download that failed three times)
    leaves this version's files and says that update.cmd -Back does not put 1.x back."""
    co = _fake_checkout(tmp_path)
    env = _one_x(co, tmp_path, ".kv-cache-by-install", engine=False)
    env.update(TASLATION_UPDATING="1", FAKE_USER_OLLAMA_KV_CACHE_TYPE="q8_0")
    _answering(co / "install.ps1", {MOVE: "y", REMOVE_OLLAMA: ""})
    _updated_by(co)
    if ending != "moved":
        _fail(tmp_path, "engine", 3)
    r = _run(co / "install.ps1", env=env)
    out = r.stdout
    if ending == "moved":
        assert r.returncode == 0, out + r.stderr
        assert ("ok: deleted the files of TASlation 1.0.1 kept in .previous: a TASlation updated to 2.0.0 does not go "
                "back to 1.x") in out
        assert not (co / ".previous").exists() and "OLLAMA_KV_CACHE_TYPE=" in _user_env_log(tmp_path)
        assert out.index("ok: cleared OLLAMA_KV_CACHE_TYPE") < out.index("ok: deleted the files of TASlation 1.0.1")
    else:
        assert r.returncode == 1, out + r.stderr
        assert ("The update is not finished: the new version's files are already copied over those of "
                "TASlation 1.0.1, which update.cmd -Back does not put back (2.0.0 and later never go back to "
                "1.x).") in _lines(out)
        assert (co / ".previous" / "previous-version.txt").is_file() and (co / "engine-pin.json").is_file()
        assert PUT_BACK not in out and _user_env_log(tmp_path) == [] and (co / ".kv-cache-by-install").is_file()


# ---- the translation program


def _engine_record(state: Path, exe: Path, users: list[tuple[int, int]], pid: int = 4242, started: int = 1234) -> None:
    """The record of a server TASlation started (taslation/llama_server.py), as a run that ended badly leaves it."""
    state.mkdir(parents=True, exist_ok=True)
    (state / "engine-started.json").write_text(json.dumps({"what": "test", "servers": [
        {"pid": pid, "exe": str(exe), "started": started, "url": "http://127.0.0.1:8100", "users": [
            {"pid": p, "started": s, "engine": "e"} for p, s in users]}]}), "utf-8")


def _processes(tmp: Path, *lines: tuple[int, Path | str, int]) -> None:
    (tmp / "processes.txt").write_text("".join(f"{p}\t{exe}\t{s}\n" for p, exe, s in lines), "utf-8")


NVIDIA_CHOSEN = ("This computer has a GPU of NVIDIA (Fake GPU), so the translation program comes in its Vulkan "
                 "build.")
CPU_CHOSEN = "This computer has no GPU the translation program can use, so it comes in its CPU build."


@pytest.mark.parametrize("gpu, adapters, variant, said", [
    (None, (), "cpu", CPU_CHOSEN),
    (None, (BASIC,), "cpu", CPU_CHOSEN),
    (GPU, (), "vulkan", NVIDIA_CHOSEN),
    (GPU, (INTEL, NVIDIA), "vulkan", NVIDIA_CHOSEN),
    (None, (AMD,), "vulkan",
     "This computer has a GPU of AMD (AMD Radeon RX 7600), so the translation program comes in its Vulkan build."),
], ids=["no GPU", "Windows' basic display adapter alone", "an NVIDIA GPU", "an NVIDIA GPU beside Intel's",
        "an AMD GPU"])
def test_the_translation_program_comes_in_the_build_for_this_computer(tmp_path, gpu, adapters, variant, said):
    """The Vulkan build with an NVIDIA GPU (whatever its driver: doctor says when it cannot use the GPU; also beside an
    integrated GPU of another maker) and with another maker's GPU, else the CPU build, said in one line
    with why, with its download's size from engine-pin.json, in the disk step's list too."""
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")  # (its python does not run: a dry run plans a new one)
    _model_there(co)
    _adapters(tmp_path, *adapters)
    r = _run(co / "install.ps1", "-DryRun", env=_tools(tmp_path, gpu=gpu))
    assert r.returncode == 0, r.stdout + r.stderr
    assert said in _lines(r.stdout) and r.stdout.count("so the translation program comes in its") + r.stdout.count(
        "so it comes in its CPU build") == 1
    pin = json.loads((ROOT / PIN).read_text("utf-8"))
    size = sum(f["bytes"] for f in pin["variants"][variant]) / 1e9
    assert (f"The translation program (llama.cpp's server, MIT licence) is downloaded from llama.cpp's releases on "
            f"GitHub: llama.cpp {pin['tag']}, {variant}, about {size:.2f} GB.") in r.stdout
    assert f"GB  translation program (llama.cpp {pin['tag']}, {variant}) (to download)" in r.stdout
    build = " --engine-build vulkan" if variant == "vulkan" else ""  # (TASlation's ggml-vulkan.dll, gpus "all")
    assert re.search(rf"would: python -u \S*setup_models\.py --engine {variant} --brief --keep-partial{build}\n",
                     r.stdout)


@needs_venv
@pytest.mark.parametrize("disk", [2_000_000_000, None], ids=["the pin's figure", "a pin without it"])
def test_the_translation_program_takes_the_pin_s_figure_and_needs_its_downloads_beside_it(tmp_path, disk):
    """What the build takes on disk is engine-pin.json's disk_bytes (else 3 times its downloads), in the list of what
    TASlation takes; the room needed while it is installed is that and its downloads (all else is there here)."""
    co = _fake_checkout(tmp_path)
    env = _whole_install(co, tmp_path)  # (no GPU: the CPU build)
    _model_there(co)
    pin = json.loads((co / PIN).read_text("utf-8"))
    if disk is None:
        del pin["disk_bytes"]
    else:
        pin["disk_bytes"]["cpu"] = disk
    (co / PIN).write_text(json.dumps(pin), "utf-8")
    r = _run(co / "install.ps1", "-DryRun", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    downloads = sum(f["bytes"] for f in pin["variants"]["cpu"]) / 1e9
    unpacked = disk / 1e9 if disk else downloads * 3.0
    assert f"{unpacked:4.1f} GB  translation program (llama.cpp {pin['tag']}, cpu) (to download)" in r.stdout
    needed = [float(n) for n in re.findall(r"ok: \S+ about ([0-9.]+) GB needed", r.stdout)]
    assert needed == [round(downloads + unpacked, 1)], r.stdout


@needs_venv
@pytest.mark.parametrize("stamp, replaced", [(("vulkan", None), False), (("cpu", "b1"), True), (("cuda", None), True)],
                         ids=["the release named, in the Vulkan build", "an older release",
                              "the release named, in the CUDA build this version no longer installs"])
def test_a_translation_program_there_is_kept_or_replaced_by_the_release_named(tmp_path, stamp, replaced):
    co = _fake_checkout(tmp_path)
    env = _whole_install(co, tmp_path)
    _model_there(co)
    _engine_there(co, stamp[0], stamp[1])
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    args = (co / "setup-args.txt").read_text()
    assert ("--engine cpu" in args) == replaced
    assert ("The translation program is replaced by the one this version names" in r.stdout) == replaced
    assert ("ok: translation program already there (llama.cpp" in r.stdout) == (not replaced)


@needs_venv
@pytest.mark.parametrize("kept", [True, False], ids=["an update that kept the earlier version", "a plain run"])
def test_the_run_after_an_update_keeps_the_translation_program_it_replaces_for_the_way_back(tmp_path, kept):
    co = _fake_checkout(tmp_path)
    env = _whole_install(co, tmp_path)
    _model_there(co)
    _engine_there(co, "cpu", "b1")
    if kept:
        (co / ".previous").mkdir()
        (co / ".previous" / "previous-version.txt").write_text("version: 1.0.1\n")
    env["TASLATION_UPDATING"] = "1"
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    engine = [a for a in (co / "setup-args.txt").read_text().splitlines() if "--engine" in a][0]
    assert engine.endswith("--engine-keep " + str(co / ".previous" / "engine")) == kept, engine


@needs_venv
@pytest.mark.parametrize("users", [[], [(77, 5)]], ids=["left running", "used by a TASlation"])
def test_a_translation_program_left_running_is_stopped_before_it_is_replaced(tmp_path, users):
    co = _fake_checkout(tmp_path)
    env = _whole_install(co, tmp_path)
    _model_there(co)
    exe = _engine_there(co, "cpu", "b1") / "llama-server.exe"
    state = tmp_path / "state"
    _engine_record(state, exe, users)
    _processes(tmp_path, (4242, exe, 1234), *[(p, "C:\\x\\pythonw.exe", s) for p, s in users])
    env["TASLATION_STATE_DIR"] = str(state)
    r = _run(co / "install.ps1", env=env)
    if users:
        assert r.returncode == 1
        assert f"the translation program in {co / 'engine'} is running (TASlation uses it)" in r.stdout
        assert "ended process" not in "".join(_user_env_log(tmp_path)) and "[2/7]" not in r.stdout
    else:
        assert r.returncode == 0, r.stdout + r.stderr
        assert "ended process 4242" in _user_env_log(tmp_path) and not (state / "engine-started.json").exists()
        assert "  as the process started at 1234" in _user_env_log(tmp_path)  # (the record's start, checked again)
        assert "--engine cpu" in (co / "setup-args.txt").read_text()


def test_the_pin_names_the_files_of_every_build_and_nothing_else_names_the_release():
    pin = json.loads((ROOT / PIN).read_text("utf-8"))
    tag = pin["tag"]
    assert set(pin["variants"]) == {"cpu", "vulkan"} and pin["base_url"].endswith(f"/download/{tag}/")
    for name in ("install.ps1", "update.ps1", "uninstall.ps1"):
        assert tag not in (ROOT / name).read_text(encoding="ascii"), name
    assert "$EnginePin = Join-Path $Root 'engine-pin.json'" in (ROOT / "install.ps1").read_text(encoding="ascii")


# the computers the variant is chosen for: (nvidia-smi's GPU or None, Windows' display adapters) -> variant, maker, GPU
VARIANT_CASES = {
    "no adapter": (None, [], ("cpu", "", "")),
    "Windows' basic display adapter alone": (None, [BASIC], ("cpu", "", "")),
    "Windows' basic render driver": (None, [_adapter("Microsoft Basic Render Driver", "(Standard display types)",
                                                     "ROOT\\BasicRender\\0000")], ("cpu", "", "")),
    "an AMD card": (None, [AMD], ("vulkan", "AMD", "AMD Radeon RX 7600")),
    "Intel's integrated GPU": (None, [INTEL], ("vulkan", "Intel", "Intel(R) UHD Graphics 770")),
    "Intel's integrated GPU beside an AMD card": (None, [INTEL, AMD], ("vulkan", "AMD", "AMD Radeon RX 7600")),
    "an NVIDIA GPU beside Intel's": ("NVIDIA GeForce RTX 4060", [INTEL, NVIDIA], ("vulkan", "NVIDIA",
                                                                                    "NVIDIA GeForce RTX 4060")),
    "an NVIDIA adapter nvidia-smi does not answer for": (None, [NVIDIA], ("cpu", "", "")),
    "virtual machines' adapters": (None, [
        _adapter("Microsoft Hyper-V Video", "Microsoft Corporation", "VMBUS\\{da0a7802-e377-4aac-8e77-0558eb1073f8}"),
        _adapter("Microsoft Hyper-V S3 Cap", "Microsoft Corporation", "PCI\\VEN_5333&DEV_8811&SUBSYS_00000000"),
        _adapter("VMware SVGA 3D", "VMware, Inc.", "PCI\\VEN_15AD&DEV_0405&SUBSYS_040515AD&REV_00\\3&1"),
        _adapter("VirtualBox Graphics Adapter (WDDM)", "Oracle Corporation", "PCI\\VEN_80EE&DEV_BEEF&SUBSYS_0"),
        _adapter("Red Hat QXL controller", "Red Hat, Inc.", "PCI\\VEN_1B36&DEV_0100&SUBSYS_11001AF4&REV_05\\3&1"),
        _adapter("Red Hat VirtIO GPU DOD controller", "Red Hat, Inc.", "PCI\\VEN_1AF4&DEV_1050&SUBSYS_11001AF4"),
    ], ("cpu", "", "")),
    "remote, virtual and USB displays": (None, [
        _adapter("Microsoft Remote Display Adapter", "Microsoft", "SWD\\REMOTEDISPLAYENUM\\RDPIDD_INDIRECTDISPLAY&1"),
        _adapter("Virtual Display Adapter", "Some Vendor, Inc.", "ROOT\\DISPLAY\\0000"),
        _adapter("USB Display Device", "Some Vendor, Inc.", "USB\\VID_17E9&PID_6000&MI_00\\7&1"),
    ], ("cpu", "", "")),
    "an AMD card whose device does not work": (None, [{**AMD, "Problem": 43}], ("cpu", "", "")),
    "an AMD card, nothing said of its state": (None, [{**AMD, "Problem": None}],
                                               ("vulkan", "AMD", "AMD Radeon RX 7600")),
    "another maker's GPU": (None, [_adapter("MTT S80", "Moore Threads", "PCI\\VEN_1ED5&DEV_0300&SUBSYS_0")],
                            ("vulkan", "Moore Threads", "MTT S80")),
    "a device id in lower case": (None, [{**AMD, "DeviceId": AMD["DeviceId"].lower()}],
                                  ("vulkan", "AMD", "AMD Radeon RX 7600")),
}


def test_the_build_of_the_translation_program_follows_the_gpu_windows_and_nvidia_smi_find(tmp_path):
    """install.ps1's rule (Get-VulkanGpu, Select-EngineVariant), on made-up computers: the Vulkan build where
    nvidia-smi answers, also beside another GPU (no CUDA build since 2.13.0), and for a GPU of another maker on the PCI bus with its maker's own
    driver, working - a card before Intel's integrated GPU; else the CPU build: Windows' basic display adapter, an
    NVIDIA adapter nvidia-smi does not answer for, a virtual machine's adapter, a remote, virtual or USB display."""
    text = (ROOT / "install.ps1").read_text(encoding="ascii")
    constants = "".join(line + "; " for line in text.splitlines() if line.startswith(("$NotVulkanVendors =",
                                                                                     "$GpuMakers =")))
    assert constants.count("=") >= 2
    command = _functions("Get-VulkanGpu", "Select-EngineVariant") + constants
    for n, (name, (nvidia, adapters, _)) in enumerate(VARIANT_CASES.items()):
        (tmp_path / f"case-{n}.json").write_text(json.dumps(adapters), "utf-8")
        gpu = "$null" if nvidia is None else f"([pscustomobject]@{{ Name = '{nvidia}' }})"
        command += (f"$a = Get-Content -LiteralPath '{tmp_path / f'case-{n}.json'}' -Raw | ConvertFrom-Json; "
                    f"$c = Select-EngineVariant {gpu} (Get-VulkanGpu @($a)); "
                    f"Write-Output ('{n}|' + $c.Variant + '|' + $c.Maker + '|' + $c.Gpu); ")
    r = _ps(RUN_SHELL, command)
    assert r.returncode == 0, r.stderr
    got = {int(line.split("|")[0]): tuple(line.split("|")[1:]) for line in r.stdout.splitlines() if "|" in line}
    for n, (name, (_, _, want)) in enumerate(VARIANT_CASES.items()):
        assert got.get(n) == want, name


def test_a_gpu_build_there_serves_where_the_cpu_build_is_wanted_and_never_for_the_other_gpu(tmp_path):
    """install.ps1's Get-EngineState and setup_models.py's engine_serves keep one rule: the build wanted, or a GPU build
    (one the pin names) where the CPU build is wanted - it runs on the processor too -, never one GPU build for
    another, nor a build the pin does not name: since 2.13.0 Windows' CUDA build, which is replaced wherever it is."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("setup_models_rule", ROOT / "setup_models.py")
    setup_models = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(setup_models)
    tag = _pin_tag()
    pin = json.loads((ROOT / PIN).read_text("utf-8"))
    builds = ("cpu", "cuda", "vulkan", "metal")
    command = _functions("Get-EngineState", "Get-EngineFiles", "Get-JsonField") + (
        f"$Pin = Get-Content -LiteralPath '{ROOT / PIN}' -Raw -Encoding UTF8 | ConvertFrom-Json; "
        "$EngineExe = 'llama-server.exe'; $EngineStamp = 'engine-installed.json'; ")
    for there in builds:
        engine = tmp_path / there / "engine"
        engine.mkdir(parents=True)
        (engine / "llama-server.exe").write_bytes(b"MZ")
        (engine / "engine-installed.json").write_text(json.dumps({"tag": tag, "variant": there}), "utf-8")
        for wanted in builds[:3]:
            command += (f"$EngineDir = '{engine}'; "
                        f"Write-Output ('{there}|{wanted}|' + (Get-EngineState $Pin '{wanted}').Current); ")
    r = _ps(RUN_SHELL, command)
    assert r.returncode == 0, r.stderr
    got = {tuple(line.split("|")[:2]): line.split("|")[2] == "True" for line in r.stdout.splitlines() if "|" in line}
    want = {("cpu", "cpu"): True, ("vulkan", "cpu"): True, ("vulkan", "vulkan"): True,
            ("cuda", "cuda"): True}  # (the same build; nothing wants the CUDA build on Windows since 2.13.0)
    for there in builds:
        for wanted in builds[:3]:
            expected = want.get((there, wanted), False)
            assert got[(there, wanted)] == expected, (there, wanted)
            assert setup_models.engine_serves(there, wanted, pin["variants"]) == expected, (there, wanted)


# ---- what the uninstall does of the translation program and of what 1.x left


def _uninstall(co: Path, tmp: Path, state: Path | None = None, *switches: str) -> subprocess.CompletedProcess:
    env = _hide_ollama(_env(tmp, TASLATION_STATE_DIR=str(state or tmp / "no data here")), tmp)
    if not switches:
        _answering(co / "uninstall.ps1", {REMOVE: "y", "This cannot be undone": ""})
    r = _run(co / "uninstall.ps1", *switches, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    return r


@pytest.mark.parametrize("case", ["left running", "used by a TASlation", "another process now", "ended long ago"])
def test_uninstall_stops_the_translation_program_taslation_left_running_and_nothing_else(tmp_path, case):
    co = _fake_checkout(tmp_path)
    exe = _engine_there(co) / "llama-server.exe"
    state = tmp_path / "state"
    users = [(77, 5)] if case == "used by a TASlation" else []
    _engine_record(state, exe, users)
    running = {"left running": [(4242, exe, 1234)],
               "used by a TASlation": [(4242, exe, 1234), (77, "C:\\x\\py.exe", 5)],
               "another process now": [(4242, exe, 999)], "ended long ago": []}[case]
    _processes(tmp_path, *running)
    r = _uninstall(co, tmp_path, state)
    stopped = "ended process 4242" in _user_env_log(tmp_path)
    assert stopped == (case == "left running")
    assert (state / "engine-started.json").exists() == (case == "used by a TASlation")
    if case == "used by a TASlation":
        assert "is left running: a TASlation that uses it still runs" in r.stdout
    if stopped:
        assert "  as the process started at 1234" in _user_env_log(tmp_path)  # (the record's start, checked again)
        assert r.stdout.index("stopped the translation program TASlation had started") < r.stdout.index(
            "deleted the translation program")


def test_uninstall_dry_run_says_it_would_stop_the_translation_program_left_running(tmp_path):
    co = _fake_checkout(tmp_path)
    exe = _engine_there(co) / "llama-server.exe"
    state = tmp_path / "state"
    _engine_record(state, exe, [])
    _processes(tmp_path, (4242, exe, 1234))
    r = _uninstall(co, tmp_path, state, "-DryRun")
    assert "would: stop the translation program TASlation started and left running (process 4242)" in r.stdout
    assert _user_env_log(tmp_path) == [] and (state / "engine-started.json").exists() and (co / "engine").is_dir()


# ---- how a run ends a process: held by its handle, with only the processes proven its own (as llama_server.py does)
STOPPING = ("Stop-ProcessTree", "Open-HeldProcess", "Get-ProvenChildren", "Stop-HeldProcess")
SERVER_START = 133_000_000_000_000_000  # (a FILETIME: in 2022)
SECOND = 10_000_000  # (in a FILETIME's 100 ns)
AFTER_THE_LIST = 200_000_000_000_000_000  # (in 2234: a process started after any list a test takes)


def _function_text(script: str, name: str) -> str:
    text = (ROOT / script).read_text("ascii")
    start = text.index(f"\nfunction {name}(") + 1
    return text[start:text.index("\n}\n", start) + 3]


def _stop_tree(script: str, opens: dict[int, int], listed: list[tuple[int, int]] = (),
               later: list[tuple[int, int]] = (), *, started: int = SERVER_START, windows_list: bool = True,
               server: int = 100) -> tuple[list[int], int]:
    """Stop-ProcessTree as *script* has it, on made-up processes: *opens* is what each number opens now ({pid: its
    start}; a number not there opens nothing), *listed* Windows' list of processes (pid, its parent's pid) - *later*
    added to it from its second look on; none at all without *windows_list* -, *server* asked to end as the process
    that started at *started*. The numbers ended, in order, and how often the list was taken."""
    opens_lines = "".join(f"$global:Opens[[long]{pid}] = [long]{start}; " for pid, start in opens.items())
    first = ", ".join(f"'{pid} {parent}'" for pid, parent in listed)
    second = ", ".join(f"'{pid} {parent}'" for pid, parent in later)
    command = (
        _functions("Stop-ProcessTree", "Get-ProvenChildren", "Stop-HeldProcess", script=script)
        + "$global:Ended = New-Object 'System.Collections.Generic.List[long]'; "
        "$global:Gone = New-Object 'System.Collections.Generic.HashSet[long]'; "
        "$global:Opens = @{}; $global:Lists = 0; "
        + opens_lines
        + f"$global:First = @({first}); $global:Later = @({second}); $global:Listed = ${str(windows_list).lower()}; "
        "function New-FakeProcess([long]$Id, [long]$Started) { "
        "  $p = [pscustomobject]@{ Id = $Id; StartTime = [DateTime]::FromFileTimeUtc($Started) }; "
        "  $p | Add-Member -MemberType ScriptProperty -Name HasExited -Value { $global:Gone.Contains([long]$this.Id) }; "
        "  $p | Add-Member -MemberType ScriptMethod -Name Kill -Value { "
        "    $global:Ended.Add([long]$this.Id); $null = $global:Gone.Add([long]$this.Id) }; "
        "  $p | Add-Member -MemberType ScriptMethod -Name Dispose -Value { }; "
        "  $p | Add-Member -MemberType ScriptMethod -Name WaitForExit -Value { param($ms) $true }; "
        "  $p }; "
        "function Open-HeldProcess([long]$Id) { "
        "  if ($global:Gone.Contains($Id) -or -not $global:Opens.ContainsKey($Id)) { return $null }; "
        "  [pscustomobject]@{ Process = (New-FakeProcess $Id $global:Opens[$Id]); Started = [long]$global:Opens[$Id] } }; "
        "function Get-CimInstance { $global:Lists++; if (-not $global:Listed) { throw 'no list' }; "
        "  $entries = @($global:First); if ($global:Lists -gt 1) { $entries += @($global:Later) }; "
        "  foreach ($e in $entries) { $a = $e -split ' '; "
        "    [pscustomobject]@{ ProcessId = [uint32]$a[0]; ParentProcessId = [uint32]$a[1] } } }; "
        f"Stop-ProcessTree ([pscustomobject]@{{ Id = {server} }}) {started}; "
        "'ended: ' + ($global:Ended -join ' '); 'lists: ' + $global:Lists"
    )
    r = _ps(RUN_SHELL, command)
    assert r.returncode == 0 and not r.stderr.strip(), r.stdout + r.stderr
    said = dict(line.split(": ", 1) for line in r.stdout.splitlines() if ": " in line)
    return [int(n) for n in said["ended"].split()], int(said["lists"])


@pytest.mark.parametrize("script", SCRIPTS)
def test_a_process_is_ended_with_the_processes_proven_its_own_and_no_other(script):
    """Its children and theirs, each started after its parent and before the list was taken; never a process whose
    parent ended long ago and named the number the server has now (it started before the server), nor one Windows
    gave a listed child's number since (it started after the list), nor what they started."""
    opens = {100: SERVER_START, 101: SERVER_START + SECOND, 102: SERVER_START + 2 * SECOND,
             201: SERVER_START - 3600 * SECOND, 202: AFTER_THE_LIST, 203: SERVER_START + 5 * SECOND,
             300: SERVER_START + SECOND}
    listed = [(101, 100), (201, 100), (202, 100), (102, 101), (203, 201), (300, 4), (100, 8)]
    ended, lists = _stop_tree(script, opens, listed)
    assert ended == [101, 102, 100] and lists == 2  # (the children first, then the server; one more look after it)


@pytest.mark.parametrize("script", SCRIPTS)
def test_a_number_that_names_another_process_now_ends_nothing(script):
    ended, lists = _stop_tree(script, {100: SERVER_START + 5 * SECOND, 101: SERVER_START + 6 * SECOND}, [(101, 100)])
    assert ended == [] and lists == 0  # (not even listed: nothing of it is the server's)
    assert _stop_tree(script, {}, [(101, 100)]) == ([], 0)  # (it has ended)
    assert _stop_tree(script, {100: SERVER_START}, [(101, 100)], started=0) == ([], 0)  # (no start to check)


@pytest.mark.parametrize("script", SCRIPTS)
def test_without_windows_list_of_processes_the_process_alone_is_ended(script):
    ended, lists = _stop_tree(script, {100: SERVER_START, 101: SERVER_START + SECOND}, [(101, 100)],
                              windows_list=False)
    assert ended == [100] and lists == 2


@pytest.mark.parametrize("script", SCRIPTS)
def test_a_child_started_while_the_process_was_ended_is_found_by_one_more_look(script):
    ended, _lists = _stop_tree(script, {100: SERVER_START, 104: SERVER_START + 3 * SECOND}, [], [(104, 100)])
    assert ended == [100, 104]


@pytest.mark.parametrize("script", SCRIPTS)
def test_a_held_process_is_ended_only_with_the_start_it_had(script):
    command = (
        _functions("Stop-HeldProcess", script=script)
        + "$global:Ended = @(); "
        "function New-FakeProcess([long]$Id, [long]$Started, [bool]$Exited) { "
        "  $p = [pscustomobject]@{ Id = $Id; HasExited = $Exited; StartTime = [DateTime]::FromFileTimeUtc($Started) }; "
        "  $p | Add-Member -MemberType ScriptMethod -Name Kill -Value { $global:Ended += $this.Id }; $p }; "
        f"Stop-HeldProcess (New-FakeProcess 1 {SERVER_START} $false) {SERVER_START}; "
        f"Stop-HeldProcess (New-FakeProcess 2 {SERVER_START + SECOND} $false) {SERVER_START}; "
        f"Stop-HeldProcess (New-FakeProcess 3 {SERVER_START} $true) {SERVER_START}; "
        "'ended: ' + ($global:Ended -join ' ')"
    )
    r = _ps(RUN_SHELL, command)
    assert r.returncode == 0 and r.stdout.strip() == "ended: 1", r.stdout + r.stderr


@pytest.mark.parametrize("shell", SHELLS)
def test_a_process_is_held_by_its_number_with_the_start_windows_gives(shell):
    command = (
        _functions("Open-HeldProcess")
        + "$h = Open-HeldProcess $PID; $me = Get-Process -Id $PID; "
        "'same: ' + ($h.Process.Id -eq $PID -and $h.Started -eq $me.StartTime.ToFileTimeUtc()); "
        "'none: ' + ($null -eq (Open-HeldProcess 0) -and $null -eq (Open-HeldProcess -5))"
    )
    r = _ps(shell, command)
    assert r.returncode == 0 and r.stdout.split() == ["same:", "True", "none:", "True"], r.stdout + r.stderr


def _process_gone(pid: int, started: int) -> bool:
    info = llama_server.process_info(pid)
    return info is None or info.started != started


@pytest.mark.parametrize("shell", SHELLS)
def test_a_process_tree_this_test_started_is_ended_and_nothing_beside_it(shell, tmp_path):
    """Windows' own processes, all of this test's: a Python that started one (which started one in its turn: a virtual
    environment's python.exe starts the base one), ended with Windows' list, the handles and their starts; another of
    this test's, started beside them, is left running. The same with a start that is not the process's: nothing."""
    inner = tmp_path / "inner.txt"
    code = ("import subprocess, sys, time\n"
            "c = subprocess.Popen([sys.executable, '-c', 'import os, sys, time; "
            "open(sys.argv[1], \"w\").write(str(os.getpid())); time.sleep(60)', sys.argv[1]])\n"
            "time.sleep(60)\n")
    flags = subprocess.CREATE_NO_WINDOW
    tree = subprocess.Popen([sys.executable, "-c", code, str(inner)], creationflags=flags, stdin=subprocess.DEVNULL)
    beside = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], creationflags=flags,
                              stdin=subprocess.DEVNULL)
    innermost = None
    try:
        deadline = time.monotonic() + 30
        while not (inner.exists() and inner.read_text().strip()) and time.monotonic() < deadline:
            time.sleep(0.05)
        pid = int(inner.read_text())
        innermost = (pid, llama_server.process_info(pid).started)
        root = llama_server.process_info(tree.pid)

        def stop(started: str) -> str:
            return (_functions(*STOPPING)
                    + f"$h = Open-HeldProcess {tree.pid}; Stop-ProcessTree $h.Process ({started}); 'done'")

        r = _ps(shell, stop(f"$h.Started + {SECOND}"))
        assert r.returncode == 0 and r.stdout.strip() == "done", r.stdout + r.stderr
        assert tree.poll() is None and not _process_gone(*innermost)  # (another start: nothing ended)
        r = _ps(shell, stop("$h.Started"))
        assert r.returncode == 0 and r.stdout.strip() == "done", r.stdout + r.stderr
        tree.wait(10)
        assert _process_gone(*innermost) and _process_gone(tree.pid, root.started)
        assert beside.poll() is None  # (not of the tree: left running)
    finally:
        for proc in (tree, beside):
            if proc.poll() is None:
                proc.kill()
                proc.wait(10)
        if innermost and not _process_gone(*innermost):
            REAL_TERMINATE(*innermost)


def test_the_installer_and_the_uninstaller_end_processes_alike():
    for name in STOPPING:
        assert _function_text("install.ps1", name) == _function_text("uninstall.ps1", name), name


@pytest.mark.parametrize("script", sorted(p.name for p in ROOT.glob("*.ps1")) + sorted(p.name for p in ROOT.glob("*.cmd")))
def test_no_script_ends_a_process_by_its_number_alone(script):
    """(taskkill /T builds its tree from parents' numbers alone; Stop-Process ends whatever a number names now)"""
    lines = (ROOT / script).read_text("utf-8").splitlines()
    code = [line.split("#", 1)[0] for line in lines] if script.endswith(".ps1") else \
        [line for line in lines if not line.lstrip().lower().startswith(("rem ", "::"))]
    assert not [line for line in code if re.search(r"taskkill|tskill|Stop-Process(?![\w-])|\.Kill\(", line,
                                                   re.IGNORECASE) and "$Process.Kill()" not in line]
    if script.endswith(".ps1"):
        text = (ROOT / script).read_text("utf-8")
        assert text.count(".Kill(") == (1 if "function Stop-HeldProcess(" in text else 0)  # (Stop-HeldProcess's alone)


@pytest.mark.parametrize("value", ["q8_0", "f16"], ids=["still 1.x's", "the person's"])
def test_uninstall_clears_a_setting_of_1x_only_while_it_has_1x_s_value(tmp_path, value):
    co = _fake_checkout(tmp_path)
    (co / ".kv-cache-by-install").write_text("q8_0\n")
    env = _hide_ollama(_env(tmp_path, TASLATION_STATE_DIR=str(tmp_path / "none"), FAKE_USER_OLLAMA_KV_CACHE_TYPE=value),
                       tmp_path)
    _answering(co / "uninstall.ps1", {REMOVE: "y"})
    r = _run(co / "uninstall.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert _user_env_log(tmp_path) == (["OLLAMA_KV_CACHE_TYPE="] if value == "q8_0" else [])
    assert not (co / ".kv-cache-by-install").exists() and "What TASlation 1.x left for Ollama" in r.stdout


def test_uninstall_says_what_1x_left_in_ollama_and_removes_none_of_it(tmp_path):
    co = _fake_checkout(tmp_path)
    folder = _ollama_app_folder(tmp_path)
    (co / ".ollama-by-install").write_text("about\n")
    (co / ".ollama-kept-by-install").write_text("about\n")
    _stored(tmp_path, MODEL_NAME, "llama3:8b")
    env = _tools(tmp_path)
    env["PATH"] = str(folder) + os.pathsep + env["PATH"]
    env["TASLATION_STATE_DIR"] = str(tmp_path / "no data here")
    _answering(co / "uninstall.ps1", {REMOVE: "y"})
    r = _run(co / "uninstall.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    left = r.stdout[r.stdout.index("Left in place"):]
    assert ("Ollama, which TASlation 1.x installed (remove it: winget uninstall Ollama.Ollama, or Settings > Apps)"
            in left)
    assert f"the Ollama model {MODEL_NAME}, which TASlation 1.x installed (remove it: ollama rm {MODEL_NAME})" in left
    assert "llama3" not in r.stdout
    assert not (folder / "ollama-args.txt").exists() and not (tmp_path / "bin" / "winget-args.txt").exists()
    assert not (co / ".ollama-by-install").exists() and not (co / ".ollama-kept-by-install").exists()


# ---- Ollama's start with Windows, at the uninstall

APP_FOLDER_NAME = "Ollama app folder"


def _ollama_app_folder(tmp_path: Path, template: bool = True) -> Path:
    """An Ollama folder as its installer leaves it: ollama.exe (a .cmd here), ``ollama app.exe``, lib\\Ollama.lnk."""
    folder = tmp_path / APP_FOLDER_NAME
    (folder / "lib").mkdir(parents=True)
    (folder / "ollama.cmd").write_text('@echo off\necho %*>> "%~dp0ollama-args.txt"\n')
    (folder / "ollama app.exe").write_bytes(b"not a real program")
    if template:
        (folder / "lib" / "Ollama.lnk").write_bytes(b"the shortcut Ollama's app copies")
    return folder


def _uninstall_keeping_ollama(tmp_path: Path, marker: str, lines: list[str], ollama: bool = True) -> tuple[str, Path]:
    co = _fake_checkout(tmp_path)
    folder = _ollama_app_folder(tmp_path)
    (co / marker).write_text("\n".join(lines) + "\n", "utf-8")
    env = _tools(tmp_path)
    if ollama:
        env["PATH"] = str(folder) + os.pathsep + env["PATH"]
    env["TASLATION_STATE_DIR"] = str(tmp_path / "no data here")
    _answering(co / "uninstall.ps1", {REMOVE: "y"})
    r = _run(co / "uninstall.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert not (co / marker).exists()  # the marker goes either way
    return r.stdout, folder


def test_uninstall_puts_back_the_start_with_windows_the_person_s_yes_removed(tmp_path):
    link = tmp_path / "startup" / "Ollama.lnk"
    out, folder = _uninstall_keeping_ollama(tmp_path, ".ollama-autostart-by-install", [
        "Ollama's start with Windows was removed by install.ps1 on 2026-11-14, after a yes.",
        f"shortcut\t{link}\t{tmp_path / APP_FOLDER_NAME / 'ollama app.exe'}",
        f"run\tOllamaServe\t\"{tmp_path / APP_FOLDER_NAME / 'ollama.exe'}\" serve"])
    assert link.read_bytes() == b"the shortcut Ollama's app copies"  # Ollama's own shortcut, as its app copies it
    assert _user_env_log(tmp_path) == [f"set the Run value OllamaServe=\"{folder / 'ollama.exe'}\" serve"]
    assert "Ollama starts with Windows again, as it did before TASlation 1.x's install" in out


def test_uninstall_leaves_a_run_value_there_now_alone(tmp_path):
    (tmp_path / "run-key.txt").write_text("OllamaServe\tsomething the person set since\n", "utf-8")
    out, _ = _uninstall_keeping_ollama(tmp_path, ".ollama-autostart-by-install", [
        "about", "run\tOllamaServe\tthe value the install removed"])
    assert _user_env_log(tmp_path) == [] and "starts with Windows again" in out


def test_uninstall_puts_nothing_back_once_ollama_itself_is_gone(tmp_path):
    link = tmp_path / "startup" / "Ollama.lnk"
    out, _ = _uninstall_keeping_ollama(tmp_path, ".ollama-autostart-by-install", ["about", f"shortcut\t{link}\tx"],
                                       ollama=False)
    assert not link.exists() and "starts with Windows again" not in out


def test_uninstall_dry_run_plans_the_start_with_windows_and_keeps_the_marker(tmp_path):
    co = _fake_checkout(tmp_path)
    folder = _ollama_app_folder(tmp_path)
    link = tmp_path / "startup" / "Ollama.lnk"
    (co / ".ollama-autostart-by-install").write_text(f"about\nshortcut\t{link}\tx\n", "utf-8")
    env = _tools(tmp_path)
    env["PATH"] = str(folder) + os.pathsep + env["PATH"]
    r = _run(co / "uninstall.ps1", "-DryRun", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert f"would: put back Ollama's start with Windows: shortcut {link}" in r.stdout
    assert (co / ".ollama-autostart-by-install").is_file() and not link.exists()
# ---- the language first, and the questions in this PC's language


def _texts() -> dict[str, dict[str, str]]:
    return {k: v for k, v in json.loads((ROOT / TEXTS).read_text("utf-8")).items() if not k.startswith("_")}


# The scripts whose lines a person reads go through `T` (installer-texts.json has their texts in other languages).
SPEAKING_SCRIPTS = ("install.ps1", "update.ps1", "uninstall.ps1")


def _t_calls(text: str | None = None) -> list[str]:
    """The English texts install.ps1, update.ps1 and uninstall.ps1 give `T`, as PowerShell reads them."""
    if text is None:
        text = "".join((ROOT / name).read_text(encoding="ascii") for name in SPEAKING_SCRIPTS)
    return [m.replace("''", "'") for m in re.findall(r"(?<![\w$-])T '((?:[^']|'')*)'", text)]


# The Python programs whose lines install.ps1 and update.ps1 show, given the same texts (--texts, --language): their
# lines go through their own `_t`.
SPEAKING_PROGRAMS = ("setup_models.py", "check_update.py")


def _py_t_calls(name: str) -> list[str]:
    """The English texts *name* gives `_t`: a literal, or a module constant holding one (any other argument fails)."""
    tree = ast.parse((ROOT / name).read_text("utf-8"))
    constants = {target.id: node.value.value for node in tree.body if isinstance(node, ast.Assign)
                 and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)
                 for target in node.targets if isinstance(target, ast.Name)}
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "_t":
            arg = node.args[0]
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                found.append(arg.value)
            else:
                assert isinstance(arg, ast.Name) and arg.id in constants, f"{name}:{node.lineno}: _t needs its English"
                found.append(constants[arg.id])
    return found


def test_the_file_of_texts_has_every_question_s_text_and_nothing_else():
    from taslation.i18n import UI_LANGUAGES

    texts = _texts()
    programs = {name: _py_t_calls(name) for name in SPEAKING_PROGRAMS}
    assert all(len(calls) > 20 for calls in programs.values()), {k: len(v) for k, v in programs.items()}
    assert set(_t_calls()) | {text for calls in programs.values() for text in calls} == set(texts)
    placeholders = re.compile(r"\{\d+(?::[^}]*)?\}")
    for english, translations in texts.items():
        assert translations.get("ja"), english
        assert set(translations) <= set(UI_LANGUAGES) - {"en"}, english  # TASlation's own language codes
        for code, text in translations.items():
            assert sorted(placeholders.findall(text)) == sorted(placeholders.findall(english)), (english, code)


# What each program says to a person through (the calls that print or raise a sentence), and the functions whose lines
# never come in a run install.ps1 or update.ps1 makes: setup_models.py's run by hand (`_say`, the questions, --check)
# and the window's JSON lines (`_report`), and what an Intel Mac is told (`_refuse_intel_mac`: never on Windows).
PROGRAM_SPEAKERS = {
    "setup_models.py": ({"print", "SystemExit"}, {"_say", "report_dir", "agreed_to_ocr_licence",
                                                  "agreed_to_page_models", "agreed_to_plamo", "check_translators",
                                                  "check_engine", "_report", "_refuse_intel_mac"}),
    "check_update.py": ({"say", "AskError", "Refused", "Broken", "TooLarge"}, set()),
}


def _untranslated(name: str) -> list[str]:
    """The calls of *name* that say a sentence (`PROGRAM_SPEAKERS`) without `_t` in it, inside its functions (main's
    ``if args.check:`` block left out), and failure_sentence's returns likewise: a call of `_t`, or of refused_text
    (which is one), or ``str(error)`` of an error made with one, passes."""
    speakers, quiet = PROGRAM_SPEAKERS[name]
    tree = ast.parse((ROOT / name).read_text("utf-8"))
    left = []

    def through_t(node: ast.AST) -> bool:
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "str"
                and len(node.args) == 1 and isinstance(node.args[0], ast.Name)):
            return True
        return any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("_t", "refused_text")
                   for n in ast.walk(node))

    def visit(node: ast.AST, function: str | None) -> None:
        if isinstance(node, ast.FunctionDef):
            if node.name in quiet:
                return
            function = node.name
        if isinstance(node, ast.If) and ast.unparse(node.test) == "args.check":
            return
        if function and isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in speakers:
            if node.args and not through_t(node.args[0]):
                left.append(f"{name}:{node.lineno}: {ast.unparse(node)}")
        if function == "failure_sentence" and isinstance(node, ast.Return) and not through_t(node.value):
            left.append(f"{name}:{node.lineno}: {ast.unparse(node)}")
        for child in ast.iter_child_nodes(node):
            visit(child, function)

    visit(tree, None)
    return left


@pytest.mark.parametrize("name", SPEAKING_PROGRAMS)
def test_every_line_the_installer_shows_of_a_program_goes_through_its_t(name):
    assert _untranslated(name) == []


def test_the_walk_of_a_program_finds_a_sentence_outside_t(tmp_path, monkeypatch):
    probe = tmp_path / "setup_models.py"
    probe.write_text('def f(e):\n    print(f"Downloading {e} ...")\n    print(_t("Downloading {0} ...", e))\n'
                     '    print(refused_text("x", 404))\n\ndef _say(text):\n    print(text)\n', "utf-8")
    monkeypatch.setattr(sys.modules[__name__], "ROOT", tmp_path)
    assert _untranslated("setup_models.py") == ["setup_models.py:2: print(f'Downloading {e} ...')"]


@pytest.mark.parametrize("name", SPEAKING_SCRIPTS)
def test_each_text_goes_through_t_in_parentheses(name):
    text = (ROOT / name).read_text(encoding="ascii")
    calls = re.findall(r"(.)T '", text)
    assert calls and set(calls) == {"("}  # (T '...') -f ...: the call ends before its format is applied


# Every output helper's call, walked in the scripts' own syntax tree: the words of each string in its arguments that is
# not inside a `T` call (variables and $(...) taken out, so "  $(T 'ok'): $Text" leaves only "  : "). A string with a
# word of two letters or more is a line a person would read in English on any PC - unless it is one of the few that
# stay as they are by design (OUTSIDE_T). Write-PlanCommand's argument is the command a real run would run: shown as it
# is, never translated, so its calls are not walked.
OUTPUT_HELPERS = ("Write-Host", "Write-Info", "Write-Ok", "Write-Detail", "Write-Warn", "Write-Plan", "Write-Step",
                  "Stop-Install", "Stop-Refused", "Stop-Declined", "Stop-Update", "Confirm-Choice", "Read-Host",
                  "Write-Warning", "Write-Error", "Write-Output", "Out-Host", "Write-StopEnd", "Write-LicenceConsent")
WALK_OUTPUT = r"""
$helpers = @(HELPERS); $colors = [Enum]::GetNames([ConsoleColor])
$Command = [System.Management.Automation.Language.CommandAst]
$Constant = [System.Management.Automation.Language.StringConstantExpressionAst]
$Expandable = [System.Management.Automation.Language.ExpandableStringExpressionAst]
foreach ($script in @(SCRIPTS)) {
    $t = $null; $e = $null
    $ast = [System.Management.Automation.Language.Parser]::ParseFile($script, [ref]$t, [ref]$e)
    if ($e) { "parse error`t$script`t$($e[0].Message)"; continue }
    $calls = $ast.FindAll({ param($n) $n -is $Command -and $helpers -contains $n.GetCommandName() }, $true)
    foreach ($call in $calls) {
        foreach ($element in @($call.CommandElements | Select-Object -Skip 1)) {
            foreach ($s in $element.FindAll({ param($n) $n -is $Constant -or $n -is $Expandable }, $true)) {
                if ($s -is $Constant -and $s.StringConstantType -eq 'BareWord') { continue }  # (-ForegroundColor Green)
                if ($s.Parent -is $Expandable) { continue }
                $p = $s.Parent; $inT = $false
                while ($p -and $p -ne $call) {
                    if ($p -is $Command -and $p.GetCommandName() -eq 'T') { $inT = $true; break }
                    $p = $p.Parent
                }
                if ($inT -or $colors -contains $s.Value) { continue }
                $text = $s.Extent.Text
                if ($s -is $Expandable) {
                    foreach ($n in @($s.NestedExpressions | Sort-Object { $_.Extent.StartOffset } -Descending)) {
                        $from = $n.Extent.StartOffset - $s.Extent.StartOffset
                        $text = $text.Remove($from, $n.Extent.EndOffset - $n.Extent.StartOffset)
                    }
                    $text = $text -replace '`.', ' '
                }
                if ($text -match '[A-Za-z]{2,}') {
                    "{0}`t{1}`t{2}" -f (Split-Path -Leaf $script), $s.Extent.StartLineNumber, $text
                }
            }
        }
    }
}
"""
# The strings in output helpers' arguments that stay as they are, by design, as the walk leaves them: commands shown in
# a dry run's words (a value of the text's {0}), names, and a pattern that takes the translation program's own words off
# its line. (The answers and switches a person types, [y/N], y, -Yes, stay inside the texts: one letter is no word.)
OUTPUT_OUTSIDE_T = {
    ("install.ps1", '"ollama rm "'),  # the command each of 1.x's models is removed with, in a dry run's plan
    ("install.ps1", "' -m venv'"),  # the command the folder .venv is made with
    ("install.ps1", "'.venv\\Scripts\\python -m taslation doctor'"),  # the final check's command
    ("install.ps1", "'  manga-ocr-charspot-small, manga-ocr-nar-small, manga-ocr-base-CPT'"),  # model names
    ("install.ps1", "'CC BY-NC-SA 4.0'"),  # the licence's name
    ("install.ps1", "'^the GPU could not be used:\\s*'"),  # the translation program's own words, taken off its line
    ("update.ps1", "'update.cmd'"),  # the command that goes back to the version before
    ("update.ps1", '"     -Back"'),
}


def test_every_line_a_person_reads_goes_through_t():
    scripts = ", ".join(f"'{ROOT / name}'" for name in SPEAKING_SCRIPTS)
    helpers = ", ".join(f"'{name}'" for name in OUTPUT_HELPERS)
    r = _ps(RUN_SHELL, WALK_OUTPUT.replace("HELPERS", helpers).replace("SCRIPTS", scripts))
    assert r.returncode == 0 and not r.stderr.strip(), r.stdout + r.stderr
    found = [line.split("\t") for line in r.stdout.splitlines() if line.strip()]
    assert all(len(f) == 3 and f[0] != "parse error" for f in found), found
    left = [f"{name}:{line}: {text}" for name, line, text in found if (name, text) not in OUTPUT_OUTSIDE_T]
    assert left == [], "\n".join(left)
    assert {(name, text) for name, _, text in found} == OUTPUT_OUTSIDE_T  # (an exception no longer there goes too)


def test_the_walk_finds_english_outside_t(tmp_path):
    """The walk itself: a sentence given to a helper, one in a format's values and one inside an expandable string are
    found; T's text, Write-Info's frame and a colour are not."""
    probe = tmp_path / "probe.ps1"
    probe.write_bytes(b"Write-Host 'hello world'\r\nWrite-Info \"found $n files\"\r\n"
                      b"Write-Ok ((T 'ok {0}') -f 'some words')\r\n"
                      b"Write-Host \"  $(T 'ok'): $Text\" -ForegroundColor Green\r\n"
                      b"Write-PlanCommand 'winget install'\r\n")
    r = _ps(RUN_SHELL, WALK_OUTPUT.replace("HELPERS", ", ".join(f"'{n}'" for n in OUTPUT_HELPERS))
            .replace("SCRIPTS", f"'{probe}'"))
    assert r.stdout.splitlines() == ["probe.ps1\t1\t'hello world'", 'probe.ps1\t2\t"found  files"',
                                     "probe.ps1\t3\t'some words'"], r.stdout + r.stderr


# The lines that read this PC's display language (Get-UiCulture and its sources), alike in the three scripts.
LANGUAGE_BLOCK = re.compile(r"^# ---- This PC's display language.*?^# ---- end of this PC's display language$",
                            re.M | re.S)


def _language_block(tmp: Path, name: str = "install.ps1") -> Path:
    """The display language's lines of *name* alone, in a file to dot-source (the sandboxed copies replace them)."""
    path = tmp / "display-language.ps1"
    path.write_text(LANGUAGE_BLOCK.search((ROOT / name).read_text(encoding="ascii")).group(0), encoding="ascii")
    return path


def test_the_scripts_read_the_display_language_with_the_same_lines():
    texts = {name: (ROOT / name).read_text(encoding="ascii") for name in SPEAKING_SCRIPTS}
    blocks = {name: LANGUAGE_BLOCK.findall(text) for name, text in texts.items()}
    assert len(blocks["install.ps1"]) == 1
    for name in SPEAKING_SCRIPTS:
        assert blocks[name] == blocks["install.ps1"], name
        assert texts[name].count("function Get-UiCulture") == 1  # (in the block, and nowhere else)
        assert texts[name].count("function T(") == texts[name].count("function Read-InstallerTexts") == 1, name
    # no program is started for it: no Add-Type (its compiler is one), no cmdlet of another module
    code = "\n".join(line for line in blocks["install.ps1"][0].splitlines() if not line.lstrip().startswith("#"))
    assert "Add-Type" not in code and "Get-WinUserLanguageList" not in code and "Start-Process" not in code


# what each source gives: GetUserDefaultUILanguage, the user's chosen display language, Windows' own, the first of the
# user's languages, the PowerShell's own culture ('' for a source that gives nothing)
@pytest.mark.parametrize("given, expected", [
    (("ja-JP", "de-DE", "fr-FR", "it", "es-ES"), "ja-JP"),
    (("", "de-DE", "fr-FR", "it", "es-ES"), "de-DE"),
    (("", "", "fr-FR", "it", "es-ES"), "fr-FR"),
    (("", "", "", "it", "es-ES"), "it"),
    (("", "", "", "", "es-ES"), "es-ES"),
    (("", "", "", "", ""), ""),
    (("no tag", "zh-Hant-TW", "ko-KR", "", "en-US"), "zh-Hant-TW"),
    (("ja-JP", "", "", "", "en-US"), "ja-JP"),
], ids=["Windows' call first", "then the language the user chose", "then Windows' own", "then the user's first",
        "then the PowerShell's own", "none", "what is no language tag is passed over",
        "Windows' Japanese before an English PowerShell"])
def test_the_display_language_comes_from_the_first_source_that_names_one(tmp_path, given, expected):
    native, chosen, windows, first, own = given
    values = {r"Control Panel\Desktop|PreferredUILanguages": chosen,
              r"Control Panel\Desktop\MuiCached|MachinePreferredUILanguages": windows,
              r"Control Panel\International\User Profile|Languages": first}
    table = "; ".join(f"'{key}' = '{value}'" for key, value in values.items())
    fakes = (f"function Get-NativeUiLanguage {{ '{native}' }}; function Get-HostUiCulture {{ '{own}' }}; "
             "function Get-UserRegistryFirst([string]$Key, [string]$Value) { $v = @{ " + table + " }; "
             "return $v[\"$Key|$Value\"] }; ")
    r = _ps(RUN_SHELL, f". '{_language_block(tmp_path)}'; {fakes}\"[$(Get-UiCulture)]\"")
    assert r.stdout.strip() == f"[{expected}]", r.stdout + r.stderr


def test_the_display_language_is_windows_own_at_once_and_alike_in_both_powershells(tmp_path):
    """The real lines in each PowerShell here: an answer within a second, and the same answer from Windows
    PowerShell 5.1 and PowerShell 7 - also where their own cultures differ (seen: 5.1 in English, 7 in Japanese, on a
    Japanese Windows), which is what the lines are for."""
    block = _language_block(tmp_path)
    answers, own = {}, {}
    for shell in SHELLS:
        r = _ps(shell, f". '{block}'; $w = [Diagnostics.Stopwatch]::StartNew(); $c = Get-UiCulture; "
                       "\"$c|$($w.ElapsedMilliseconds)|$(Get-NativeUiLanguage)|$(Get-HostUiCulture)\"")
        culture, ms, native, own[shell] = r.stdout.strip().split("|")
        assert culture and int(ms) < 1000, r.stdout + r.stderr
        assert culture == native or not native  # (Windows' call decides where it answers)
        answers[shell] = culture
    assert len(set(answers.values())) == 1, (answers, own)


def test_the_list_and_the_window_s_first_languages_are_the_window_s():
    from taslation.ui.constants import LANGUAGES, WINDOW_TARGETS

    text = (ROOT / "install.ps1").read_text(encoding="ascii")
    listed = re.search(r"^\$WindowLanguages = @\((.*?)\)$", text, re.M | re.S)
    assert listed and re.findall(r"'([^']*)'", listed.group(1)) == LANGUAGES
    cultures = {**{code: target for code, target in WINDOW_TARGETS.items()}, "en-US": "English", "pt-PT": WINDOW_TARGETS["pt"],
                "zh-CN": WINDOW_TARGETS["zh"], "zh-TW": WINDOW_TARGETS["zh-tw"], "zh-Hant-HK": WINDOW_TARGETS["zh-tw"],
                "de-AT": "German", "ja-JP": "", "": ""}
    names = ", ".join(f"'{c}'" for c in cultures)
    command = _functions("Get-WindowTarget", "Get-LanguageCode") + f"foreach ($c in @({names})) {{ \"$c=$(Get-WindowTarget $c)\" }}"
    r = _ps(RUN_SHELL, command)
    assert r.returncode == 0, r.stderr
    assert r.stdout.splitlines() == [f"{c}={t}" for c, t in cultures.items()]


def _list_constant(text: str, name: str) -> str:
    found = re.search(r"^\$" + name + r" = @\((.*?)\)$", text, re.M | re.S)
    assert found, name
    return f"${name} = @(" + " ".join(found.group(1).split()) + "); "


def _select(answers: list[str], offered: str = "English", source: str = "built-in", switches: str = "") -> list[str]:
    """`Select-TargetLanguage` with a console that gives *answers* one by one: what it says, and ``chosen: <name> /
    <source>`` last."""
    text = (ROOT / "install.ps1").read_text(encoding="ascii")
    constants = "".join(_list_constant(text, n) for n in ("WindowLanguages", "PlamoLanguages", "QwenLanguages"))
    queue = ", ".join("'" + a.replace("'", "''") + "'" for a in answers) or "'unused'"
    command = (_functions("Select-TargetLanguage", "Find-LanguageName", "T") + constants
               + f"$script:answers = New-Object System.Collections.Queue; foreach ($a in @({queue})) {{ $script:answers.Enqueue($a) }}; "
               + "function Read-Host([string]$Prompt) { $a = $script:answers.Dequeue(); Write-Host \"asked: $Prompt = $a\"; return $a }; "
               + "function Write-Info([string]$Text) { Write-Host \"info: $Text\" }; "
               + f"$Yes = {'$true' if 'Yes' in switches else '$false'}; $DryRun = $false; $Interactive = $true; "
               + f"$o = [pscustomobject]@{{ Name = '{offered}'; Source = '{source}' }}; "
               + "$l = Select-TargetLanguage $o; \"chosen: $($l.Name) / $($l.Source)\"")
    r = _ps(RUN_SHELL, command)
    assert r.returncode == 0, r.stderr
    return r.stdout.splitlines()


@pytest.mark.parametrize("answers, chosen", [
    (["10"], "Turkish / your answer"),
    (["  chinese   (traditional) "], "Chinese (Traditional) / your answer"),
    (["japanese"], "Japanese / your answer"),  # (PLaMo writes it, though the window does not list it)
    ([""], "English / built-in"),
])
def test_the_language_is_a_number_or_a_name_and_enter_takes_the_one_offered(answers, chosen):
    out = _select(answers)
    assert out[-1] == "chosen: " + chosen
    assert any(" 10. Turkish" in line for line in out)  # the numbered list
    assert "asked:   Translate into which language? A number or a name; Enter: English = " + answers[0] in out


def test_an_unknown_answer_is_asked_again_and_three_take_the_one_offered():
    out = _select(["Klingon", "es", "99"], offered="Spanish", source="this PC")
    assert out[-1] == "chosen: Spanish / this PC"
    assert 'info: "Klingon" is not a language TASlation knows. Type its number or its English name.' in out
    assert 'info: "es" is not a language TASlation knows. Type its number or its English name.' in out  # (a code)
    assert "info: Going on with Spanish; the window can change it later." in out


def test_yes_and_the_configuration_ask_nothing():
    out = _select([], switches="Yes")
    assert out == ["info: Translate into which language? A number or a name; Enter: English -> English (-Yes)",
                   "chosen: English / built-in"]
    out = _select([], offered="Turkish", source="taslation.toml")
    assert out == ["info: Translating into Turkish (set in taslation.toml).", "chosen: Turkish / taslation.toml"]


def test_the_language_is_the_first_question(tmp_path):
    co = _without_the_model(tmp_path)
    _answering(co / "install.ps1", {LICENCE: ""})
    r = _run(co / "install.ps1", env=_tools(tmp_path))
    out = r.stdout
    assert out.index("asked:   " + LANGUAGE_QUESTION) < out.index("asked:   " + LICENCE)
    assert "The language you translate into decides the translation model." in out


def test_a_language_answered_decides_the_model_and_the_window_starts_with_it(tmp_path):
    if sys.prefix == sys.base_prefix:
        pytest.skip("needs a virtual environment's launcher to copy")
    co = _fake_checkout(tmp_path)
    env = _whole_install(co, tmp_path)
    fake = tmp_path / "fake_modules"
    (fake / "taslation.py").unlink()  # a package instead, with the save the window's own code makes
    (fake / "taslation").mkdir()
    (fake / "taslation" / "__init__.py").write_text("")
    (fake / "taslation" / "__main__.py").write_text("import sys\nprint('Result: ready')\nsys.exit(0)\n")
    (fake / "taslation" / "i18n.py").write_text(
        "import json\nfrom pathlib import Path\n\n\ndef save_ui_entry(state_dir, name, key, value):\n"
        "    Path(state_dir).mkdir(parents=True, exist_ok=True)\n"
        "    (Path(state_dir) / 'saved.json').write_text(json.dumps([name, key, value]))\n")
    state = tmp_path / "state"
    env["TASLATION_STATE_DIR"] = str(state)
    _engine_there(co)
    _answering(co / "install.ps1", {LANGUAGE_QUESTION: "10", "Download the translation model": "y"})
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert f"Download the translation model {QWEN_SHOWN} for Turkish now" in r.stdout and PLAMO_QUESTION not in r.stdout
    translator = (co / "setup_models.py").with_name("setup-args.txt").read_text().splitlines()[-1]
    assert "--translator-for Turkish --brief --keep-partial" in translator and "--plamo-agreed" not in translator
    assert json.loads((state / "saved.json").read_text()) == ["translation", "language", "Turkish"]
    assert "ok: the window will translate into Turkish" in r.stdout


def test_the_language_chosen_is_kept_as_the_window_keeps_it(tmp_path):
    from taslation.i18n import load_ui_table

    state = tmp_path / "state with a space"
    command = (_functions("Save-TargetLanguage", "Invoke-Captured")
               + f"$VenvPy = '{sys.executable}'; Save-TargetLanguage '{state}\\' 'Portuguese (Brazil)'")
    r = _ps(RUN_SHELL, command)
    assert r.returncode == 0 and r.stdout.strip() == "True", r.stdout + r.stderr
    assert load_ui_table(state, "translation") == {"language": "Portuguese (Brazil)"}


def _enter_to_everything(script: Path) -> None:
    """A console in this copy that answers every question with Enter, printing ``asked: <question>``."""
    line = "$Interactive = (-not [Console]::IsInputRedirected) -and [Environment]::UserInteractive"
    text = script.read_bytes().decode("ascii")
    assert text.count(line) == 1
    console = "$Interactive = $true\r\nfunction Read-Host([string]$Prompt) { Write-Host \"asked: $Prompt\"; return '' }"
    script.write_bytes(text.replace(line, console).encode("ascii"))


def test_on_a_japanese_pc_the_questions_are_in_japanese(tmp_path):
    ja = {english: texts["ja"] for english, texts in _texts().items()}
    co = _without_the_model(tmp_path)
    _enter_to_everything(co / "install.ps1")
    env = _tools(tmp_path)
    env["FAKE_UI_CULTURE"] = "ja-JP"
    r = _run(co / "install.ps1", env=env)
    out = r.stdout
    assert r.returncode == DECLINED and not (co / ".venv").exists() and "[2/7]" not in out  # Enter is no to the licence
    assert "asked:   " + ja["Translate into which language? A number or a name; Enter: {0}"].format("English") in out
    for english in ("This computer", "The questions come first. After them you can leave it running.",
                    "TASlation itself is MIT, but it cannot read pages without these models."):
        assert ja[english] in out, english
    assert _lines(out)[-2:] == [ja["Installation stopped: TASlation cannot read pages without the OCR models."],
                                ja["Nothing was installed. To agree later, run install.cmd again."]]
    assert "asked:   " + ja[LICENCE] + " [y/N]" in out
    assert LICENCE not in out and STOPPED not in out
    assert "manga-ocr-charspot-small" in out and "https://creativecommons.org/licenses/by-nc-sa/4.0/" in out


@pytest.mark.parametrize("culture", ["de-DE", "en-GB", ""])
def test_a_language_the_file_lacks_asks_in_english(tmp_path, culture):
    co = _without_the_model(tmp_path)
    _answering(co / "install.ps1", {LICENCE: ""})
    env = _tools(tmp_path)
    env["FAKE_UI_CULTURE"] = culture
    r = _run(co / "install.ps1", env=env)
    assert LICENCE + " [y/N] = " in r.stdout and STOPPED in r.stdout


def test_without_the_file_of_texts_the_questions_are_in_english(tmp_path):
    co = _without_the_model(tmp_path)
    (co / TEXTS).unlink()
    _answering(co / "install.ps1", {LICENCE: ""})
    env = _tools(tmp_path)
    env["FAKE_UI_CULTURE"] = "ja-JP"
    r = _run(co / "install.ps1", env=env)
    assert LICENCE + " [y/N] = " in r.stdout and STOPPED in r.stdout


def test_the_models_of_a_stopped_ollama_are_read_from_both_manifest_folders(tmp_path):
    r"""Ollama 0.40 writes a model made with `ollama create` into manifests-v2 (ollama.com\library), beside the older
    manifests (registry.ollama.ai\library): the installer reads both, each name once, to find what 1.x left there
    (the install check no longer looks at Ollama's models: the installation it checks never had any)."""
    store = tmp_path / "store"
    for folder in ("manifests/registry.ollama.ai/library/older/4b", "manifests-v2/ollama.com/library/older/4b",
                   "manifests-v2/ollama.com/library/made-here/latest", "manifests-v2/ollama.com/someone/theirs/q4",
                   "manifests/example.org/a/b/c"):
        path = store / folder
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}", "ascii")
    text = (ROOT / "install.ps1").read_bytes().decode("ascii").replace("\r\n", "\n")
    function = re.search(r"^function Get-StoredModels \{\n.*?^\}\n", text, re.M | re.S).group(0)
    probe = tmp_path / "probe.ps1"
    probe.write_text(f"$OllamaStore = '{store}'\n$env:OLLAMA_MODELS = '{store}'\n{function}Get-StoredModels\n", "ascii")
    r = subprocess.run([RUN_SHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(probe)],
                       capture_output=True, encoding="utf-8", errors="replace", timeout=60, stdin=subprocess.DEVNULL)
    assert sorted(r.stdout.split()) == ["example.org/a/b:c", "made-here:latest", "older:4b", "someone/theirs:q4"], r


# ---- whether TASlation may look for a new version at its start


def _settings_keeper(tmp: Path) -> Path:
    """`_whole_install`'s fake ``taslation`` as a package whose doctor says ready and whose ``config.write_settings``
    only writes down the file and the values it was given (the real one: `test_the_answer_is_kept_as_the_settings_
    dialog_keeps_a_setting`). The settings file of the sandbox's data folder (Get-StateDir's 'no state')."""
    fake = tmp / "fake_modules"
    (fake / "taslation.py").unlink()
    package = fake / "taslation"
    package.mkdir()
    (package / "__init__.py").write_text("")
    (package / "__main__.py").write_text("import sys\nprint('Result: ready')\nsys.exit(0)\n")
    (package / "config.py").write_text(
        "from pathlib import Path\n"
        "def write_settings(path, values):\n"
        "    Path(path).parent.mkdir(parents=True, exist_ok=True)\n"
        "    with open(path, 'a', encoding='utf-8') as f:\n"
        "        for key, value in values.items():\n"
        "            f.write(f'{key} = \"{value}\"\\n')\n")
    return tmp / "no state" / "taslation.toml"


@needs_venv
def test_the_question_about_new_versions_is_asked_once_and_its_answer_kept(tmp_path):
    co = _fake_checkout(tmp_path)
    env = _whole_install(co, tmp_path)
    settings = _settings_keeper(tmp_path)
    _translation_there(co)
    plain = (co / "install.ps1").read_bytes()
    _answering(co / "install.ps1", {UPDATE_QUESTION: "y"})
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert f"asked:   {UPDATE_QUESTION} [y/N] = y" in out
    for line in ("at most once a day", "asks GitHub for one small file", "Nothing about you or your books is sent",
                 "GitHub sees your IP address and the time"):
        assert line in out, line
    assert out.index("asked:   " + LANGUAGE_QUESTION) < out.index("asked:   " + UPDATE_QUESTION) < out.index("[2/7]")
    assert settings.read_text("utf-8") == 'update_check = "daily"\n'
    assert f'ok: update_check = "daily" kept in {settings}' in out and "TASlation is installed." in out
    # the next run, an update's too, finds the answer and asks nothing about it
    (co / "install.ps1").write_bytes(plain)
    r = _run(co / "install.ps1", env={**env, "TASLATION_UPDATING": "1"})
    assert r.returncode == 0, r.stdout + r.stderr
    assert UPDATE_QUESTION not in r.stdout and settings.read_text("utf-8") == 'update_check = "daily"\n'


@needs_venv
@pytest.mark.parametrize("answer", ["", "n", "nope"])
def test_enter_and_anything_but_yes_keep_it_off(tmp_path, answer):
    co = _fake_checkout(tmp_path)
    env = _whole_install(co, tmp_path)
    settings = _settings_keeper(tmp_path)
    _translation_there(co)
    _answering(co / "install.ps1", {UPDATE_QUESTION: answer})
    r = _run(co / "install.ps1", env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert settings.read_text("utf-8") == 'update_check = "off"\n'


@needs_venv
@pytest.mark.parametrize("switches", [(), ("-Yes",)], ids=["no console", "with -Yes"])
def test_nobody_s_answer_about_new_versions_is_kept_and_nothing_is_written(tmp_path, switches):
    co = _fake_checkout(tmp_path)
    env = _whole_install(co, tmp_path)
    settings = _settings_keeper(tmp_path)
    _translation_there(co)
    r = _run(co / "install.ps1", *switches, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    answer = "n (-Yes does not answer this: only a person does)" if switches else "n (no console to ask)"
    assert f"{UPDATE_QUESTION} [y/N] {answer}" in r.stdout
    assert not settings.exists() and "update_check" not in r.stdout


@pytest.mark.parametrize("where", ["this folder", "the data folder"])
def test_an_answer_in_taslation_toml_is_not_asked_again(tmp_path, where):
    co = _fake_checkout(tmp_path)
    state = tmp_path / "state"
    folder = co if where == "this folder" else state
    folder.mkdir(exist_ok=True)
    (folder / "taslation.toml").write_text('# mine\nupdate_check = "off"  # asked once\n', "utf-8")
    shutil.rmtree(co / ".venv")
    r = _run(co / "install.ps1", "-DryRun", env=_tools(tmp_path, python=False) | {"TASLATION_STATE_DIR": str(state)})
    assert r.returncode == 0, r.stdout + r.stderr
    assert UPDATE_QUESTION not in r.stdout
    assert f"update_check is set already (off in {folder / 'taslation.toml'}); not asked" in r.stdout
    assert (folder / "taslation.toml").read_text("utf-8") == '# mine\nupdate_check = "off"  # asked once\n'


def test_a_dry_run_asks_nothing_about_it_and_says_where_an_answer_would_go(tmp_path):
    co = _fake_checkout(tmp_path)
    shutil.rmtree(co / ".venv")
    r = _run(co / "install.ps1", "-DryRun", env=_tools(tmp_path, python=False))
    assert r.returncode == 0, r.stdout + r.stderr
    assert f"{UPDATE_QUESTION} [y/N] (dry run: would ask; counted as n)" in r.stdout
    assert ("dry run, would: keep a person's answer about looking for a new version in "
            f"{tmp_path / 'no state' / 'taslation.toml'} (update_check)") in r.stdout


def test_the_answer_is_kept_as_the_settings_dialog_keeps_a_setting(tmp_path):
    """Save-UpdateCheck with this checkout's taslation.config: a new file made from the example (every setting a note),
    the answer its one setting; an existing file keeps its other lines and notes."""
    new = tmp_path / "state" / "taslation.toml"
    old = tmp_path / "taslation.toml"
    old.write_text("# my notes\nmin_font_size = 10  # mine\n", "utf-8")
    command = (_functions("Save-UpdateCheck", "Invoke-Captured") + f"$VenvPy = '{sys.executable}'; "
               f"Save-UpdateCheck '{new}' 'daily'; Save-UpdateCheck '{old}' 'off'; Save-UpdateCheck '{old}' 'weekly'")
    r = subprocess.run([RUN_SHELL, "-NoProfile", "-NonInteractive", "-Command", command], capture_output=True,
                       text=True, timeout=120, stdin=subprocess.DEVNULL, cwd=str(ROOT),
                       env=_env(tmp_path, TASLATION_STATE_DIR=str(tmp_path / "elsewhere")))
    assert r.stdout.split() == ["True", "True", "False"], r.stdout + r.stderr  # (a value the setting has not: refused)
    active = [line for line in new.read_text("utf-8").splitlines() if line.strip() and not line.lstrip().startswith("#")]
    assert len(active) == 1 and active[0].startswith('update_check = "daily"  ')  # (the example's note kept)
    assert old.read_text("utf-8") == '# my notes\nmin_font_size = 10  # mine\nupdate_check = "off"\n'
    assert not (tmp_path / "elsewhere").exists()


def test_install_s_stop_in_an_update_says_where_the_old_version_is(tmp_path):
    def says(previous: bool) -> str:
        folder = tmp_path / ("with" if previous else "without")
        folder.mkdir()
        if previous:
            (folder / ".previous").mkdir()
            (folder / ".previous" / "previous-version.txt").write_text("version: 0.8.1\n", "utf-8")
        command = (_functions("Get-UpdateNotFinished", "T") + f"$Root = '{folder}'; $script:Texts = $null; "
                   "$script:TextLanguage = ''; Get-UpdateNotFinished")
        r = _ps(RUN_SHELL, command)
        assert r.returncode == 0, r.stderr
        return r.stdout.strip()

    assert says(True).endswith("which are kept in the folder .previous.")
    assert says(False).endswith("which are not kept.")


def test_uninstall_removes_the_earlier_version_an_update_kept(tmp_path):
    co = _fake_checkout(tmp_path)
    (co / ".previous" / "files" / "taslation").mkdir(parents=True)
    (co / ".previous" / "files" / "taslation" / "__init__.py").write_text("old\n")
    (co / ".previous" / "previous-version.txt").write_text("version: 0.8.1\n")
    _answering(co / "uninstall.ps1", {REMOVE: "y", "This cannot be undone": ""})
    r = _run(co / "uninstall.ps1", env=_hide_ollama(_env(tmp_path), tmp_path))
    assert r.returncode == 0, r.stdout + r.stderr
    assert not (co / ".previous").exists() and not (co / ".venv").exists()
    out = r.stdout
    assert out.index("the earlier version an update kept (.previous in this folder)") < out.index("asked: ")
    assert f"deleted the earlier version an update kept ({co / '.previous'}" in out
