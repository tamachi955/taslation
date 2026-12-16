""".github/workflows/vc-runtime-check.yml, install.cmd on a Windows runner from which Microsoft's C++ runtime was taken
off first, and its helpers: when it runs (by hand, weekly, a push to a ci/install- branch) with read-only rights, the
order of its steps (the runtime taken off, a run nobody answers, PyTorch failing without it, the installation ended
once PyTorch is in place, PyTorch working with it), where the licences are agreed, that the lines it looks for are
install.ps1's own and that it installs PyTorch as install.ps1 does (pip's cache serves the second); and
runtime-imports.py, run here on made-up DLLs. Nothing here runs the workflow; GitHub's ZIP has no .github, so a copy
unpacked from it skips these.
"""

from __future__ import annotations

import ast
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github" / "workflows" / "vc-runtime-check.yml"
HELPERS = ROOT / ".github" / "install-check"
NAME = "Microsoft Visual C++ v14 Redistributable (x64)"

pytestmark = pytest.mark.skipif(not WORKFLOW.is_file(), reason="no .github here (GitHub's ZIP leaves it out)")


def _workflow() -> dict:
    yaml = pytest.importorskip("yaml")
    return yaml.safe_load(WORKFLOW.read_text("utf-8"))


def _steps() -> list[dict]:
    return _workflow()["jobs"]["vc-runtime"]["steps"]


def _step(name_part: str) -> dict:
    found = [s for s in _steps() if name_part in s.get("name", "")]
    assert len(found) == 1, name_part
    return found[0]


def _install_ps1() -> str:
    return (ROOT / "install.ps1").read_text("ascii")


def test_it_runs_by_hand_weekly_and_on_a_ci_install_branch_with_read_only_rights():
    wf = _workflow()
    on = wf.get("on", wf.get(True))  # (YAML 1.1 reads the key `on` as true)
    assert on == {"schedule": [{"cron": "0 23 * * 0"}], "workflow_dispatch": None, "push": {"branches": ["ci/install-**"]}}
    assert wf["permissions"] == {"contents": "read"}
    assert "${{ github.ref }}" in wf["concurrency"]["group"] and wf["concurrency"]["cancel-in-progress"] is True
    assert list(wf["jobs"]) == ["vc-runtime"]
    job = wf["jobs"]["vc-runtime"]
    assert job["runs-on"] == "windows-2025"  # (the image with winget)
    assert 15 <= job["timeout-minutes"] <= 60
    assert job["defaults"]["run"]["shell"] == "pwsh"
    text = WORKFLOW.read_text("utf-8")
    assert "secrets." not in text and "pull_request" not in text
    assert all(b < 128 for b in WORKFLOW.read_bytes())
    steps = _steps()
    assert steps[0]["uses"].startswith("actions/checkout@") and steps[0]["with"]["persist-credentials"] is False
    # GitHub's own actions only, and no cache: setup-python's neither (the runner's Python serves, as install.ps1
    # finds it)
    uses = [s["uses"] for s in steps if "uses" in s]
    assert all(u.split("/")[0] == "actions" for u in uses) and not any(u.startswith("actions/cache") for u in uses)
    assert not any(u.startswith("actions/setup-python") for u in uses)


def test_the_steps_take_the_runtime_off_before_any_run_and_end_the_installation_once_pytorch_is_there():
    names = [s.get("name", "") for s in _steps()]
    order = ["Unpack the repository twice", "Make sure the installer has winget", "Take Microsoft's C++ runtime off",
             "A run nobody answers stops at the question", "Without the runtime PyTorch does not start",
             "Install TASlation (install.cmd -Yes)", "With the runtime PyTorch starts", "Job summary",
             "Keep the console output"]
    places = [next(i for i, n in enumerate(names) if n.startswith(part)) for part in order]
    assert places == sorted(places)
    for name in ("Job summary", "Keep the console output"):
        assert _step(name)["if"] == "${{ always() }}"
    assert _step("Keep the console output")["with"]["path"] == "${{ runner.temp }}/install-check/"
    install = _step("Install TASlation")
    assert "Invoke-Lines $env:INSTALL_DIR (Join-Path $env:INSTALL_DIR 'install.cmd') '-Yes' $log '^\\[4/7\\] '" in install["run"]
    assert 5 <= install["timeout-minutes"] <= 30
    # every step after the runtime is off runs on the PATH without the runner's copies of it
    for name in ("A run nobody answers", "Without the runtime", "Install TASlation", "With the runtime"):
        assert "Use-CleanPath" in _step(name)["run"], name
    # the runtime's packages and files: the x64 runtime's own DLLs, never .NET Framework's *_clr0400.dll copies
    helpers = (HELPERS / "vc-runtime.ps1").read_text("ascii")
    pattern = re.search(r"^\$VcPackageDll = '([^']+)'", helpers, re.M).group(1)
    for kept in ("msvcp140_clr0400.dll", "vcruntime140_clr0400.dll", "msvcp120.dll", "ucrtbase.dll"):
        assert not re.match(pattern, kept, re.I), kept
    for gone in ("msvcp140.dll", "msvcp140_atomic_wait.dll", "vcruntime140_threads.dll", "concrt140.dll"):
        assert re.match(pattern, gone, re.I), gone
    assert "IGNOREDEPENDENCIES=ALL" in _step("Take Microsoft's C++ runtime off")["run"]


def test_steps_step_4_comes_after_pytorch_so_the_run_is_ended_before_any_model_is_downloaded():
    install = _install_ps1()
    starts = [install.index(f"Write-Step (T '{title}')") for title in
              ("Program files", "TASlation and its parts", "Reading model and fonts")]
    assert starts == sorted(starts)
    between = install[starts[0]:starts[1]]
    assert "Install-Torch $torchPlan" in between and "setup_models" not in between
    assert "'[{0}/{1}] {2}'" in install  # (the step's line the workflow ends the run at)


def test_the_licences_are_agreed_in_the_install_step_only_with_install_ps1s_exact_sentences():
    env_steps = [s for s in _steps() if "env" in s]
    assert [s["name"] for s in env_steps] == ["Install TASlation (install.cmd -Yes), ended once PyTorch is in place"]
    assert env_steps[0]["env"] == {"TASLATION_AGREE_OCR_LICENCE": "I agree to CC BY-NC-SA 4.0",
                                   "TASLATION_AGREE_PLAMO_LICENCE": "I agree to the PLaMo Community License"}
    install = _install_ps1()
    assert "'I agree to CC BY-NC-SA 4.0'" in install and "'I agree to the PLaMo Community License'" in install
    text = WORKFLOW.read_text("utf-8")
    assert "the repository owner has read these two licences and agrees to them" in text
    assert "before either model is downloaded" in text


def test_it_installs_pytorch_as_install_ps1_does_so_that_pip_s_cache_serves_the_installer():
    install = _install_ps1()
    index = re.search(r"^\$TorchCpuIndex = '([^']+)'", install, re.M).group(1)
    assert "@('-m', 'pip', 'install', '--disable-pip-version-check', 'torch', '--index-url', $TorchCpuIndex)" in install
    run = _step("Without the runtime PyTorch does not start")["run"]
    assert f"-m pip install --disable-pip-version-check --progress-bar off torch --index-url {index}" in run
    # the Python install.ps1 finds first (Find-BasePython): py -3, then python
    assert "foreach ($candidate in @(@('py', '-3'), @('python'), @($PythonUserExe)))" in install
    assert "foreach ($candidate in @(@('py', '-3'), @('python')))" in (HELPERS / "vc-runtime.ps1").read_text("ascii")


def test_the_lines_it_looks_for_are_install_ps1s_own():
    install = _install_ps1()
    texts = {
        "TASlation needs the {0}, and this computer does not have it.": f"TASlation needs the {NAME}, and this computer "
                                                                          "does not have it.",
        "Install the {0} now (about 19 MB to download; it stays after an uninstall)?": f"Install the {NAME} now (about 19 "
                                                                                       "MB to download; it stays after an "
                                                                                       "uninstall)?",
        "Installation stopped: TASlation cannot run without the {0}.": f"Installation stopped: TASlation cannot run "
                                                                       f"without the {NAME}.",
        "Installing the {0}: Windows asks for your permission.": f"Installing the {NAME}: Windows asks for your "
                                                                 "permission.",
        "{0} installed (version {1})": f"{NAME} installed (version",
        "Windows wants a restart to finish it: restart the computer when this installation has ended.": "Windows wants a "
                                                                                                         "restart",
    }
    workflow = WORKFLOW.read_text("utf-8").replace("${name}", NAME).replace("$name", NAME)
    for english, said in texts.items():
        assert f"(T '{english}')" in install.replace("''", "'"), english
        assert said in workflow, said
    assert f"$vcName = (T '{NAME}')" in install
    for line in ("Install it from https://aka.ms/vc14/vc_redist.x64.exe", "[Y/n] n (no console to ask)", "[Y/n] y (-Yes)",
                 "Nothing was installed. To install it later, run install.cmd again: it asks again.",
                 "No more questions.", "[3/7] Program files", "ok: program files ready"):
        assert line in workflow, line
    assert "$VcRuntimeUrl = 'https://aka.ms/vc14/vc_redist.x64.exe'" in install
    assert "(T 'Install it from {0}')" in install and "(T 'program files ready')" in install
    assert "(T '{0} {1} n (no console to ask)')" in install and "(T '{0} {1} y (-Yes)')" in install
    # the helpers' DLLs and install.ps1's limit as install.ps1 has them
    helpers = (HELPERS / "vc-runtime.ps1").read_text("ascii")
    listed = [re.findall(r"'([^']+)'", re.search(rf"^\${name} = @\(([^)]*)\)", text, re.M).group(1))
              for name, text in (("VcDlls", helpers), ("VcRuntimeDlls", install))]
    assert listed[0] == listed[1] and len(listed[0]) == 5
    assert re.search(r"^\$VcRuntimeMin = \[version\]'[\d.]+'", install, re.M)
    assert "(?m)^\\`$VcRuntimeMin = \\[version\\]'([\\d.]+)'" in helpers


def test_the_helpers_it_names_are_there_and_parse():
    text = WORKFLOW.read_text("utf-8")
    named = set(re.findall(r"\.github[/\\]install-check[/\\](\w[\w-]*\.\w+)", text))
    assert named == {"checks.ps1", "vc-runtime.ps1", "runtime-imports.py"}
    for name in named:
        path = HELPERS / name
        assert path.is_file() and all(b < 128 for b in path.read_bytes()), name
    ast.parse((HELPERS / "runtime-imports.py").read_text("utf-8"))


@pytest.mark.skipif(not shutil.which("pwsh"), reason="PowerShell 7 (the runner's shell) is not installed")
def test_every_step_and_the_helper_parse_in_powershell_7(tmp_path):
    scripts = [HELPERS / "vc-runtime.ps1"]
    for i, step in enumerate(_steps()):
        if "run" in step:
            scripts.append(tmp_path / f"step{i:02d}.ps1")
            scripts[-1].write_text(step["run"], "utf-8")
    command = "; ".join(
        f"$t = $null; $e = $null; $null = [System.Management.Automation.Language.Parser]::ParseFile('{p}', [ref]$t, "
        f"[ref]$e); foreach ($x in $e) {{ '{p.name}: ' + $x.Message + ' (line ' + $x.Extent.StartLineNumber + ')' }}"
        for p in scripts)
    r = subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", "-Command", command], capture_output=True, text=True,
                       timeout=120, stdin=subprocess.DEVNULL)
    assert r.returncode == 0 and r.stdout.strip() == "", r.stdout + r.stderr


# ---------------------------------------------------------------- runtime-imports.py on made-up DLLs


def _dll(linker: tuple[int, int], imported: list[str], delayed: list[str] = ()) -> bytes:
    """A 64-bit DLL's file as far as runtime-imports.py reads it: its headers (made by a linker of version *linker*),
    one section that holds the import table naming *imported* and the delayed one naming *delayed*."""
    data = bytearray(0x400)
    data[0:2] = b"MZ"
    data[0x3C:0x40] = (0x80).to_bytes(4, "little")
    data[0x80:0x84] = b"PE\0\0"
    data[0x84:0x86] = (0x8664).to_bytes(2, "little")
    data[0x86:0x88] = (1).to_bytes(2, "little")  # one section
    data[0x94:0x96] = (0xF0).to_bytes(2, "little")  # the optional header of PE32+
    opt = 0x98
    data[opt:opt + 2] = (0x20B).to_bytes(2, "little")
    data[opt + 2], data[opt + 3] = linker
    base, raw = 0x1000, 0x200  # the section: at this RVA, from this offset of the file
    section = opt + 0xF0
    data[section:section + 8] = b".idata\0\0"
    data[section + 8:section + 24] = b"".join(n.to_bytes(4, "little") for n in (0x200, base, 0x200, raw))
    names_at = 0x100  # (in the section)
    descriptors = []
    for i, name in enumerate([*imported, *delayed]):
        where = names_at + 0x20 * i
        data[raw + where:raw + where + len(name)] = name.encode()
        descriptors.append(base + where)
    imports, delays = 0x0, 0x60
    for i, rva in enumerate(descriptors[:len(imported)]):  # (20 bytes each, the name's RVA at 12; a zero one ends it)
        at = raw + imports + 20 * i + 12
        data[at:at + 4] = rva.to_bytes(4, "little")
    for i, rva in enumerate(descriptors[len(imported):]):  # (32 bytes each, the name's RVA at 4)
        at = raw + delays + 32 * i + 4
        data[at:at + 4] = rva.to_bytes(4, "little")
    directories = opt + 112
    data[directories + 8:directories + 12] = (base + imports).to_bytes(4, "little")
    if delayed:
        data[directories + 13 * 8:directories + 13 * 8 + 4] = (base + delays).to_bytes(4, "little")
    return bytes(data)


def _report(folder: Path) -> dict:
    r = subprocess.run([sys.executable, "-I", str(HELPERS / "runtime-imports.py"), str(folder)], capture_output=True,
                       text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_runtime_imports_names_each_dll_s_toolset_and_the_runtime_s_dlls_it_imports(tmp_path):
    (tmp_path / "torch_cpu.dll").write_bytes(_dll((14, 42), ["KERNEL32.dll", "MSVCP140.dll", "VCRUNTIME140.dll",
                                                             "vcruntime140_threads.dll"]))
    (tmp_path / "torch_python.dll").write_bytes(_dll((14, 44), ["msvcp140_atomic_wait.dll", "python313.dll"],
                                                     ["vcruntime140_1.dll"]))
    (tmp_path / "libiomp5md.dll").write_bytes(_dll((14, 0), ["KERNEL32.dll"]))  # (no runtime: its toolset not counted)
    (tmp_path / "notes.txt").write_text("not a DLL")
    (tmp_path / "broken.dll").write_text("not a DLL either")
    report = _report(tmp_path)
    assert report["files"]["torch_cpu.dll"] == {"linker": "14.42", "runtime": ["msvcp140.dll", "vcruntime140.dll",
                                                                               "vcruntime140_threads.dll"]}
    assert report["files"]["torch_python.dll"] == {"linker": "14.44", "runtime": ["msvcp140_atomic_wait.dll",
                                                                                  "vcruntime140_1.dll (delayed)"]}
    assert report["files"]["libiomp5md.dll"] == {"linker": "14.0", "runtime": []}
    assert "error" in report["files"]["broken.dll"] and "notes.txt" not in report["files"]
    assert report["runtime_dlls"] == ["msvcp140.dll", "msvcp140_atomic_wait.dll", "vcruntime140.dll",
                                      "vcruntime140_1.dll", "vcruntime140_threads.dll"]
    assert report["newest_linker_of_runtime_users"] == "14.44"


@pytest.mark.skipif(not (Path(sys.prefix) / "Lib" / "site-packages" / "torch" / "lib" / "torch_cpu.dll").is_file(),
                    reason="no PyTorch for Windows in this environment")
def test_runtime_imports_reads_pytorch_s_own_dlls_as_install_ps1_counts_them():
    """This environment's PyTorch (Windows): the DLLs install.ps1 looks for are the ones it imports of the runtime,
    and its toolset is not newer than install.ps1's limit unless install.ps1 raises the limit for it."""
    report = _report(Path(sys.prefix) / "Lib" / "site-packages" / "torch" / "lib")
    install = _install_ps1()
    dlls = re.findall(r"'([^']+)'", re.search(r"^\$VcRuntimeDlls = @\((.*?)\)", install, re.M | re.S).group(1))
    assert set(report["runtime_dlls"]) <= set(dlls)
    assert "vcruntime140_threads.dll" in report["files"]["torch_cpu.dll"]["runtime"]
    assert "msvcp140_atomic_wait.dll" in report["files"]["torch_python.dll"]["runtime"]
