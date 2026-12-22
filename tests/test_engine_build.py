"""TASlation's build of one file of the translation program (engine-pin.json's ``gpu_builds``): since 2.13.0
ggml-vulkan.dll for every Windows computer with a GPU (``gpus`` "all", .github/workflows/engine-vulkan.yml), until
2.12.x ggml-cuda.dll for Turing GPUs without tensor cores (.github/workflows/engine-tu11x.yml, which still builds it,
and whose rule by compute capability and name stays the mechanism's other kind, tested here on fake pins): chosen by
one rule in install.ps1 and in the app (`llama_server.build_fits`, Test-EngineBuildFits) for a computer whose NVIDIA
GPUs are all such GPUs, and for no other; installed by setup_models.py into a new engine or into the release there (`_apply_build`, `_switch_build`),
checked against its size and SHA-256 and its DLL's, never half; where anything of it fails the release's own file
stays, with one line, and the installation goes on; an engine with it where it is not wanted is installed anew from
the release; doctor says which file is there. And the build moves with the pin: a pin moved to another release, or
another CUDA, without the build fails here. A fake release and a fake TASlation release on a fake server: nothing is
downloaded."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import windows_part
from test_engine_install import BASE, CUDA_FILES, _zip, release, setup_models  # noqa: F401 (the fixture)

from taslation import cli, llama_server

ROOT = Path(__file__).resolve().parent.parent
PIN = ROOT / "engine-pin.json"
BUILD_DIR = ROOT / ".github" / "engine-tu11x"
WORKFLOW = ROOT / ".github" / "workflows" / "engine-tu11x.yml"
# the installs and doctor's lines: Windows' archives and DLLs, as tests/test_engine_install.py has them (the build is
# Windows' alone; that another system's pin never offers it is tested on every system)
WINDOWS_BUILDS = windows_part("the translation program's Windows builds and TASlation's build of their ggml-cuda.dll")
SHELLS = [s for s in ("powershell", "pwsh") if shutil.which(s)]
RUN_SHELL = SHELLS[0] if SHELLS else None

# The GPUs the build is for, by the names nvidia-smi gives (with older drivers without "NVIDIA "), and compute
# capability 7.5: TU116 and TU117, Turing without tensor cores. The entry engine-pin.json gets with the build;
# until it has one, the rule's table runs on this.
NAMES = ["^(NVIDIA )?GeForce GTX 16[0-9]0( |$)", "^(NVIDIA )?GeForce MX(450|550)( |$)", "^NVIDIA T(400|600|1000)( |$)",
         "^(NVIDIA )?Quadro T1000( |$)"]
RULE = {"compute_cap": "7.5", "names": NAMES}
# (name, compute capability as nvidia-smi says it, or None where it says none) -> the build
GPUS = {
    ("NVIDIA GeForce GTX 1660 Ti", "7.5"): True,
    ("NVIDIA GeForce GTX 1660 SUPER", "7.5"): True,
    ("NVIDIA GeForce GTX 1660", "7.5"): True,
    ("NVIDIA GeForce GTX 1650", "7.5"): True,
    ("NVIDIA GeForce GTX 1650 SUPER", "7.5"): True,
    ("NVIDIA GeForce GTX 1650 Ti with Max-Q Design", "7.5"): True,  # (a laptop's)
    ("NVIDIA GeForce GTX 1630", "7.5"): True,
    ("GeForce GTX 1660 Ti", "7.5"): True,  # (an older driver's spelling)
    ("NVIDIA GeForce MX450", "7.5"): True,
    ("NVIDIA GeForce MX550", "7.5"): True,
    ("NVIDIA T400 4GB", "7.5"): True,
    ("NVIDIA T600", "7.5"): True,
    ("NVIDIA T1000 8GB", "7.5"): True,
    ("Quadro T1000", "7.5"): True,
    ("NVIDIA GeForce RTX 2060", "7.5"): False,  # (Turing with tensor cores)
    ("NVIDIA GeForce RTX 2080 Ti", "7.5"): False,
    ("NVIDIA T4", "7.5"): False,
    ("Tesla T4", "7.5"): False,
    ("NVIDIA T1200 Laptop GPU", "7.5"): False,  # (a name the list does not know: in doubt the release's file)
    ("NVIDIA CMP 30HX", "7.5"): False,
    ("NVIDIA GeForce GTX 1660 Ti", "8.6"): False,  # (a name with another compute capability)
    ("NVIDIA GeForce GTX 1660 Ti", None): False,  # (a driver that does not say it)
    ("NVIDIA GeForce MX350", "6.1"): False,
    ("NVIDIA GeForce GTX 1080", "6.1"): False,
    ("NVIDIA GeForce RTX 3060", "8.6"): False,
    ("NVIDIA GeForce RTX 4060 Laptop GPU", "8.9"): False,
}
TWO = {  # two GPUs: every one must be such a GPU
    (("NVIDIA GeForce GTX 1660 Ti", "7.5"), ("NVIDIA GeForce GTX 1650", "7.5")): True,
    (("NVIDIA GeForce GTX 1660 Ti", "7.5"), ("NVIDIA GeForce RTX 3060", "8.6")): False,
    (("NVIDIA GeForce RTX 2060", "7.5"), ("NVIDIA GeForce GTX 1660 Ti", "7.5")): False,
}


def _pin() -> dict:
    return json.loads(PIN.read_text("utf-8"))


def _rule() -> dict:
    """The rule the pin names for the build, else the one it is to get (`RULE`)."""
    return _pin().get(llama_server.BUILDS_KEY, {}).get(llama_server.BUILD_TU11X) or RULE


# ---- the rule, in the app and in install.ps1


def test_the_build_is_for_turing_gpus_without_tensor_cores_alone():
    rule = _rule()
    for (name, cap), want in GPUS.items():
        assert llama_server.build_fits(rule, [(name, cap)]) is want, (name, cap)
    for gpus, want in TWO.items():
        assert llama_server.build_fits(rule, list(gpus)) is want, gpus
    assert not llama_server.build_fits(rule, [])
    assert not llama_server.build_fits({}, [("NVIDIA GeForce GTX 1660 Ti", "7.5")])
    assert llama_server.build_name_fits(rule, "NVIDIA GeForce GTX 1660 Ti")
    assert not llama_server.build_name_fits(rule, "NVIDIA GeForce RTX 3060")


def _functions(*names: str) -> str:
    """PowerShell that defines these functions as install.ps1 has them, under its strict mode."""
    wanted = ", ".join(f"'{n}'" for n in names)
    return ("Set-StrictMode -Version 2.0; $t = $null; $e = $null; "
            f"$a = [System.Management.Automation.Language.Parser]::ParseFile('{ROOT / 'install.ps1'}', [ref]$t, [ref]$e); "
            "$fs = $a.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] "
            f"-and @({wanted}) -contains $n.Name }}, $true); foreach ($f in $fs) {{ Invoke-Expression $f.Extent.Text }}; ")


def _ps(command: str) -> subprocess.CompletedProcess:
    return subprocess.run([RUN_SHELL, "-NoProfile", "-NonInteractive", "-Command", command], capture_output=True,
                          text=True, timeout=120, stdin=subprocess.DEVNULL)


def _line(name: str, cap: str | None) -> str:
    """nvidia-smi's line for a GPU, as install.ps1 asks for it."""
    return f"{name}, 6144 MiB, 610.88" + (f", {cap}" if cap else "")


@pytest.mark.skipif(not SHELLS, reason="neither powershell nor pwsh is installed")
def test_install_ps1_chooses_the_build_by_the_same_rule(tmp_path):
    """Test-EngineBuildFits on nvidia-smi's lines (ConvertTo-NvidiaGpu) and Select-EngineBuild on a pin: the same
    answers as the app's rule; a build of another release or variant than the pin's is never chosen."""
    rule = _rule()
    pin = {"tag": "b1", "variants": {"cuda": [], "cpu": []},
           llama_server.BUILDS_KEY: {"tu11x": {**rule, "variant": "cuda", "tag": "b1"}}}
    stale = {**pin, llama_server.BUILDS_KEY: {"tu11x": {**rule, "variant": "cuda", "tag": "b0"}}}
    (tmp_path / "pin.json").write_text(json.dumps(pin), "utf-8")
    (tmp_path / "stale.json").write_text(json.dumps(stale), "utf-8")
    (tmp_path / "rule.json").write_text(json.dumps(rule), "utf-8")
    cases = [((name, cap),) for name, cap in GPUS] + list(TWO)
    command = _functions("ConvertTo-NvidiaGpu", "Test-EngineBuildFits", "Select-EngineBuild", "Test-EngineBuildPlaceholder",
                         "Get-JsonField") + (
        f"$rule = Get-Content -LiteralPath '{tmp_path / 'rule.json'}' -Raw | ConvertFrom-Json; "
        f"$pin = Get-Content -LiteralPath '{tmp_path / 'pin.json'}' -Raw | ConvertFrom-Json; "
        f"$stale = Get-Content -LiteralPath '{tmp_path / 'stale.json'}' -Raw | ConvertFrom-Json; ")
    for n, gpus in enumerate(cases):
        lines = ", ".join("'" + _line(name, cap).replace("'", "''") + "'" for name, cap in gpus)
        command += (f"$g = @(@({lines}) | ForEach-Object {{ ConvertTo-NvidiaGpu $_ }}); "
                    f"Write-Output ('{n}|' + (Test-EngineBuildFits $rule $g) + '|' + (Select-EngineBuild $pin 'cuda' $g)"
                    " + '|' + (Select-EngineBuild $pin 'cpu' $g) + '|' + (Select-EngineBuild $stale 'cuda' $g)); ")
    command += "Write-Output ('none|' + (Test-EngineBuildFits $rule @()) + '|' + (Select-EngineBuild $pin 'cuda' @()));"
    r = _ps(command)
    assert r.returncode == 0, r.stderr
    got = {line.split("|")[0]: line.split("|")[1:] for line in r.stdout.splitlines() if "|" in line}
    for n, gpus in enumerate(cases):
        want = llama_server.build_fits(rule, list(gpus))
        assert want == (GPUS[gpus[0]] if len(gpus) == 1 else TWO[gpus])
        assert got[str(n)] == [str(want), "tu11x" if want else "", "", ""], gpus
    assert got["none"] == ["False", ""]


@pytest.mark.skipif(not SHELLS, reason="neither powershell nor pwsh is installed")
def test_install_ps1_s_engine_state_knows_the_build(tmp_path):
    """Get-EngineState with a build wanted: current only with the same build (name and ZIP), a switch where the
    release is there with another file or the release's own; with none wanted, an engine with a build is not current
    (installed anew) - and where the CPU build is wanted a CUDA engine with a build serves as before."""
    tag = _pin()["tag"]
    cuda = [{"file": "llama-bin-win-cuda-x64.zip", "bytes": 1, "sha256": "c" * 64}]  # (a pin with a CUDA build, as Linux's)
    pin = {**_pin(), "variants": {**_pin()["variants"], "cuda": cuda},
           llama_server.BUILDS_KEY: {"tu11x": {**RULE, "variant": "cuda", "tag": tag, "sha256": "a" * 64}}}
    (tmp_path / "pin.json").write_text(json.dumps(pin), "utf-8")
    stamps = {"release": {"tag": tag, "variant": "cuda"},
              "build": {"tag": tag, "variant": "cuda", "build": {"name": "tu11x", "sha256": "a" * 64}},
              "older build": {"tag": tag, "variant": "cuda", "build": {"name": "tu11x", "sha256": "b" * 64}},
              "other release": {"tag": "b0", "variant": "cuda", "build": {"name": "tu11x", "sha256": "a" * 64}}}
    command = _functions("Get-EngineState", "Get-EngineFiles", "Get-JsonField") + (
        f"$Pin = Get-Content -LiteralPath '{tmp_path / 'pin.json'}' -Raw -Encoding UTF8 | ConvertFrom-Json; "
        "$EngineExe = 'llama-server.exe'; $EngineStamp = 'engine-installed.json'; ")
    for n, (there, stamp) in enumerate(stamps.items()):
        engine = tmp_path / str(n) / "engine"
        engine.mkdir(parents=True)
        (engine / "llama-server.exe").write_bytes(b"MZ")
        (engine / "engine-installed.json").write_text(json.dumps(stamp), "utf-8")
        for variant, build in (("cuda", "tu11x"), ("cuda", ""), ("cpu", "")):
            command += (f"$EngineDir = '{engine}'; $s = Get-EngineState $Pin '{variant}' '{build}'; "
                        f"Write-Output ('{there}|{variant}|{build}|' + $s.Current + '|' + $s.Switch + '|' + $s.Build); ")
    r = _ps(command)
    assert r.returncode == 0, r.stderr
    got = {tuple(line.split("|")[:3]): line.split("|")[3:] for line in r.stdout.splitlines() if "|" in line}
    want = {
        ("release", "cuda", "tu11x"): ["False", "True", ""], ("release", "cuda", ""): ["True", "False", ""],
        ("release", "cpu", ""): ["True", "False", ""],
        ("build", "cuda", "tu11x"): ["True", "False", "tu11x"], ("build", "cuda", ""): ["False", "False", "tu11x"],
        ("build", "cpu", ""): ["True", "False", "tu11x"],
        ("older build", "cuda", "tu11x"): ["False", "True", "tu11x"],
        ("older build", "cuda", ""): ["False", "False", "tu11x"], ("older build", "cpu", ""): ["True", "False", "tu11x"],
        ("other release", "cuda", "tu11x"): ["False", "False", "tu11x"],
        ("other release", "cuda", ""): ["False", "False", "tu11x"],
        ("other release", "cpu", ""): ["False", "False", "tu11x"],
    }
    assert got == want


def test_install_ps1_asks_nvidia_smi_for_every_gpu_and_passes_the_build_on():
    text = (ROOT / "install.ps1").read_text("ascii")
    assert "$nvidiaGpus = @(Get-NvidiaGpus)" in text and "$gpu = Get-NvidiaGpu $nvidiaGpus" in text
    assert "$engineBuild = Select-EngineBuild $pin $engineVariant $nvidiaGpus" in text
    assert "if ($engineBuild) { $engineArgs += @('--engine-build', $engineBuild) }" in text
    assert "$engine = Get-EngineState $pin $engineVariant $engineBuild" in text


# ---- setup_models.py: the build installed, or the release's own file


BUILD_DLL = b"MZ tu11x cuda"
BUILD_FILES = {"ggml-cuda.dll": BUILD_DLL, "LICENSE-llama.cpp.txt": b"MIT", "TASLATION-BUILD.txt": b"notice"}


def _with_build(release, files: dict[str, bytes] | None = None, name: str = "taslation-ggml-cuda-b1-tu11x.zip",
                **change) -> dict:
    """The fake release's pin with TASlation's build *files* (its ZIP served at TASlation's release address)."""
    store = release.app.parent / "release"
    data = _zip(store / name, files or BUILD_FILES)
    url = setup_models.ENGINE_BUILD_HOST + "v9.9.9/" + name
    release.served[url] = data
    dll = (files or BUILD_FILES).get("ggml-cuda.dll", b"")
    entry = {"variant": "cuda", "tag": release.pin["tag"], "file": name, "url": url, "bytes": len(data),
             "sha256": hashlib.sha256(data).hexdigest(), "dll": "ggml-cuda.dll",
             "dll_sha256": hashlib.sha256(dll).hexdigest(), **RULE, **change}
    release.pin[llama_server.BUILDS_KEY] = {"tu11x": entry}
    release.write_pin()
    return entry


def _leftovers(app: Path) -> list[str]:
    return sorted(p.name for p in app.iterdir() if p.name.startswith(".engine-"))


@WINDOWS_BUILDS
def test_a_new_engine_for_such_a_gpu_takes_its_one_file_from_taslation_s_release(release, capsys):
    entry = _with_build(release)
    assert setup_models.install_engine("cuda", release.app, build="tu11x") == 0
    assert release.asked == [BASE + "llama-b1-bin-win-cuda-x64.zip", BASE + "cudart-llama-bin-win-cuda-x64.zip",
                             entry["url"]]
    assert (release.engine / "ggml-cuda.dll").read_bytes() == BUILD_DLL
    assert (release.engine / "TASLATION-BUILD.txt").read_bytes() == b"notice"
    assert (release.engine / "llama.dll").read_bytes() == CUDA_FILES["llama.dll"]  # (the release's)
    stamp = setup_models.engine_stamp(release.engine)
    assert stamp["build"] == {"name": "tu11x", "file": entry["file"], "sha256": entry["sha256"],
                              "dll": "ggml-cuda.dll", "dll_sha256": entry["dll_sha256"]}
    out = capsys.readouterr().out
    assert "ggml-cuda.dll is TASlation's build for this GPU now; the other files are llama.cpp's release b1." in out
    assert _leftovers(release.app) == []
    release.asked.clear()
    assert setup_models.install_engine("cuda", release.app, build="tu11x") == 0  # (current: nothing comes)
    assert release.asked == []
    exe = llama_server.find_engine(release.app)
    assert llama_server.installed_build(exe, release.app)["name"] == "tu11x"
    assert llama_server.backend_build(exe, release.app) == ("tu11x", "b1")


@WINDOWS_BUILDS
def test_the_release_there_gets_the_one_file_alone_and_the_way_back_keeps_its_own(release, capsys):
    """The release there as it is (update.ps1's run, ``--engine-keep``): only the build's ZIP comes, the other files
    are the same files (hard links), and .previous\\engine holds the release with its own ggml-cuda.dll for -Back."""
    assert setup_models.install_engine("cuda", release.app) == 0
    entry = _with_build(release)
    release.asked.clear()
    keep = release.app / ".previous" / "engine"
    assert setup_models.install_engine("cuda", release.app, keep_previous=keep, build="tu11x") == 0
    assert release.asked == [entry["url"]]
    assert (release.engine / "ggml-cuda.dll").read_bytes() == BUILD_DLL
    assert (keep / "ggml-cuda.dll").read_bytes() == CUDA_FILES["ggml-cuda.dll"]
    assert "build" not in setup_models.engine_stamp(keep) and setup_models.engine_stamp(release.engine)["build"]
    assert os.path.samefile(release.engine / "llama.dll", keep / "llama.dll")  # (a link: no second copy)
    assert not (keep / "TASLATION-BUILD.txt").exists()
    assert _leftovers(release.app) == []
    assert "ggml-cuda.dll is TASlation's build for this GPU now" in capsys.readouterr().out


@WINDOWS_BUILDS
def test_switching_builds_never_writes_through_the_links_of_the_engine_kept(release):
    _with_build(release)
    assert setup_models.install_engine("cuda", release.app, build="tu11x") == 0
    newer = {**BUILD_FILES, "ggml-cuda.dll": b"MZ tu11x 2", "TASLATION-BUILD.txt": b"notice 2"}
    _with_build(release, newer, name="taslation-ggml-cuda-b1-tu11x-2.zip")
    keep = release.app / ".previous" / "engine"
    assert setup_models.install_engine("cuda", release.app, keep_previous=keep, build="tu11x") == 0
    assert (release.engine / "TASLATION-BUILD.txt").read_bytes() == b"notice 2"
    assert (keep / "TASLATION-BUILD.txt").read_bytes() == b"notice"  # (the earlier build's, untouched)
    assert (keep / "ggml-cuda.dll").read_bytes() == BUILD_DLL


@WINDOWS_BUILDS
@pytest.mark.parametrize("fault", ["checksum", "missing", "size", "extra entry", "dll", "no room"])
def test_a_build_that_fails_leaves_the_release_s_own_file_and_the_installation_goes_on(release, capsys, monkeypatch,
                                                                                         fault):
    entry = _with_build(release)
    if fault == "checksum":
        data = release.served[entry["url"]]
        release.served[entry["url"]] = data[:40] + bytes([data[40] ^ 1]) + data[41:]
    elif fault == "missing":
        del release.served[entry["url"]]
    elif fault == "size":
        entry["bytes"] += 1
    elif fault == "extra entry":
        entry = _with_build(release, {**BUILD_FILES, "llama.dll": b"not ours to give"})
    elif fault == "dll":
        entry["dll_sha256"] = "1" * 64
    elif fault == "no room":
        def room(_gb, *_folders):  # (room for the release, none for the build)
            return "0.0 GB free on X:, about 1.0 GB needed" if sys._getframe(1).f_code.co_name == "_apply_build" else None

        monkeypatch.setattr(setup_models, "_room", room)
    release.write_pin()
    assert setup_models.install_engine("cuda", release.app, build="tu11x") == 0  # (new: the release whole)
    assert (release.engine / "ggml-cuda.dll").read_bytes() == CUDA_FILES["ggml-cuda.dll"]
    assert not (release.engine / "TASLATION-BUILD.txt").exists()
    assert "build" not in setup_models.engine_stamp(release.engine)
    lines = [line for line in capsys.readouterr().out.splitlines() if line.startswith("TASlation's build")]
    assert len(lines) == 1 and lines[0].startswith("TASlation's build of ggml-cuda.dll for this GPU was not installed (")
    assert lines[0].endswith("): llama.cpp's own file stays, and the installation goes on.")
    assert _leftovers(release.app) == []
    assert setup_models.install_engine("cuda", release.app, build="tu11x") == 0  # (the release there: as it is)
    assert (release.engine / "ggml-cuda.dll").read_bytes() == CUDA_FILES["ggml-cuda.dll"]
    assert _leftovers(release.app) == []


@WINDOWS_BUILDS
@pytest.mark.parametrize("how", ["another release", "another variant", "not in the pin"])
def test_a_build_the_pin_does_not_name_for_its_release_is_never_installed(release, capsys, how):
    entry = _with_build(release)
    if how == "another release":
        entry["tag"] = "b0"
    elif how == "another variant":
        entry["variant"], entry["dll"] = "vulkan", "ggml-vulkan.dll"
    else:
        del release.pin[llama_server.BUILDS_KEY]
    release.write_pin()
    assert setup_models.install_engine("cuda", release.app, build="tu11x") == 0
    assert entry["url"] not in release.asked
    assert (release.engine / "ggml-cuda.dll").read_bytes() == CUDA_FILES["ggml-cuda.dll"]
    out = capsys.readouterr().out
    assert "TASlation's build of ggml-cuda.dll for this GPU was not installed (engine-pin.json names no build" in out


@WINDOWS_BUILDS
def test_an_engine_with_the_build_where_none_is_wanted_is_installed_anew_from_the_release(release, capsys):
    """Another card, or a second GPU of another kind: install.ps1 wants none, and the release's own file comes back
    with the release (downloaded anew: rare); where the CPU build is wanted it is kept as any GPU build is."""
    _with_build(release)
    assert setup_models.install_engine("cuda", release.app, build="tu11x") == 0
    release.asked.clear()
    assert setup_models.install_engine("cpu", release.app) == 0
    assert release.asked == []
    assert setup_models.install_engine("cuda", release.app) == 0
    assert release.asked == [BASE + "llama-b1-bin-win-cuda-x64.zip", BASE + "cudart-llama-bin-win-cuda-x64.zip"]
    assert (release.engine / "ggml-cuda.dll").read_bytes() == CUDA_FILES["ggml-cuda.dll"]
    assert not (release.engine / "TASLATION-BUILD.txt").exists()
    assert "build" not in setup_models.engine_stamp(release.engine)


@WINDOWS_BUILDS
def test_a_stop_while_the_build_comes_leaves_the_engine_as_it_was(release, monkeypatch, capsys):
    assert setup_models.install_engine("cuda", release.app) == 0
    _with_build(release)
    before = {p.name: p.read_bytes() for p in release.engine.iterdir()}

    def stopped(*_args, **_kwargs):
        raise setup_models.Cancelled()

    monkeypatch.setattr(setup_models, "_download_checked", stopped)
    assert setup_models.install_engine("cuda", release.app, build="tu11x") == setup_models.tinstall.CANCELLED
    assert {p.name: p.read_bytes() for p in release.engine.iterdir()} == before
    assert _leftovers(release.app) == []


@pytest.mark.parametrize("change", [
    {"variant": "metal"}, {"dll": "ggml-vulkan.dll"}, {"url": "https://example.invalid/v1/x.zip"},
    {"url": setup_models.ENGINE_BUILD_HOST + "v1/other.zip"}, {"file": "a/b.zip"}, {"bytes": 0}, {"bytes": True},
    {"sha256": "0"}, {"dll_sha256": "Z" * 64}, {"compute_cap": "7"}, {"names": []}, {"names": ["GTX 16"]},
    {"names": ["^(unclosed"]}, {"tag": ""},
])
def test_a_build_entry_that_is_not_whole_makes_the_pin_unreadable(release, change, capsys):
    entry = _with_build(release)
    entry.update(change)
    release.write_pin()
    with pytest.raises(ValueError, match="gpu_builds"):
        setup_models.read_engine_pin(release.app / setup_models.ENGINE_PIN)


def test_a_pin_with_the_build_reads_alike_on_every_system_and_no_other_system_takes_it(tmp_path, monkeypatch):
    """The build is Windows' DLL: a pin that names it is read alike on Linux and macOS (their installs go on), and
    their pin (`pin_for_system`) offers no build, nor does the app's look at the pin there (`pinned_builds`)."""
    data = b"zip"
    entry = {"variant": "cuda", "tag": "b1", "file": "taslation-ggml-cuda-b1-tu11x.zip",
             "url": setup_models.ENGINE_BUILD_HOST + "v9.9.9/taslation-ggml-cuda-b1-tu11x.zip", "bytes": len(data),
             "sha256": hashlib.sha256(data).hexdigest(), "dll": "ggml-cuda.dll", "dll_sha256": "1" * 64, **RULE}
    item = {"file": "a.zip", "bytes": 1, "sha256": "0" * 64}
    pin = {"tag": "b1", "base_url": BASE, "variants": {"cpu": [item], "cuda": [item]},
           "systems": {"linux-x64": {"variants": {"cpu": [item], "cuda": [item]}},
                       "macos-arm64": {"variants": {"cpu": [item]}}},
           llama_server.BUILDS_KEY: {"tu11x": entry}}
    (tmp_path / setup_models.ENGINE_PIN).write_text(json.dumps(pin), "utf-8")
    # (Linux's own name of the backend, as setup_models has it there: the build's entry names Windows' DLL all the same)
    monkeypatch.setattr(setup_models, "ENGINE_BACKENDS", {"cuda": "libggml-cuda.so", "vulkan": "libggml-vulkan.so"})
    read = setup_models.read_engine_pin(tmp_path / setup_models.ENGINE_PIN)
    assert setup_models.engine_build(setup_models.pin_for_system(read, "windows-x64"), "tu11x", "cuda")["url"] == \
        entry["url"]
    for system in ("linux-x64", "macos-arm64"):
        assert setup_models.pin_for_system(read, system)[llama_server.BUILDS_KEY] == {}
        assert setup_models.engine_build(setup_models.pin_for_system(read, system), "tu11x", "cuda") is None
    for family, builds in (("windows", ["tu11x"]), ("linux", []), ("macos", [])):
        monkeypatch.setattr(llama_server.osys, "family", lambda family=family: family)
        assert list(llama_server.pinned_builds(tmp_path)) == builds, family


@WINDOWS_BUILDS
def test_check_says_which_file_is_there(release, capsys):
    _with_build(release)
    assert setup_models.install_engine("cuda", release.app, build="tu11x") == 0
    capsys.readouterr()
    setup_models.check_engine(release.app)
    assert capsys.readouterr().out.strip() == ("Translation program: llama.cpp b1 (cuda); ggml-cuda.dll is TASlation's "
                                               "build tu11x")


# ---- doctor


@WINDOWS_BUILDS
def test_doctor_names_the_release_s_file_or_taslation_s_build(release, monkeypatch):
    assert setup_models.install_engine("cuda", release.app) == 0
    exe = llama_server.find_engine(release.app)
    assert cli.backend_lines(exe, release.app, gpu="NVIDIA GeForce RTX 3060") == [
        "  ggml-cuda.dll: llama.cpp's official build (release b1)"]
    _with_build(release)
    assert setup_models.install_engine("cuda", release.app, build="tu11x") == 0
    assert cli.backend_lines(exe, release.app, gpu="NVIDIA GeForce GTX 1660 Ti") == [
        "  ggml-cuda.dll: TASlation's build for Turing GPUs without tensor cores (GeForce GTX 16xx, MX450, MX550, "
        "T400, T600, T1000) (llama.cpp b1 with TASlation's tu11x.patch); every other file is llama.cpp's official "
        "release"]
    other = cli.backend_lines(exe, release.app, gpu="NVIDIA GeForce RTX 3060")
    assert other[1] == (f"  -> NVIDIA GeForce RTX 3060 is not one of the GPUs this build is for: run {cli.installer()} "
                        "again to put llama.cpp's official ggml-cuda.dll back")
    (release.engine / "ggml-cuda.dll").write_bytes(b"MZ something else")
    assert cli.backend_lines(exe, release.app, gpu="NVIDIA GeForce GTX 1660 Ti") == [
        f"  ggml-cuda.dll: not the file the installer put there (not TASlation's build tu11x) -> run "
        f"{cli.installer()} again"]


# ---- the build moves with the pin


def _workflow_env() -> dict[str, str]:
    return dict(re.findall(r"(?m)^  (LLAMA_[A-Z]+): (\S+)$", WORKFLOW.read_text("utf-8")))


OFFICIAL_CUDA = BUILD_DIR / "official-cuda.json"  # (the official CUDA package the TU11x build is compared against)
VULKAN_DIR = ROOT / ".github" / "engine-vulkan"
VULKAN_WORKFLOW = ROOT / ".github" / "workflows" / "engine-vulkan.yml"
# each build's ZIP by its name, as its pack.py names it
BUILD_ZIPS = {"tu11x": "taslation-ggml-cuda-{tag}-tu11x.zip", "vulkan": "taslation-ggml-vulkan-{tag}-small-n.zip"}


def test_the_build_moves_with_the_engine_pin():
    """A pin moved to another release, or to another CUDA, without the builds' sources (their workflows' commit, their
    patches, the TU11x build's CUDA parts and the official CUDA package it is compared against) fails here: they move
    with the pin (docs/DEVELOPMENT.md, "The translation program's pin"). The pin's entry of a build may still name the
    build of the release before until the new one is made and released: it is then never taken
    (`test_the_checkout_s_build_of_another_release_is_never_taken`)."""
    pin = setup_models.read_engine_pin(PIN)
    env = _workflow_env()
    assert set(env) == {"LLAMA_TAG", "LLAMA_COMMIT", "LLAMA_TREE"}
    assert env["LLAMA_TAG"] == pin["tag"], "engine-pin.json names another release than the build's workflow"
    assert re.fullmatch(r"[0-9a-f]{40}", env["LLAMA_COMMIT"]) and re.fullmatch(r"[0-9a-f]{40}", env["LLAMA_TREE"])
    vulkan_env = dict(re.findall(r"(?m)^  (LLAMA_[A-Z]+): (\S+)$", VULKAN_WORKFLOW.read_text("utf-8")))
    assert {k: vulkan_env.get(k) for k in env} == env, "the Vulkan build's workflow names another release"
    head = (BUILD_DIR / "tu11x.patch").read_text("utf-8").split("\ndiff --git ")[0]
    assert f"llama.cpp {pin['tag']}" in head and env["LLAMA_COMMIT"] in head
    head = (VULKAN_DIR / "vulkan-small-n.patch").read_text("utf-8").split("\ndiff --git ")[0]
    assert pin["tag"] in head and env["LLAMA_COMMIT"] in head
    official = json.loads(OFFICIAL_CUDA.read_text("utf-8"))
    assert official["tag"] == pin["tag"] and official["base_url"] == pin["base_url"]
    assert official["file"].startswith(f"llama-{pin['tag']}-bin-win-cuda-") and official["file"].endswith("-x64.zip")
    assert isinstance(official["bytes"], int) and re.fullmatch(r"[0-9a-f]{64}", official["sha256"])
    cuda = json.loads((BUILD_DIR / "cuda-windows-x86_64.json").read_text("utf-8"))
    pinned_cuda = re.search(r"cuda-(\d+\.\d+)", official["file"]).group(1)
    assert cuda["toolkit"] == pinned_cuda, "the official package's CUDA and the build's differ"
    assert f"\\CUDA\\v{pinned_cuda}\n" in WORKFLOW.read_text("utf-8")
    # (Linux's CUDA build of the same release is of the same CUDA)
    assert f"cuda-{pinned_cuda}-x64" in pin["systems"]["linux-x64"]["variants"]["cuda"][0]["file"]
    # (no other release or CUDA named in the build's files; a __pycache__ the tests leave there is none of them)
    for path in [WORKFLOW, *(p for p in BUILD_DIR.iterdir() if p.is_file())]:
        text = path.read_text("utf-8")
        assert set(re.findall(r"(?i)\bcuda[ _\\-]?v?(\d+\.\d+)", text)) <= {pinned_cuda}, path.name
        assert set(re.findall(r"\bb(\d{4,6})\b", text)) <= {pin["tag"][1:]}, path.name
    for name, entry in pin.get(llama_server.BUILDS_KEY, {}).items():
        assert re.fullmatch(r"b\d+", entry["tag"]) and int(entry["tag"][1:]) <= int(pin["tag"][1:]), name
        assert entry["file"] == BUILD_ZIPS[name].format(tag=entry["tag"])
        assert re.fullmatch(re.escape(setup_models.ENGINE_BUILD_HOST) + r"v\d+\.\d+\.\d+/" + re.escape(entry["file"]),
                            entry["url"])
    # since 2.13.0 the one build installed is the Vulkan build's DLL, for every computer that gets the Vulkan build
    assert set(pin.get(llama_server.BUILDS_KEY, {})) == {llama_server.BUILD_VULKAN}


def _vulkan_pack(monkeypatch):
    """The Vulkan build's pack.py, loaded without writing bytecode beside it (tests/test_engine_vulkan.py holds that
    folder to its own files)."""
    import importlib.util

    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    spec = importlib.util.spec_from_file_location("vulkan_pack", VULKAN_DIR / "pack.py")
    pack = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pack)
    return pack


def test_the_pinned_vulkan_build_is_for_every_gpu_and_names_its_own_release_s_zip(monkeypatch):
    """engine-pin.json's gpu_builds.vulkan: ggml-vulkan.dll over the Vulkan build, for every computer that gets it
    (``gpus`` "all", no list of GPUs), its ZIP as the Vulkan build's pack.py names it, at the release of the version
    that first pinned it (pyproject.toml's or an earlier one)."""
    pin = setup_models.read_engine_pin(PIN)
    entry = pin[llama_server.BUILDS_KEY][llama_server.BUILD_VULKAN]
    assert (entry["variant"], entry["dll"], entry["gpus"]) == ("vulkan", "ggml-vulkan.dll", llama_server.BUILD_ALL_GPUS)
    assert "compute_cap" not in entry and "names" not in entry
    assert entry["tag"] == pin["tag"]
    pack = _vulkan_pack(monkeypatch)
    assert entry["file"] == pack.zip_name(pin["tag"]) and pack.PATCHED == entry["dll"]
    version = re.search(r'(?m)^version = "([^"]+)"$', (ROOT / "pyproject.toml").read_text("utf-8")).group(1)
    found = re.fullmatch(re.escape(setup_models.ENGINE_BUILD_HOST) + r"v(\d+\.\d+\.\d+)/" + re.escape(entry["file"]),
                         entry["url"])
    assert found, entry["url"]  # (a later version with the same file goes on naming the release that has it)
    pinned, now = (tuple(int(n) for n in v.split(".")) for v in (found.group(1), version))
    assert pinned <= now
    assert llama_server.build_fits(entry, []) and llama_server.build_fits(entry, [("NVIDIA GeForce RTX 4060", "8.9")])
    assert llama_server.build_name_fits(entry, "AMD Radeon RX 7600")


def test_the_pinned_builds_hold_no_placeholder():
    """FAILS ON PURPOSE while engine-pin.json's gpu_builds.vulkan holds the placeholders written before the build's run
    (a ``placeholder`` field, ``bytes`` 1, SHA-256 of zeros): fill ``bytes``, ``sha256`` and ``dll_sha256`` from
    BUILD-INFO.txt of engine-vulkan.yml's run and delete the ``placeholder`` line. (Until then no installation takes the
    build - `setup_models.engine_build`, Select-EngineBuild - and tools/version_check.py fails too.)"""
    pin = setup_models.read_engine_pin(PIN)
    held = [name for name, entry in pin.get(llama_server.BUILDS_KEY, {}).items() if setup_models.build_placeholder(entry)]
    assert held == [], f"engine-pin.json's gpu_builds still hold placeholders: {held}"
    for name, entry in pin.get(llama_server.BUILDS_KEY, {}).items():
        assert entry["bytes"] > 1_000_000, name  # (a DLL of megabytes: not a placeholder's 1)


def test_the_checkout_s_build_of_another_release_is_never_taken(monkeypatch):
    """A build the pin names for another release than its own (the build of the release before, kept in the pin until
    the build of the new one is made and released), or one that still holds placeholders, is never taken, on a
    computer it is for: not by setup_models.py (`engine_build`: the release's own file stays), not by install.ps1
    (Select-EngineBuild); nor by the app's look at the pin (`pinned_builds`) where its release is another. With the
    pin's build of its own release, all of them take it."""
    pin = setup_models.read_engine_pin(PIN)
    gtx = [("NVIDIA GeForce GTX 1660 Ti", "7.5")]
    monkeypatch.setattr(llama_server.osys, "family", lambda: llama_server.osys.WINDOWS)
    for name, entry in pin.get(llama_server.BUILDS_KEY, {}).items():
        current = entry["tag"] == pin["tag"]
        taken = current and not setup_models.build_placeholder(entry)
        assert llama_server.build_fits(entry, gtx)
        assert (setup_models.engine_build(pin, name, entry["variant"]) is not None) == taken, name
        assert (name in llama_server.pinned_builds(ROOT)) == current, name
        if SHELLS:
            command = _functions("ConvertTo-NvidiaGpu", "Test-EngineBuildFits", "Select-EngineBuild",
                                 "Test-EngineBuildPlaceholder", "Get-JsonField") + (
                f"$pin = Get-Content -LiteralPath '{PIN}' -Raw | ConvertFrom-Json; "
                f"$g = @(ConvertTo-NvidiaGpu '{_line(*gtx[0])}'); "
                f"Write-Output ('chosen|' + (Select-EngineBuild $pin '{entry['variant']}' $g));")
            r = _ps(command)
            assert r.returncode == 0, r.stderr
            assert f"chosen|{name if taken else ''}" in r.stdout.splitlines(), r.stdout


def test_the_patch_changes_ggml_cuda_alone_reads_no_environment_and_stays_lf():
    data = (BUILD_DIR / "tu11x.patch").read_bytes()
    assert b"\r" not in data and data.isascii()
    text = data.decode("ascii")
    paths = re.findall(r"(?m)^diff --git a/(\S+) b/\1$", text)
    assert paths and all(p.startswith("ggml/src/ggml-cuda/") for p in paths)
    added = [line[1:] for line in text.splitlines() if line.startswith("+") and not line.startswith("+++")]
    assert not [line for line in added if "getenv" in line or "GGML_CUDA_PROF" in line or "TRIAL" in line]
    assert "ggml/src/ggml-cuda/tu11x.cu" in paths and "ggml/src/ggml-cuda/tu11x.cuh" in paths
    rule = "".join(line for line in added if "GGML_CUDA_TU11X_MAX_SM" in line or "GGML_CUDA_CC_TURING &&" in line)
    assert "#define GGML_CUDA_TU11X_MAX_SM   24" in rule and "cc == GGML_CUDA_CC_TURING && nsm <=" in rule
    attributes = (ROOT / ".gitattributes").read_text("utf-8")
    assert ".github/engine-tu11x/*.patch text eol=lf" in attributes


def test_the_cuda_parts_are_nvidia_s_each_with_its_size_and_sha256():
    cuda = json.loads((BUILD_DIR / "cuda-windows-x86_64.json").read_text("utf-8"))
    assert cuda["base_url"] == "https://developer.download.nvidia.com/compute/cuda/redist/"
    names = [c["name"] for c in cuda["components"]]
    assert {"cuda_nvcc", "cuda_cudart", "libcublas", "cuda_cuobjdump"} <= set(names) and len(names) == len(set(names))
    for c in cuda["components"]:
        assert re.fullmatch(r"[0-9a-f]{64}", c["sha256"]) and isinstance(c["size"], int) and c["size"] > 0
        assert c["path"].startswith(c["name"] + "/windows-x86_64/") and c["path"].endswith(".zip")


def _load_workflow() -> dict:
    yaml = pytest.importorskip("yaml")
    return yaml.safe_load(WORKFLOW.read_text("utf-8"))


def test_the_workflow_builds_twice_compares_and_attests_only_when_asked():
    wf = _load_workflow()
    on = wf.get("on", wf.get(True))
    assert on["push"] == {"branches": ["ci/**"]} and "workflow_dispatch" in on and "pull_request" not in on
    assert wf["permissions"] == {"contents": "read"}
    assert "${{ github.ref }}" in wf["concurrency"]["group"]
    jobs = wf["jobs"]
    assert set(jobs) == {"gate", "build", "compare", "attest"}
    gate = jobs["gate"]
    # (a push whose message has no "[tu11x]" anywhere starts no runner; gate.py reads the markers that end it)
    assert gate["if"] == ("github.event_name == 'workflow_dispatch' || "
                          "contains(github.event.head_commit.message, '[tu11x]')")
    assert gate["outputs"] == {"build": "${{ steps.gate.outputs.build }}",
                               "attest": "${{ steps.gate.outputs.attest }}"}
    step = [s for s in gate["steps"] if s.get("id") == "gate"][0]
    assert step["run"] == "python3 .github/engine-tu11x/gate.py"  # (the message in the environment, not the script)
    assert step["env"] == {"EVENT": "${{ github.event_name }}", "MESSAGE": "${{ github.event.head_commit.message }}",
                           "ATTEST": "${{ inputs.attest }}"}
    assert "permissions" not in gate
    for name in ("build", "compare"):
        assert jobs[name]["if"] == "needs.gate.outputs.build == 'true'", name
        assert "permissions" not in jobs[name], name
    assert jobs["build"]["runs-on"] == "windows-2022" and jobs["build"]["strategy"]["matrix"]["leg"] == ["a", "b"]
    assert jobs["build"]["needs"] == "gate" and jobs["compare"]["needs"] == ["gate", "build"]
    attest = jobs["attest"]
    assert attest["needs"] == ["gate", "build", "compare"] and attest["if"] == "needs.gate.outputs.attest == 'true'"
    assert attest["permissions"] == {"contents": "read", "id-token": "write", "attestations": "write"}
    assert "head_commit" not in str(attest)
    assert [s["uses"].split("@")[0] for s in attest["steps"] if "uses" in s] == [
        "actions/download-artifact", "actions/attest-build-provenance"]
    text = WORKFLOW.read_text("utf-8")
    assert "actions/cache" not in text and "[caches]" not in text and "MAKE_CACHES" not in text
    build_steps = " ".join(str(s.get("run", "")) for s in jobs["build"]["steps"])
    assert "build.ps1" in build_steps and "pack.py" in build_steps and "check.ps1" in build_steps
    assert "compare.py" in " ".join(str(s.get("run", "")) for s in jobs["compare"]["steps"])


def _gate():
    import importlib.util

    spec = importlib.util.spec_from_file_location("tu11x_gate", BUILD_DIR / "gate.py")
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)
    return gate


# (the head commit's message, the input by hand) -> builds, attests
MENTIONED = ("TASlation's build ... Its jobs run by hand or for a push to a ci/ branch whose head commit says [tu11x]; "
             "artifact attestation only with [attest] or the input by hand (that job alone has id-token and "
             "attestations write).\n\nTests: tests/test_engine_build.py.")
GATE = {
    (MENTIONED + " [wayland] [caches] [tu11x]", None): (True, False),  # (782e2323's: it attested by a mention)
    (MENTIONED + " [wayland] [caches]", None): (False, False),
    (MENTIONED, None): (False, False),
    ("Rebuilt from the new release. [wayland] [caches] [tu11x] [attest]", None): (True, True),
    ("Rebuilt from the new release. [attest] [tu11x]", None): (True, True),
    ("Rebuilt from the new release. [tu11x]\n", None): (True, False),
    ("Rebuilt from the new release.\n\n[wayland] [tu11x]", None): (True, False),
    ("Rebuilt from the new release. [attest]", None): (False, False),
    ("Rebuilt from the new release. [TU11X]", None): (False, False),
    ("A marker, [tu11x], named in passing. [wayland] [caches]", None): (False, False),
    ("Rebuilt [tu11x] [attest] in passing, then more words.", None): (False, False),
    ("", None): (False, False),
    ("by hand", "true"): (True, True),
    ("by hand", "false"): (True, False),
    ("by hand", ""): (True, False),
}


def test_only_the_markers_that_end_the_message_or_the_input_by_hand_build_and_attest():
    gate = _gate()
    for (message, by_hand), (builds, attests) in GATE.items():
        event = "workflow_dispatch" if by_hand is not None else "push"
        assert gate.decide(event, message, by_hand or "") == {"build": builds, "attest": attests}, (message, by_hand)
    assert gate.decide("pull_request", "x [tu11x] [attest]") == {"build": False, "attest": False}
    assert gate.markers("Text. [wayland] [caches] [tu11x]") == ["wayland", "caches", "tu11x"]


def test_the_gate_writes_its_answer_for_the_jobs(tmp_path):
    out = tmp_path / "output"
    env = {**os.environ, "EVENT": "push", "MESSAGE": MENTIONED + " [wayland] [caches] [tu11x]", "ATTEST": "",
           "GITHUB_OUTPUT": str(out)}
    r = subprocess.run([sys.executable, "-I", str(BUILD_DIR / "gate.py")], env=env, capture_output=True, text=True,
                       timeout=60)
    assert r.returncode == 0, r.stderr
    assert out.read_text("utf-8") == "build=true\nattest=false\n"


def test_the_build_is_upstream_s_release_build_for_sm_75_with_brepro():
    text = (BUILD_DIR / "build.ps1").read_text("utf-8")
    for option in ("'-G', 'Ninja Multi-Config'", "'-DGGML_BACKEND_DL=ON'", "'-DGGML_NATIVE=OFF'", "'-DGGML_CPU=OFF'",
                   "'-DGGML_CUDA=ON'", "'-DCMAKE_CUDA_ARCHITECTURES=75'", "--target ggml-cuda"):
        assert option in text, option
    for flag in ("$env:CFLAGS = '/Brepro'", "$env:CXXFLAGS = '/Brepro'", "$env:CUDAFLAGS = '-Xcompiler=/Brepro'",
                 "$env:LDFLAGS = '/Brepro'"):
        assert flag in text, flag
    assert "git -C $source apply --verbose $patch" in text and "-ne $Tree" in text


def test_the_zip_is_the_same_bytes_for_the_same_files(tmp_path):
    import importlib.util

    spec = importlib.util.spec_from_file_location("tu11x_pack", BUILD_DIR / "pack.py")
    pack = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pack)
    entries = [(name, data) for name, data in BUILD_FILES.items()]
    pack.write_zip(tmp_path / "a.zip", entries)
    pack.write_zip(tmp_path / "b.zip", entries)
    assert (tmp_path / "a.zip").read_bytes() == (tmp_path / "b.zip").read_bytes()
    assert sorted(__import__("zipfile").ZipFile(tmp_path / "a.zip").namelist()) == sorted(
        setup_models.build_files("ggml-cuda.dll"))
    assert pack.zip_name("b1") == "taslation-ggml-cuda-b1-tu11x.zip"


# ---- since 2.13.0: the Vulkan build's ggml-vulkan.dll, for every computer that gets the Vulkan build


VULKAN_DLL = b"MZ small-n vulkan"
VULKAN_BUILD_FILES = {"ggml-vulkan.dll": VULKAN_DLL, "LICENSE-llama.cpp.txt": b"MIT", "TASLATION-BUILD.txt": b"notice"}


def _with_vulkan_build(release, **change) -> dict:
    """The fake release's pin with TASlation's ggml-vulkan.dll for every GPU (``gpus`` "all")."""
    name = "taslation-ggml-vulkan-b1-small-n.zip"
    data = _zip(release.app.parent / "release" / name, VULKAN_BUILD_FILES)
    url = setup_models.ENGINE_BUILD_HOST + "v9.9.9/" + name
    release.served[url] = data
    entry = {"variant": "vulkan", "tag": release.pin["tag"], "file": name, "url": url, "bytes": len(data),
             "sha256": hashlib.sha256(data).hexdigest(), "dll": "ggml-vulkan.dll",
             "dll_sha256": hashlib.sha256(VULKAN_DLL).hexdigest(), "gpus": llama_server.BUILD_ALL_GPUS, **change}
    release.pin[llama_server.BUILDS_KEY] = {"vulkan": entry}
    release.write_pin()
    return entry


@pytest.mark.skipif(not SHELLS, reason="neither powershell nor pwsh is installed")
def test_install_ps1_takes_a_build_for_every_gpu_on_any_computer_of_its_variant_and_never_a_placeholder(tmp_path):
    """Select-EngineBuild with a build whose gpus is "all": taken for the Vulkan build whatever NVIDIA GPUs nvidia-smi
    lists (none: an AMD or Intel GPU), never for another variant, and never while it holds a placeholder; and
    Select-EngineVariant gives the Vulkan build to an NVIDIA GPU too (one translation program for every GPU)."""
    entry = {"variant": "vulkan", "tag": "b1", "gpus": "all", "sha256": "a" * 64, "dll_sha256": "b" * 64}
    pins = {"pin": {"tag": "b1", "variants": {"vulkan": [], "cpu": []}, llama_server.BUILDS_KEY: {"vulkan": entry}},
            "zeros": {"tag": "b1", "variants": {"vulkan": [], "cpu": []},
                      llama_server.BUILDS_KEY: {"vulkan": {**entry, "sha256": "0" * 64}}},
            "marked": {"tag": "b1", "variants": {"vulkan": [], "cpu": []},
                       llama_server.BUILDS_KEY: {"vulkan": {**entry, "placeholder": "fill me"}}}}
    command = _functions("ConvertTo-NvidiaGpu", "Test-EngineBuildFits", "Select-EngineBuild",
                         "Test-EngineBuildPlaceholder", "Get-JsonField", "Select-EngineVariant")
    for key, pin in pins.items():
        (tmp_path / f"{key}.json").write_text(json.dumps(pin), "utf-8")
        command += f"${key} = Get-Content -LiteralPath '{tmp_path / (key + '.json')}' -Raw | ConvertFrom-Json; "
    command += (f"$g = @(ConvertTo-NvidiaGpu '{_line('NVIDIA GeForce RTX 3060', '8.6')}'); "
                "Write-Output ('nvidia|' + (Select-EngineBuild $pin 'vulkan' $g) + '|' + (Select-EngineBuild $pin 'cpu' $g)"
                " + '|' + (Select-EngineBuild $zeros 'vulkan' $g) + '|' + (Select-EngineBuild $marked 'vulkan' $g)); "
                "Write-Output ('none|' + (Select-EngineBuild $pin 'vulkan' @())); "
                "$n = Select-EngineVariant ([pscustomobject]@{ Name = 'NVIDIA GeForce GTX 1660 Ti' }) $null; "
                "$a = Select-EngineVariant $null ([pscustomobject]@{ Maker = 'AMD'; Name = 'AMD Radeon RX 7600' }); "
                "$c = Select-EngineVariant $null $null; "
                "Write-Output ('variants|' + $n.Variant + '|' + $n.Maker + '|' + $a.Variant + '|' + $c.Variant);")
    r = _ps(command)
    assert r.returncode == 0, r.stderr
    got = {line.split("|")[0]: line.split("|")[1:] for line in r.stdout.splitlines() if "|" in line}
    assert got["nvidia"] == ["vulkan", "", "", ""]
    assert got["none"] == ["vulkan"]
    assert got["variants"] == ["vulkan", "NVIDIA", "vulkan", "cpu"]


def test_install_ps1_offers_no_cuda_build_of_the_translation_program():
    text = (ROOT / "install.ps1").read_text("ascii")
    assert "Variant = 'cuda'" not in text
    assert "if ($NvidiaGpu) { return [pscustomobject]@{ Variant = 'vulkan'; Maker = 'NVIDIA'; Gpu = $NvidiaGpu.Name } }" in text
    # an engine of a build the pin no longer names is not kept for update.cmd -Back: its files go
    assert "$engineDropped = $engine.Exe -and $engine.Variant -and (@(Get-EngineFiles $pin $engine.Variant).Count -eq 0)" in text
    assert "-not $engineDropped) {\r\n    $engineArgs += @('--engine-keep', $PreviousEngine)" in text.replace("\r\n", "\n").replace("\n", "\r\n")


@WINDOWS_BUILDS
def test_the_vulkan_build_s_dll_is_put_over_the_release_for_any_gpu(release, capsys):
    entry = _with_vulkan_build(release)
    assert setup_models.install_engine("vulkan", release.app, build="vulkan") == 0
    assert release.asked == [BASE + "llama-b1-bin-win-vulkan-x64.zip", entry["url"]]
    assert (release.engine / "ggml-vulkan.dll").read_bytes() == VULKAN_DLL
    assert (release.engine / "TASLATION-BUILD.txt").read_bytes() == b"notice"
    assert setup_models.engine_stamp(release.engine)["build"]["name"] == "vulkan"
    assert "ggml-vulkan.dll is TASlation's build for this GPU now; the other files are llama.cpp's release b1." in \
        capsys.readouterr().out
    exe = llama_server.find_engine(release.app)
    assert llama_server.backend_build(exe, release.app) == ("vulkan", "b1")
    assert cli.backend_lines(exe, release.app, gpu="AMD Radeon RX 7600") == [
        f"  ggml-vulkan.dll: TASlation's build for {cli.BUILD_GPUS['vulkan']} (llama.cpp b1 with TASlation's "
        "vulkan-small-n.patch); every other file is llama.cpp's official release"]
    (release.engine / "ggml-vulkan.dll").write_bytes(b"MZ something else")
    assert cli.backend_lines(exe, release.app, gpu=None or "NVIDIA GeForce GTX 1660 Ti") == [
        f"  ggml-vulkan.dll: not the file the installer put there (not TASlation's build vulkan) -> run "
        f"{cli.installer()} again"]


@WINDOWS_BUILDS
def test_doctor_names_the_vulkan_release_s_own_file(release):
    assert setup_models.install_engine("vulkan", release.app) == 0
    exe = llama_server.find_engine(release.app)
    assert cli.backend_lines(exe, release.app, gpu="NVIDIA GeForce GTX 1660 Ti") == [
        "  ggml-vulkan.dll: llama.cpp's official build (release b1)"]


@WINDOWS_BUILDS
def test_a_build_with_placeholders_is_never_installed(release, capsys):
    entry = _with_vulkan_build(release, placeholder="fill bytes, sha256 and dll_sha256", sha256="0" * 64)
    assert setup_models.install_engine("vulkan", release.app, build="vulkan") == 0
    assert entry["url"] not in release.asked
    assert (release.engine / "ggml-vulkan.dll").read_bytes() == b"vulkan"  # (the release's own)
    assert "build" not in setup_models.engine_stamp(release.engine)
    out = capsys.readouterr().out
    assert ("TASlation's build of ggml-vulkan.dll for this GPU was not installed (engine-pin.json holds placeholders "
            "for the build 'vulkan')") in out


@pytest.mark.parametrize("change", [{"names": NAMES}, {"compute_cap": "7.5"}, {"gpus": "some"}, {"gpus": True}])
def test_a_build_for_every_gpu_holds_no_list_of_gpus(release, change):
    entry = _with_vulkan_build(release)
    entry.update(change)
    release.write_pin()
    with pytest.raises(ValueError, match="gpu_builds"):
        setup_models.read_engine_pin(release.app / setup_models.ENGINE_PIN)


def test_the_vulkan_build_s_zip_is_the_same_bytes_for_the_same_files_and_named_for_its_release(tmp_path, monkeypatch):
    import zipfile

    pack = _vulkan_pack(monkeypatch)
    entries = list(VULKAN_BUILD_FILES.items())
    pack.write_zip(tmp_path / "a.zip", entries)
    pack.write_zip(tmp_path / "b.zip", entries)
    assert (tmp_path / "a.zip").read_bytes() == (tmp_path / "b.zip").read_bytes()
    assert sorted(zipfile.ZipFile(tmp_path / "a.zip").namelist()) == sorted(setup_models.build_files("ggml-vulkan.dll"))
    assert pack.zip_name("b1") == "taslation-ggml-vulkan-b1-small-n.zip"
    assert (pack.PATCHED, pack.LICENCE, pack.NOTICE) == setup_models.build_files("ggml-vulkan.dll")
