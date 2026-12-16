""".github/workflows/promo-record.yml, the promotional video's drawn and compare beats and the light beat's processor
take recorded on GitHub's runners (a job for each; the processor take there the proof that the light beat works): that
it runs for a push to ci/promo-... alone and tests.yml and gpu-checks.yml for every other ci/ branch as before, that it
prepares as gpu-checks.yml's stand-in jobs do (main's caches, read only, under the same keys; the dataset from its
publisher), that the recorder's command line is one the tool takes (the runner's one monitor, the first rest's timeout,
the runner image's windows tidied, evidence kept), and that the pictures it keeps - the recording, the stills, the MP4,
and on a failure the console and the evidence - are kept for one day only. Nothing here runs the workflow or a recorder;
GitHub's ZIP has no .github, so a copy unpacked from it skips these."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"
WORKFLOW = WORKFLOWS / "promo-record.yml"

pytestmark = pytest.mark.skipif(not WORKFLOW.is_file(), reason="no .github here (GitHub's ZIP leaves it out)")

sys.path.insert(0, str(ROOT / "tools"))


def _load(path: Path) -> dict:
    yaml = pytest.importorskip("yaml")
    return yaml.safe_load(path.read_text("utf-8"))


def _on(wf: dict) -> dict:
    return wf.get("on", wf.get(True))  # (YAML 1.1 reads the key `on` as true)


def _steps(wf: dict | None = None) -> list[dict]:
    return (wf or _load(WORKFLOW))["jobs"]["beat"]["steps"]


def _step(name_part: str, wf: dict | None = None, job: str = "beat") -> dict:
    found = [s for s in (wf or _load(WORKFLOW))["jobs"][job]["steps"] if name_part in s.get("name", "")]
    assert len(found) == 1, name_part
    return found[0]


def _glob(pattern: str) -> str:
    """A branch filter's pattern as GitHub reads it: ``**`` anything, ``*`` anything but a slash, ``?`` one
    character."""
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        elif pattern[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif pattern[i] == "?":
            out, i = out + ".", i + 1
        else:
            out, i = out + re.escape(pattern[i]), i + 1
    return out


def runs_for(branches: list[str], branch: str) -> bool:
    """Whether a push to *branch* starts a workflow whose push filter is *branches*: the patterns in their order, the
    last one that matches deciding (a ``!`` pattern leaves the branch out)."""
    taken = False
    for pattern in branches:
        if re.fullmatch(_glob(pattern.removeprefix("!")), branch):
            taken = not pattern.startswith("!")
    return taken


def test_a_ci_promo_branch_starts_this_workflow_alone_and_every_other_ci_branch_what_it_started_before():
    promo = _on(_load(WORKFLOW))
    tests = _on(_load(WORKFLOWS / "tests.yml"))["push"]["branches"]
    gpu = _on(_load(WORKFLOWS / "gpu-checks.yml"))["push"]["branches"]
    assert promo == {"push": {"branches": ["ci/promo-**"]}}  # (no start by hand: it is not on the default branch)
    # (ci/engine-...: engine-trial.yml's alone, tests/test_engine_trial_workflow.py)
    assert tests == ["ci/**", "!ci/promo-**", "!ci/engine-**"]
    assert gpu == ["ci/**", "!ci/promo-**", "!ci/engine-**", "main"]
    for branch in ("ci/see-80", "ci/see-81", "ci/linux-55", "ci/mm-layers/2", "ci/promo", "ci/promotion-1"):
        assert runs_for(tests, branch) and runs_for(gpu, branch), branch
        assert not runs_for(promo["push"]["branches"], branch), branch
    for branch in ("ci/promo-1", "ci/promo-2", "ci/promo-drawn/3"):
        assert not runs_for(tests, branch) and not runs_for(gpu, branch), branch
        assert runs_for(promo["push"]["branches"], branch), branch
    assert runs_for(gpu, "main") and not runs_for(tests, "main") and not runs_for(promo["push"]["branches"], "main")
    for branch in ("promo-sfx", "ci", "feature/ci/see-1"):
        assert not any(runs_for(b, branch) for b in (tests, gpu, promo["push"]["branches"])), branch


def test_it_has_read_only_rights_one_bounded_job_and_githubs_own_actions():
    wf = _load(WORKFLOW)
    text = WORKFLOW.read_text("utf-8")
    assert all(b < 128 for b in WORKFLOW.read_bytes())
    assert wf["permissions"] == {"contents": "read"} and wf["concurrency"]["cancel-in-progress"] is True
    assert "secrets." not in text and "pull_request" not in text and "schedule" not in text
    assert list(wf["jobs"]) == ["beat"]
    job = wf["jobs"]["beat"]
    assert job["runs-on"] == "windows-2025" and 1 <= job["timeout-minutes"] <= 60
    # once for each beat with a recording of its own, each on a runner of its own; one failing leaves the others going
    assert job["strategy"] == {"fail-fast": False, "matrix": {"include": [
        {"beat": "drawn", "recording": "DRAWN.zip"}, {"beat": "compare", "recording": "COMPARE.zip"},
        {"beat": "light-cpu", "recording": "LIGHT-CPU.zip"}]}}
    assert job["name"] == "Record the ${{ matrix.beat }} beat"
    assert job["env"]["BEAT"] == "${{ matrix.beat }}" and job["env"]["RECORDING"] == "${{ matrix.recording }}"
    assert job["defaults"]["run"]["shell"] == "pwsh"
    for step in job["steps"]:
        assert step.get("timeout-minutes", 0) < job["timeout-minutes"], step.get("name")
        if "uses" in step:
            assert step["uses"].split("/")[0] == "actions", step["uses"]
        if step.get("uses", "").startswith("actions/checkout@"):
            assert step["with"]["persist-credentials"] is False


def test_it_prepares_as_the_stand_in_jobs_do_reading_mains_caches_only():
    wf, gpu = _load(WORKFLOW), _load(WORKFLOWS / "gpu-checks.yml")
    steps = _steps(wf)
    uses = [s["uses"] for s in steps if "uses" in s]
    assert not any(u.startswith(("actions/cache@", "actions/cache/save")) for u in uses), uses
    restored = {s["with"]["path"]: s["with"] for s in steps if s.get("uses", "").startswith("actions/cache/restore")}
    assert set(restored) == {"engine", "models/translators", "models", "~/AppData/Local/pip/Cache"}
    for path in ("engine", "models/translators", "models"):
        assert restored[path]["fail-on-cache-miss"] is True, path
    assert "restore-keys" not in restored["engine"] and "restore-keys" not in restored["models/translators"]
    assert restored["models"]["restore-keys"] == "models-"
    assert restored["~/AppData/Local/pip/Cache"]["restore-keys"] == "pip-Windows-py3.13-"
    # the keys: worked out as gpu-checks.yml's job "prepare" keeps them
    keys, plan = _step("The caches' keys", wf), _step("Which checks", gpu, "prepare")
    for line in ('engine_key = "engine-$tag-cpu-$($env:ENGINE_HASH.Substring(0, 16))"',
                 'translator_key = "translator-plamo-$($plamo.Substring(0, 16))"',
                 'models_key = "models-$env:MODELS_HASH"', 'pip_key = "pip-Windows-py3.13-$env:PIP_HASH"',
                 "$tag = (Get-EnginePin).tag", "$plamo = Get-PlamoPin"):
        assert line in keys["run"] and line in plan["run"], line
    assert keys["env"] == plan["env"]
    for path, name in (("engine", "engine_key"), ("models/translators", "translator_key"), ("models", "models_key"),
                       ("~/AppData/Local/pip/Cache", "pip_key")):
        assert restored[path]["key"] == "${{ steps.keys.outputs.%s }}" % name, path
    # the packages, the dataset, the screen and the models' folder: the stand-in jobs' own steps
    for name in ("Set up: Python 3.13", "Set up: the packages", "Set up: the dataset"):
        mine, theirs = _step(name, wf), _step(name, gpu, "standin")
        assert {k: v for k, v in mine.items() if k != "name"} == {k: v for k, v in theirs.items() if k != "name"}
    assert "Set-Screen $env:DISPLAY_SIZE" in _step("Set up: the screen", wf)["run"]
    assert wf["env"]["DISPLAY_SIZE"] == "1920x1080" == gpu["env"]["DISPLAY_SIZE"].split("'")[-2]
    own = {k: v for k, v in wf["jobs"]["beat"]["env"].items() if k not in ("BEAT", "RECORDING")}
    assert own == gpu["jobs"]["standin"]["env"]
    assert sum("tools/fetch_openmantra.py" in s.get("run", "") for s in steps) == 1


def test_the_recorders_command_lines_are_ones_the_tool_takes():
    import promo_video as pv
    import standin_e2e as e2e

    wf = _load(WORKFLOW)
    run = _step("Run: the beat recorded", wf)["run"]
    assert wf["env"]["STANDIN_MONITOR"] == "1"  # (the runner's one monitor: a developer's computer has it on 2)
    gpu = _load(WORKFLOWS / "gpu-checks.yml")  # (the first rest: as long as a stand-in job's scenario may wait)
    assert wf["env"]["FIRST_REST_S"] == _on(gpu)["workflow_dispatch"]["inputs"]["scenario_timeout"]["default"]
    block = run[run.index("$arguments = @("):run.index("Write-Host")]
    options = re.findall(r"'(--[\w-]+)'", block)
    assert options == ["--out", "--beat", "--models", "--standin-monitor", "--timeout", "--tidy-runner-desktop",
                       "--evidence-dir"]
    assert "'features-record'" in block and "'--beat', $env:BEAT" in block and "--dry" in run.split("$arguments")[0]
    assert "--beat $env:BEAT --dry" in run and "(Join-Path $promo $env:RECORDING)" in block
    assert "'^(drawn|compare|light-cpu)$'" in run.split("$arguments")[0]  # (a beat the tool records, checked first)
    matrix = [m["beat"] for m in wf["jobs"]["beat"]["strategy"]["matrix"]["include"]]
    assert re.search(r"'\^\((.*)\)\$'", run).group(1).split("|") == matrix  # (every beat of the matrix, no other)
    for beat, (series, first) in (("drawn", (pv.DRAWN_SERIES, pv.DRAWN_FIRST)),
                                  ("compare", (pv.COMPARE_SERIES, pv.COMPARE_FIRST)),
                                  ("light-cpu", (pv.LIGHT_SERIES, pv.LIGHT_FIRST))):
        out = f"D:/a/_temp/promo/{beat.upper()}.zip"
        args = pv.parse(["features-record", "--out", out, "--beat", beat, "--models", "models", "--standin-monitor",
                         "1", "--timeout", "600", "--tidy-runner-desktop", "--evidence-dir", "D:/a/_temp/promo/evidence"])
        intro = pv.record_args(Path(out), args)
        parsed = e2e.parse(pv.intro_tool().e2e_argv(intro, Path(f"D:/a/_temp/promo/{beat.upper()}-run")))
        assert (parsed.standin_monitor, parsed.timeout, parsed.tidy_runner_desktop) == (1, 600.0, True), beat
        assert parsed.evidence_dir == Path("D:/a/_temp/promo/evidence") and parsed.standin_size == "1500x900", beat
        assert (parsed.series, parsed.first) == (series, first), beat
        assert pv.main(["features-record", "--out", out, "--beat", beat, "--dry"]) == 0, beat  # (its --dry step)
    # the stills, then the MP4 (Media Foundation's: its step may fail, the job does not), the recording kept
    stills, mp4 = _step("Make: the stills", wf), _step("Make: the MP4", wf)
    assert "--stills-only" in stills["run"] and "--only --with" in stills["run"]
    assert mp4.get("continue-on-error") is True and "--keep-recording" in mp4["run"] and mp4["id"] == "mp4"
    assert "continue-on-error" not in stills and "continue-on-error" not in _step("Run: the beat", wf)
    for step in (stills, mp4):
        assert '--with "$($env:BEAT)=$(Join-Path $promo $env:RECORDING)"' in step["run"]
        assert '--out (Join-Path $promo "$($env:BEAT).mp4")' in step["run"]
    for beat in ("drawn", "compare", "light-cpu"):
        for argv in (["features", "--only", "--with", f"{beat}=x.zip", "--out", "x.mp4", "--stills", "s",
                      "--stills-only"],
                     ["features", "--only", "--with", f"{beat}=x.zip", "--out", "x.mp4", "--keep-recording"]):
            assert pv.parse(argv).only
    names = [s.get("name") for s in _steps(wf)]
    assert names.index("Run: the beat recorded") < names.index("Make: the stills") < names.index("Make: the MP4")


def test_its_pictures_are_kept_one_day_and_nothing_else_is_kept():
    wf = _load(WORKFLOW)
    text = WORKFLOW.read_text("utf-8")
    uploads = [s for s in _steps(wf) if s.get("uses", "").startswith("actions/upload-artifact@")]
    assert [s["with"]["name"] for s in uploads] == ["promo-${{ matrix.beat }}", "promo-${{ matrix.beat }}-failed"]
    beat, failed = uploads
    assert beat["if"] == "always()" and failed["if"] == "failure()"
    assert [p.strip() for p in beat["with"]["path"].splitlines() if p.strip()] == [
        "${{ runner.temp }}/promo/${{ matrix.recording }}", "${{ runner.temp }}/promo/stills/",
        "${{ runner.temp }}/promo/${{ matrix.beat }}.mp4"]
    assert [p.strip() for p in failed["with"]["path"].splitlines() if p.strip()] == [
        "${{ runner.temp }}/promo/console.txt", "${{ runner.temp }}/promo/evidence/"]
    for step in uploads:
        assert step["with"]["retention-days"] == 1 and step["with"]["if-no-files-found"] == "ignore"
        assert not any(f in step["with"]["path"].lower() for f in ("openmantra", "dataset", ".taslation", "models"))
    # the header says what the pictures show and for how long they are kept
    header = text.split("\nname:")[0]
    for words in ("public sample pages", "CC BY-NC 4.0", "ONE DAY", "gh run download RUN-ID -n promo-drawn",
                  "-n promo-compare", "-n promo-light-cpu", "promo-compare-failed", "promo-light-cpu-failed",
                  "--beat compare", "--beat light-cpu", "its card with that column alone (no card memory read, "
                  "none shown) and its turn in real time, after its scene's card",
                  "--beat light), recorded on a computer with a GPU",
                  "never in a cache",
                  "tools/runner_evidence.py"):
        assert words in " ".join(header.replace("#", " ").split()), words


@pytest.mark.skipif(not shutil.which("pwsh"), reason="PowerShell 7 (the runner's shell) is not installed")
def test_every_step_parses_in_powershell_7(tmp_path):
    scripts = []
    for i, step in enumerate(_steps()):
        if "run" in step:  # (an expression is put in by GitHub before PowerShell reads the script)
            scripts.append(tmp_path / f"{i:02d}.ps1")
            scripts[-1].write_text(re.sub(r"\$\{\{[^}]*\}\}", "0", step["run"]), "utf-8")
    command = "; ".join(
        f"$t = $null; $e = $null; $null = [System.Management.Automation.Language.Parser]::ParseFile('{p}', [ref]$t, "
        f"[ref]$e); foreach ($x in $e) {{ '{p.name}: ' + $x.Message }}" for p in scripts)
    r = subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", "-Command", command], capture_output=True,
                       encoding="utf-8", errors="replace", timeout=120, stdin=subprocess.DEVNULL)
    assert scripts and r.returncode == 0 and r.stdout.strip() == "", r.stdout + r.stderr
