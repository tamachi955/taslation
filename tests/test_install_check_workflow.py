""".github/workflows/install-check.yml, the install check on a fresh Windows runner (the job "install-check") and on a
fresh Linux and macOS runner (the job "install-sh"), and its helpers: what it may do (started by hand or weekly,
read-only rights), where the licences are agreed (one step a job, install.ps1's exact sentences, the owner's agreement
written beside them), that the installed program runs in the install folder, that nothing in it is a CUDA build, and
that the lines it looks for are the scripts' own; and checks.py, the Linux and macOS job's helper, run here on made-up
input. Nothing here runs the workflow; GitHub's ZIP has no .github, so a copy unpacked from it skips these.
"""

from __future__ import annotations

import ast
import json
import re
import shutil
import subprocess
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github" / "workflows" / "install-check.yml"
HELPERS = ROOT / ".github" / "install-check"

pytestmark = pytest.mark.skipif(not WORKFLOW.is_file(), reason="no .github here (GitHub's ZIP leaves it out)")


def _workflow() -> dict:
    yaml = pytest.importorskip("yaml")
    return yaml.safe_load(WORKFLOW.read_text("utf-8"))


def _steps(job: str = "install-check") -> list[dict]:
    return _workflow()["jobs"][job]["steps"]


def _step(name_part: str, job: str = "install-check") -> tuple[int, dict]:
    found = [(i, s) for i, s in enumerate(_steps(job)) if name_part in s.get("name", "")]
    assert len(found) == 1, name_part
    return found[0]


def _unix_step(name_part: str) -> dict:
    return _step(name_part, "install-sh")[1]


def _install_ps1(name: str) -> str:
    m = re.search(r"^\$" + name + r" = '([^']+)'", (ROOT / "install.ps1").read_text("ascii"), re.M)
    assert m, name
    return m.group(1)


def test_it_is_started_by_hand_or_weekly_and_may_only_read_the_repository():
    wf = _workflow()
    on = wf.get("on", wf.get(True))  # (YAML 1.1 reads the key `on` as true)
    assert sorted(on) == ["schedule", "workflow_dispatch"]  # never a push or a pull request: it downloads 5 GB
    assert on["schedule"] == [{"cron": "0 22 * * 0"}]  # once a week
    assert "if (-not $hide) { $hide = 'true' }" in (ROOT / ".github/workflows/install-check.yml").read_text("utf-8")
    assert wf["permissions"] == {"contents": "read"}
    assert list(wf["jobs"]) == ["install-check", "install-sh"]
    job = wf["jobs"]["install-check"]
    assert job["runs-on"] == "windows-2025"  # (the image with winget)
    assert 30 <= job["timeout-minutes"] <= 120
    assert job["defaults"]["run"]["shell"] == "pwsh"
    text = WORKFLOW.read_text("utf-8")
    assert "secrets." not in text and "pull_request" not in text
    checkout = _steps()[0]
    assert checkout["uses"].startswith("actions/checkout@") and checkout["with"]["persist-credentials"] is False
    # actions of GitHub's own only, and no cache: every run downloads what a person's install downloads
    for name in wf["jobs"]:
        uses = [s["uses"] for s in _steps(name) if "uses" in s]
        assert all(u.split("/")[0] == "actions" for u in uses), name
        assert not any(u.startswith("actions/cache") for u in uses), name


def test_the_licences_are_agreed_in_the_install_step_only_with_install_ps1s_exact_sentences():
    ocr, plamo = _install_ps1("OcrConsentVar"), _install_ps1("PlamoConsentVar")
    assert (ocr, plamo) == ("TASLATION_AGREE_OCR_LICENCE", "TASLATION_AGREE_PLAMO_LICENCE")
    wf = _workflow()
    assert "env" not in wf and "env" not in wf["jobs"]["install-check"]  # (no other step has them)
    with_consent = [s for s in _steps() if ocr in (s.get("env") or {}) or plamo in (s.get("env") or {})]
    _i, install = _step("(install.cmd -Yes)")
    assert with_consent == [install]
    assert install["env"][ocr] == _install_ps1("OcrConsentText") == "I agree to CC BY-NC-SA 4.0"
    assert install["env"][plamo] == _install_ps1("PlamoConsentText") == "I agree to the PLaMo Community License"
    assert re.search(r"^\s*& \.\\install\.cmd -Yes 2>&1 \|", install["run"], re.M)
    assert install["working-directory"] == "${{ env.INSTALL_DIR }}"
    # whose agreement it is, for what use, and which licences, right above the sentences
    text = WORKFLOW.read_text("utf-8")
    above = text[:text.index(f"{ocr}: ")]
    above = above[above.rindex("env:"):]
    assert "The repository owner has read the two licences below and agrees to them" in above
    assert "non-commercial" in above
    assert "https://creativecommons.org/licenses/by-nc-sa/4.0/" in above
    assert "https://plamo.preferredai.jp/info/plamo-community-license-en" in above


def test_the_installed_program_runs_in_the_install_folder():
    # `python -m taslation` takes the package from the folder it runs in: never the checkout's
    for step in _steps():
        run = step.get("run", "")
        if "$VenvPy" in run or "uninstall.cmd" in run:
            assert ("Set-Location -LiteralPath $InstallDir" in run
                    or step.get("working-directory") == "${{ env.INSTALL_DIR }}"), step["name"]
    helper = (HELPERS / "translate-page.py").read_text("utf-8")
    assert "cwd=install_dir" in helper and "sys.prefix == sys.base_prefix" in helper


def test_the_steps_run_in_an_order_that_shows_what_the_install_left_running():
    # what the install left (no translation program running, no Ollama, nothing set for the user) is looked at before
    # anything of TASlation starts the translation program; the server TASlation starts is looked at while it holds
    # it; and the uninstall comes last
    order = [_step(n)[0] for n in ("(install.cmd -Yes)", "Check what the installer made", "taslation doctor",
                                   "prompt cache", "Translate a synthetic test page", "-DryRun", "uninstall.cmd -Yes",
                                   "Job summary", "Keep the console output")]
    assert order == sorted(order)
    made = _step("Check what the installer made")[1]["run"]
    for check in ("'no process of the translation program is left running after the install'",
                  "'and no record names a server TASlation started'", "'the installer installed no Ollama'",
                  "'LLAMA_ARG_CACHE_RAM is not set for this user (HKCU\\Environment)'",
                  "'no marker .cache-ram-by-install'", "'no marker .kv-cache-by-install'"):
        assert check in made, check
    # the release and build engine-pin.json names (the CPU build: a runner has no NVIDIA GPU), and its licence files
    assert "(Join-Path $InstallDir 'engine-pin.json')" in made and "$stamp['variant'] -eq 'cpu'" in made
    assert "Set-Fact 'engine' ([ordered]@{ built = $built; licence_files = $licences })" in made
    # ... which the installer chose and said: a runner's adapters (a virtual machine's) are no GPU for the Vulkan build
    cpu_chosen = "This computer has no GPU the translation program can use, so it comes in its CPU build."
    assert f"$log.Contains('{cpu_chosen}')" in made
    assert f"(T '{cpu_chosen}')" in (ROOT / "install.ps1").read_text("ascii")
    doctor = _step("taslation doctor")[1]["run"]
    assert "'no process of the translation program is left running after doctor'" in doctor
    held = _step("prompt cache")[1]["run"]
    assert "hold-engine.py" in held and "[InstallCheck.ProcessEnvironment]::Read" in held
    # (a runner has no NVIDIA GPU: "auto" gives the server the full window cache, and the 256 MiB beside it, on its
    # command line - the key never is: it is in the environment, whose values are never printed)
    assert "--swa-full(\\s|$)" in held and "--cache-ram\\s+256(\\s|$)" in held and "--offline(\\s|$)" in held
    assert "-not $command.Contains('--api-key')" in held and "Get-ProcessVariable $p.ProcessId 'LLAMA_API_KEY'" in held
    assert "$($key.Length) characters" in held and "Write-Host \"$key" not in held
    assert "($held['without_key'] -eq 401)" in held
    assert "'no process of the translation program is left running'" in held
    translation = _step("Translate a synthetic test page")[1]["run"]
    assert ("'no process of the translation program runs before the translation'" in translation
            and "'no process of the translation program is left running after it'" in translation)
    for name in ("-DryRun", "uninstall.cmd -Yes"):
        assert "LLAMA_ARG_CACHE_RAM=0" not in _step(name)[1]["run"] and "Get-OllamaModels" not in _step(name)[1]["run"]


def test_the_helper_holds_the_server_with_the_product_s_own_starter_and_lets_the_product_stop_it():
    helper = (HELPERS / "hold-engine.py").read_text("utf-8")
    assert "engine = models.engine_for(settings)" in helper and "launch = models.launch_for(settings, model)" in helper
    assert "llama_server.finish_all()" in helper and "state[\"finish\"] == [llama_server.STOPPED]" in helper
    assert "subprocess" not in helper and "Popen" not in helper  # it starts nothing itself
    assert "api_key" not in helper  # (the record's key for the servers is never read into what it writes)
    assert "REFUSED = 401" in helper  # (the workflow's check of the answer without the key)
    page = (HELPERS / "translate-page.py").read_text("utf-8")
    from taslation import llama_server

    assert f'STOPPED = "{llama_server.STOPPED}"' in page
    for name in ("Job summary", "Keep the console output"):
        assert _step(name)[1]["if"] == "${{ always() }}"
    upload = _step("Keep the console output")[1]
    assert upload["uses"].startswith("actions/upload-artifact@")
    assert upload["with"]["path"] == "${{ runner.temp }}/install-check/"


def test_the_helpers_it_names_are_there_and_parse():
    text = WORKFLOW.read_text("utf-8")
    named = set(re.findall(r"\.github[/\\]install-check[/\\](\w[\w-]*\.\w+)", text))
    assert named == {"checks.ps1", "translate-page.py", "hold-engine.py", "checks.py"}
    for name in named:
        assert (HELPERS / name).is_file(), name
    for path in (WORKFLOW, *(p for p in HELPERS.iterdir() if p.is_file())):
        assert all(b < 128 for b in path.read_bytes()), path.name
    for name in ("translate-page.py", "hold-engine.py", "checks.py"):
        ast.parse((HELPERS / name).read_text("utf-8"))


@pytest.mark.skipif(not shutil.which("pwsh"), reason="PowerShell 7 (the runner's shell) is not installed")
def test_every_step_and_checks_ps1_parse_in_powershell_7(tmp_path):
    scripts = [HELPERS / "checks.ps1"]
    for i, step in enumerate(_steps()):
        if "run" in step:
            scripts.append(tmp_path / f"step{i:02d}.ps1")
            scripts[-1].write_text(step["run"], "utf-8")
    command = "; ".join(
        f"$t = $null; $e = $null; $null = [System.Management.Automation.Language.Parser]::ParseFile('{p}', [ref]$t, "
        f"[ref]$e); foreach ($x in $e) {{ '{p.name}: ' + $x.Message }}" for p in scripts)
    r = subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", "-Command", command], capture_output=True, text=True,
                       timeout=120, stdin=subprocess.DEVNULL)
    assert r.returncode == 0 and r.stdout.strip() == "", r.stdout + r.stderr


def test_the_lines_it_looks_for_are_the_scripts_own():
    install = (ROOT / "install.ps1").read_text("ascii")
    # (each through T: the workflow reads the English a runner's PC prints)
    for line in ("Write-Host (T 'TASlation is installed.')",
                 "Write-Host ((T '{0} warning(s):') -f $script:Warnings.Count)",
                 "Write-Ok ((T 'Python {0} installed') -f $basePython.Version)",
                 "Write-Ok ((T 'Python {0} found') -f $basePython.Version)",
                 "Write-Info ((T '{0} -> {1} ({2})') -f $question, $Offered.Name, $why)",
                 "Write-Ok ((T 'translation program ready ({0})') -f $engineShown)",
                 "$engineShown = \"llama.cpp $($pin.tag), $engineVariant\"",
                 "is agreed to through {2}, by whoever set that variable.", "'[{0}/{1}] {2}'",
                 "$lnk.Arguments = '-m taslation gui'", "$CacheRamMarker = Join-Path $Root '.cache-ram-by-install'",
                 "$KvMarker = Join-Path $Root '.kv-cache-by-install'", "$EngineDir = Join-Path $Root 'engine'",
                 "$EngineStamp = 'engine-installed.json'"):
        assert line in install, line
    uninstall = (ROOT / "uninstall.ps1").read_text("ascii")
    for line in ("\"  $(T 'dry run, would'): $Text\"", "Remove-Target (T 'the virtual environment') $Venv",
                 "Remove-Target (T 'the translation program') $EngineDir",
                 "Remove-Target (T 'the models and fonts') $Models",
                 "(T 'delete {0} ({1}, {2})') -f $What, $Path, $size",
                 "(T 'delete the Start-menu shortcut {0}') -f $ShortcutPath",
                 "Write-Step (T 'What TASlation 1.x left for Ollama')", "$EngineDir = Join-Path $Root 'engine'"):
        assert line in uninstall, line
    workflow = WORKFLOW.read_text("utf-8")
    checks = (HELPERS / "checks.ps1").read_text("ascii")
    model = re.search(r"^\$TranslatorModel = '([^']+)'", checks, re.M).group(1)
    from taslation.translate.models import PLAMO, model_for_language

    assert model == PLAMO.id and model_for_language("English") is PLAMO
    # the data folder's record and log of the translation program, as taslation/llama_server.py names them
    from taslation import llama_server

    assert f"Join-Path $StateDir '{llama_server.RECORD_FILE}'" in checks
    assert f"Join-Path $StateDir '{llama_server.LOG_FILE}'" in checks
    assert "Join-Path $InstallDir 'engine'" in checks and llama_server.ENGINE_FOLDER == "engine"
    cli_text = (ROOT / "taslation" / "cli.py").read_text("utf-8")
    assert "'Result: ready'" in workflow and 'print("Result:", "ready"' in cli_text
    assert 'print(f"Translation program: {exe}")' in cli_text
    assert "answers: {chosen.name!r} on {where}, started" in cli_text
    # doctor's and the product's own lines about the translation engine they start
    from taslation import cli

    assert cli.DOCTOR_STARTED.strip() in workflow.replace("\\(", "(").replace("\\)", ")")
    assert workflow.count(f"'{llama_server.STOPPED}'") == 2  # (doctor's step and the hold's)


def test_github_zip_leaves_the_checks_out():
    rules = (ROOT / ".gitattributes").read_text(encoding="ascii").splitlines()
    assert ".github export-ignore" in rules and ".github/** export-ignore" in rules
    if shutil.which("git") and (ROOT / ".git").exists():
        r = subprocess.run(["git", "check-attr", "export-ignore", "--", ".github/workflows/install-check.yml",
                            ".github/install-check/checks.ps1"], cwd=ROOT, capture_output=True, text=True, timeout=30)
        assert r.returncode == 0 and r.stdout.count(": export-ignore: set") == 2, r.stdout
    # and an update from a clone never copies them
    assert re.search(r"^\$KeptNames = @\([^)]*'\.github'", (ROOT / "update.ps1").read_text("ascii"), re.M)


# ---------------------------------------------------------------- the job "install-sh": install.sh on Linux and macOS
def test_install_sh_runs_on_a_fresh_linux_and_macos_runner_never_with_a_cuda_build():
    job = _workflow()["jobs"]["install-sh"]
    assert job["strategy"]["fail-fast"] is False
    assert job["strategy"]["matrix"]["include"] == [{"system": "Linux", "runner": "ubuntu-24.04"},
                                                    {"system": "macOS", "runner": "macos-latest"}]
    assert job["runs-on"] == "${{ matrix.runner }}"
    assert 30 <= job["timeout-minutes"] <= 120
    assert job["defaults"]["run"]["shell"] == "bash"
    # the stand-in of the secret store, and no folder of TASlation's moved elsewhere: ~/.taslation and the install
    # folder's models, as on a person's computer
    assert job["env"]["TASLATION_KEYSTORE"] == "memory"
    assert not any(k in job["env"] for k in ("TASLATION_STATE_DIR", "TASLATION_MODELS_DIR"))
    from taslation.translate.models import PLAMO, model_for_language

    assert job["env"]["TRANSLATOR_MODEL"] == PLAMO.id and model_for_language("English") is PLAMO
    steps = _steps("install-sh")
    assert steps[0]["uses"].startswith("actions/checkout@") and steps[0]["with"]["persist-credentials"] is False
    # Linux: the distribution's own Python, as a person's Ubuntu has it; macOS: Python 3.13 as macos-core.yml has it
    python = _unix_step("Python 3.13")
    assert python["uses"].startswith("actions/setup-python@") and python["if"] == "runner.os == 'macOS'"
    assert [s for s in steps if "setup-python" in s.get("uses", "")] == [python]
    # never a CUDA build: install.sh is not run where nvidia-smi is, the installed PyTorch has no CUDA, and the
    # translation program's stamp names a build this check may install
    machine = _unix_step("The machine before the install")["run"]
    assert '[ -z "$nvidia" ]' in machine and "nvidia=$(command -v nvidia-smi)" in machine
    made = _unix_step("Check what install.sh made")["run"]
    assert 'print(torch.version.cuda or "none")' in made and '[ "${3:-}" = none ]' in made
    assert "case \"$RUNNER_OS:$variant\" in Linux:cpu | Linux:vulkan | macOS:cpu) good=0 ;; *) good=1 ;; esac" in made
    text = WORKFLOW.read_text("utf-8")
    for never in ("--engine cuda", "--engine", "whl/cu", "cu126", "cu130", "TORCH_BUILD", "huggingface.co"):
        assert never not in text, never  # (install.sh and setup_models.py alone choose and download)


def test_install_sh_agrees_the_licences_in_one_step_as_install_ps1_minus_yes_does():
    ocr, plamo = _install_ps1("OcrConsentVar"), _install_ps1("PlamoConsentVar")
    job = _workflow()["jobs"]["install-sh"]
    assert ocr not in job["env"] and plamo not in job["env"]
    models = _unix_step("The reading models and the translation model")
    assert [s for s in job["steps"] if ocr in (s.get("env") or {}) or plamo in (s.get("env") or {})] == [models]
    assert models["env"][ocr] == _install_ps1("OcrConsentText")
    assert models["env"][plamo] == _install_ps1("PlamoConsentText")
    assert models["working-directory"] == "${{ env.INSTALL_DIR }}"
    run = models["run"]
    # the step itself checks the exact sentences before anything is downloaded
    assert f"[ \"${ocr}\" = '{_install_ps1('OcrConsentText')}' ]" in run
    assert f"[ \"${plamo}\" = '{_install_ps1('PlamoConsentText')}' ]" in run
    assert run.index("exit 1") < run.index("setup_models.py")
    # install.ps1 -Yes's calls of setup_models.py: the OCR models and fonts (the layout and inpainting models left
    # out: -Yes does not answer that question), then the translation model with the variable as where it was agreed
    install = (ROOT / "install.ps1").read_text("ascii")
    assert "$setupArgs = @('-u', $setup, '--agreed', '--brief', '--font', '--fonts')" in install
    assert "if ($pageReady) { $setupArgs += '--skip-page-models' }" in install
    assert "-Yes does not answer this" in install
    assert ("$translatorArgs = @('-u', $setup, '--translator-for', $language.Name, '--brief', '--keep-partial')"
            in install)
    assert "if ($plamoConsent -eq 'agreed') { $plamoAgreedWhere = $PlamoConsentVar }" in install
    assert ".venv/bin/python -u setup_models.py --agreed --brief --font --fonts --skip-page-models < /dev/null" in run
    assert re.search(r"\.venv/bin/python -u setup_models\.py --translator-for English --brief --keep-partial \\\n\s+"
                     rf"--plamo-agreed {plamo} < /dev/null", run)
    # whose agreement it is, for what use, and which licences, right above the sentences
    text = WORKFLOW.read_text("utf-8")
    at = text.index(f"{ocr}: ", text.index("  install-sh:"))
    above = text[:at]
    above = above[above.rindex("env:"):]
    assert "The repository owner has read the two licences below and agrees to them" in above
    assert "non-commercial" in above
    assert "https://creativecommons.org/licenses/by-nc-sa/4.0/" in above
    assert "https://plamo.preferredai.jp/info/plamo-community-license-en" in above
    # install.sh itself is never given an agreement: it runs without a console, first with --no-models
    for step in job["steps"]:
        if "install.sh" in step.get("run", "") and step is not models:
            assert ocr not in step["run"] and plamo not in step["run"], step["name"]
    install_sh = (ROOT / "install.sh").read_text("utf-8")
    assert "--no-models) NO_MODELS=1 ;;" in install_sh
    assert "run_install --no-models < /dev/null" in _unix_step("(install.sh --no-models)")["run"]


def test_install_sh_steps_run_in_order_and_each_failed_one_is_named():
    order = [_step(n, "install-sh")[0] for n in (
        "The machine before the install", "Download ZIP", "(install.sh --no-models)", "The reading models",
        "install.sh again", "Check what install.sh made", "taslation doctor", "Translate a synthetic test page",
        "Job summary", "Keep the console output")]
    assert order == sorted(order)
    checks = _load_checks()
    for step in _steps("install-sh"):
        if "run" not in step or step["name"] == "Job summary":
            continue
        # every step names itself as the summary names it, and ends with its checks' verdict
        assert step["id"] in checks.STEP_NAMES, step["name"]
        assert f"step='{checks.STEP_NAMES[step['id']]}'" in step["run"], step["name"]
        assert step["run"].startswith("set +e\n"), step["name"]
        assert step["run"].rstrip().endswith('ck done "$step"'), step["name"]
        assert 'ck() { python3 "$GITHUB_WORKSPACE/.github/install-check/checks.py" "$@"; }' in step["run"]
    assert _unix_step("Python 3.13")["id"] == "python" and "python" in checks.STEP_NAMES
    for name in ("Check what install.sh made", "taslation doctor", "Translate a synthetic test page"):
        assert _unix_step(name)["if"] == "${{ !cancelled() && env.INSTALL_DIR != '' }}", name
    summary = _unix_step("Job summary")
    assert summary["if"] == "${{ always() }}" and summary["env"]["STEPS"] == "${{ toJSON(steps) }}"
    upload = _unix_step("Keep the console output")
    assert upload["if"] == "${{ always() }}" and upload["uses"].startswith("actions/upload-artifact@")
    assert upload["with"]["name"] == "install-check-output-${{ matrix.system }}"
    assert upload["with"]["path"] == "${{ runner.temp }}/install-check/"
    # the installed program runs in the install folder (`python -m taslation` takes the package from there)
    for step in _steps("install-sh"):
        if ".venv/bin/" in step.get("run", ""):
            assert step["working-directory"] == "${{ env.INSTALL_DIR }}", step["name"]


def test_install_sh_looks_for_the_products_own_lines_and_files():
    import setup_models
    from taslation import cli, llama_server, osys
    from taslation.config import OCR_MODELS
    from taslation.osys import start_entries

    checks = _load_checks()
    assert checks.RECORD_FILE == llama_server.RECORD_FILE and llama_server.ENGINE_FOLDER == "engine"
    doctor = _unix_step("taslation doctor")["run"]
    assert f"'{cli.DOCTOR_STARTED}'" in doctor
    assert f'"{llama_server.STOPPED}"' in doctor
    assert 'grep -qxF "Translation program: $INSTALL_DIR/engine/llama-server"' in doctor
    assert "answers: '$TRANSLATOR_MODEL' on " in doctor and "grep -qx 'Result: ready'" in doctor
    cli_text = (ROOT / "taslation" / "cli.py").read_text("utf-8")
    assert 'print(f"Translation program: {exe}")' in cli_text and 'print("Result:", "ready"' in cli_text
    assert "answers: {chosen.name!r} on {where}, started" in cli_text
    assert llama_server.exe_name(osys.LINUX) == llama_server.exe_name(osys.MACOS) == "llama-server"
    made = _unix_step("Check what install.sh made")["run"]
    assert setup_models.ENGINE_STAMP == "engine-installed.json"
    assert "ck value engine/engine-installed.json tag" in made and "ck value engine-pin.json tag" in made
    for m in OCR_MODELS:
        assert m.dirname in made, m.dirname
    assert f"{start_entries.APP}/Contents/Info.plist" in made
    assert f"{start_entries.APP}/Contents/MacOS/{start_entries.APP_PROGRAM}" in made
    assert f"/applications/{start_entries.DESKTOP_FILE}" in made and f"$INSTALL_DIR/{start_entries.LAUNCHER}" in made
    # install.sh's final check is doctor's, and its words for what the system lacks the apt commands checks.py reads
    install_sh = (ROOT / "install.sh").read_text("utf-8")
    assert 'step "Final check"' in install_sh
    assert 'apt) to_run="sudo apt-get install ${MISSING_PKGS[*]}" ;;' in install_sh
    assert 'apt) hint=${hint:+sudo apt-get install $hint} ;;' in install_sh
    assert 'how="sudo apt-get install python$PYVER-venv"' in install_sh
    again = _unix_step("install.sh again")["run"]
    assert "grep -qE '^[[:space:]]*Result: ready[[:space:]]*$'" in again
    # the translation's helper: the same one as on Windows, run by the installed program's Python
    translation = _unix_step("Translate a synthetic test page")["run"]
    assert '.venv/bin/python "$GITHUB_WORKSPACE/.github/install-check/translate-page.py"' in translation


@pytest.mark.skipif(sys.platform == "win32" or not shutil.which("bash"), reason="bash (the runner's shell) is needed")
def test_every_install_sh_step_parses_in_bash(tmp_path):
    for i, step in enumerate(_steps("install-sh")):
        if "run" in step:
            script = tmp_path / f"step{i:02d}.sh"
            script.write_text(step["run"], "utf-8")
            r = subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True, timeout=60)
            assert r.returncode == 0, f"{step['name']}: {r.stderr}"


# ---------------------------------------------------------------- checks.py on made-up input
def _load_checks():
    # (from its source, so that no __pycache__ is written beside the helpers)
    path = HELPERS / "checks.py"
    module = types.ModuleType("install_check_checks")
    module.__file__ = str(path)
    exec(compile(path.read_text("utf-8"), str(path), "exec"), module.__dict__)
    return module


@pytest.fixture
def checks(tmp_path, monkeypatch):
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "step-summary.md"))
    for name in ("SYSTEM", "STEPS", "RUNNER_LABEL"):
        monkeypatch.delenv(name, raising=False)
    return _load_checks()


def test_checks_reads_the_packages_install_sh_names_for_apt():
    checks = _load_checks()
    said = ("! What TASlation needs from the system and lacks is installed with:\n"
            "        sudo apt-get install libgl1 libxres1 python3-tk\n"
            "! TASlation needs Python 3.11 or newer (with venv and tkinter): "
            "sudo apt-get install python3 python3-venv python3-tk. An older release of\n"
            "  (sudo apt-get install python3.12-venv)\n"
            "  sudo dnf install mesa-libGL\n"
            "  sudo apt-get install $(rm -rf /) ; sudo apt-get install -y evil\n")
    assert checks.packages([said]) == ["libgl1", "libxres1", "python3-tk", "python3", "python3-venv",
                                       "python3.12-venv"]
    assert checks.packages(["install.sh never runs sudo itself."]) == []


def test_checks_writes_down_each_check_and_fails_the_step_only_for_a_failed_one(checks, tmp_path, capsys):
    assert checks.main(["check", "Install", "it ran", "0"]) == 0
    assert checks.main(["check", "Install", "on a runner", "-", "a detail"]) == 0
    assert checks.main(["done", "Install"]) == 0
    assert checks.main(["check", "Install", "it ended with 0", "1", "exit code 1"]) == 0
    assert checks.main(["check", "Models", "it downloaded", "0"]) == 0
    assert checks.main(["done", "Install"]) == 1 and checks.main(["done", "Models"]) == 0
    out = capsys.readouterr().out
    assert "ok         it ran\n" in out
    assert "::warning title=Install::not shown: on a runner (a detail)" in out
    assert "::error title=Install::it ended with 0 (exit code 1)" in out
    lines = [json.loads(x) for x in (tmp_path / "install-check" / "results.jsonl").read_text("utf-8").splitlines()]
    assert [x["ok"] for x in lines] == [True, None, False, True]
    assert checks.main(["check", "a, b: c", "50% done\nnext", "2"]) == 0
    assert "::error title=a%2C b%3A c::50%25 done%0Anext" in capsys.readouterr().out


def test_checks_facts_values_and_counts(checks, tmp_path, capsys):
    assert checks.main(["fact", "install", "exit_code=0", "runs=2", "packages=libgl1 python3-tk", "seconds=12.5"]) == 0
    assert checks.main(["fact", "install", "runs=3"]) == 0
    assert checks.facts()["install"] == {"exit_code": 0, "runs": 3, "packages": "libgl1 python3-tk", "seconds": 12.5}
    stamp = tmp_path / "engine-installed.json"
    stamp.write_text(json.dumps({"tag": "bNNNN", "variant": "cpu"}), "utf-8")
    assert checks.value(str(stamp), "variant") == "cpu" and checks.value(str(stamp), "none") == ""
    assert checks.value(str(tmp_path / "missing.json"), "tag") == ""
    counts = tmp_path / "translation.json"
    counts.write_text(json.dumps({"bubbles": 3, "read": 3, "translated": 2, "seconds": 41.2,
                                  "stopped_engine": True}), "utf-8")
    assert checks.counts(str(counts)) == ("3 of 3 bubbles read, 2 translated, 41.2 s", True)
    assert checks.main(["counts", str(counts)]) == 0
    counts.write_text(json.dumps({"error": "no result", "stopped_engine": False}), "utf-8")
    assert checks.main(["counts", str(counts)]) == 1
    assert checks.counts(str(tmp_path / "none.json")) == ("no counts", False)
    folder = tmp_path / "models"
    (folder / "a").mkdir(parents=True)
    (folder / "a" / "f.bin").write_bytes(b"\0" * 2**20)
    assert checks.size_gb(str(folder)) == 0.0 and checks.size_gb(str(tmp_path / "nothing")) is None
    assert checks.main(["no-such-command"]) == 2


def test_checks_finds_the_servers_a_record_names(checks, tmp_path, monkeypatch):
    monkeypatch.setenv("TASLATION_STATE_DIR", str(tmp_path))
    assert checks.recorded_servers() == []
    (tmp_path / checks.RECORD_FILE).write_text(json.dumps({"servers": [{"pid": 41}, {"pid": 42}]}), "utf-8")
    assert checks.recorded_servers() == ["41", "42"]
    (tmp_path / checks.RECORD_FILE).write_text("{", "utf-8")
    assert checks.recorded_servers() == ["unreadable"]


def test_checks_summary_names_the_first_step_that_failed(checks, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("SYSTEM", "macOS")
    checks.main(["check", "The machine", "fresh", "0"])
    checks.main(["check", "Models", "the translation model", "1", "exit code 3"])
    checks.main(["fact", "install", "exit_code=0", "runs=1", "seconds=600"])
    # a step that failed without a check of its own (its time ran out) comes first by the steps' order
    steps = {"python": {"outcome": "success", "conclusion": "success"},
             "machine": {"outcome": "success", "conclusion": "success"},
             "install": {"outcome": "failure", "conclusion": "failure"},
             "models": {"outcome": "failure", "conclusion": "failure"},
             "again": {"outcome": "skipped", "conclusion": "skipped"}}
    monkeypatch.setenv("STEPS", json.dumps(steps))
    capsys.readouterr()
    assert checks.main(["summary"]) == 0
    out = capsys.readouterr().out
    assert "::error title=Install check on macOS::The first step that failed: Install" in out
    md = (tmp_path / "step-summary.md").read_text("utf-8")
    assert md.startswith("# Install check: install.sh on macOS (EXPERIMENTAL)")
    assert "**1 checks passed, 1 failed, 0 could not be shown here.**" in md
    assert "The first step that failed: **Install** (no check of its own failed: see its output)." in md
    assert "Steps that failed: Install, Models." in md
    assert "| Models | the translation model (exit code 3) | **FAILED** |" in md
    assert "install.sh --no-models: exit code 0 after 1 run(s), 10.0 min" in md
    assert "Metal" in md and "Ubuntu" not in md  # (what this check does not cover, for this system)
    assert md == (tmp_path / "install-check" / "summary.md").read_text("utf-8")
    # without the steps' outcomes: the step of the first failed check
    monkeypatch.delenv("STEPS")
    (tmp_path / "step-summary.md").unlink()
    checks.main(["summary"])
    md = (tmp_path / "step-summary.md").read_text("utf-8")
    assert "The first step that failed: **Models** (the translation model)." in md
    assert checks.failed_steps("not json") == [] and checks.failed_steps("[]") == []


def test_checks_summary_of_a_run_that_passed_names_no_step(checks, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("STEPS", json.dumps({"machine": {"outcome": "success"}}))
    checks.main(["check", "The machine", "fresh", "0"])
    capsys.readouterr()
    checks.main(["summary"])
    assert "::error" not in capsys.readouterr().out
    md = (tmp_path / "step-summary.md").read_text("utf-8")
    assert "first step that failed" not in md and "Install check: install.sh on Linux" in md
    assert "Ubuntu" in md and "Metal" not in md
