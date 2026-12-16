"""The TRIAL MSIX package (docs/DEVELOPMENT.md, "A trial MSIX package"): the marker `taslation.packaged` reads and
what it changes - the models folder the state folder's, no settings file looked for in the program folder, no look
for a new version offered - and that nothing changes without it; tools/build_msix.py's parts that need no Windows SDK
(the manifest, what goes into the package and what never may, the layout's check); and
.github/workflows/store-package.yml with its helpers: what starts it, what it may do, where the licences are agreed,
that it never uploads the package. Nothing here builds, installs or runs the package.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace

import pytest

from taslation import config, packaged
from taslation.config import Settings

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "build_msix.py"
WORKFLOW = ROOT / ".github" / "workflows" / "store-package.yml"
HELPERS = ROOT / ".github" / "store-package"
FOUNDATION = "{http://schemas.microsoft.com/appx/manifest/foundation/windows10}"
UAP = "{http://schemas.microsoft.com/appx/manifest/uap/windows10}"
UAP5 = "{http://schemas.microsoft.com/appx/manifest/uap/windows10/5}"
UAP10 = "{http://schemas.microsoft.com/appx/manifest/uap/windows10/10}"
DESKTOP4 = "{http://schemas.microsoft.com/appx/manifest/desktop/windows10/4}"
RESCAP = "{http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities}"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def build():
    return _load("build_msix", TOOL)


@pytest.fixture
def as_package(tmp_path, monkeypatch):
    """The program folder an installed package's: the marker in it (`packaged.ROOT` points there)."""
    folder = tmp_path / "program"
    folder.mkdir()
    (folder / packaged.MARKER).write_text("marker\n", "utf-8")
    monkeypatch.setattr(packaged, "ROOT", folder)
    return folder


@pytest.fixture
def places(tmp_path, monkeypatch):
    """A working directory, a program folder (``config.REPO_DIR``, a checkout's: setup_models.py in it) and a state
    folder, no models folder given."""
    work, root, state = tmp_path / "work", tmp_path / "root", tmp_path / "state"
    for folder in (work, root, state):
        folder.mkdir()
    (root / "setup_models.py").write_text("", "utf-8")
    monkeypatch.chdir(work)
    monkeypatch.setattr(config, "REPO_DIR", root)
    monkeypatch.setenv("TASLATION_STATE_DIR", str(state))
    for name in ("TASLATION_MODELS_DIR", "SELFTRANS_MODELS_DIR"):
        monkeypatch.delenv(name, raising=False)
    return work, root, state


# ------------------------------------------------------------------------------------------------- the marker
def test_the_marker_is_a_file_in_the_program_folder_and_a_checkout_has_none(tmp_path):
    assert packaged.ROOT == ROOT and config.REPO_DIR == ROOT  # (the folder the program runs from, the same one)
    assert not packaged.packaged() and not (ROOT / packaged.MARKER).exists()
    assert not packaged.packaged(tmp_path)
    (tmp_path / packaged.MARKER).write_text("", "utf-8")
    assert packaged.packaged(tmp_path) and packaged.packaged(str(tmp_path))
    (tmp_path / packaged.MARKER).unlink()
    (tmp_path / packaged.MARKER).mkdir()  # (a folder of that name is no marker)
    assert not packaged.packaged(tmp_path)


def test_the_marker_is_never_in_the_repository():
    tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files", packaged.MARKER], capture_output=True, text=True)
    assert tracked.returncode != 0 or tracked.stdout.strip() == ""


def test_a_package_keeps_its_models_in_the_state_folder(places, as_package):
    _work, root, state = places
    assert config.default_models_dir() == state / "models"
    assert Settings(state_dir=state).models_dir == state / "models"


def test_without_the_marker_the_models_folder_is_as_it_was(places, monkeypatch, tmp_path):
    _work, root, state = places
    assert config.default_models_dir() == root / "models"  # (a checkout's)
    (root / "setup_models.py").unlink()
    assert config.default_models_dir() == Path.home() / ".taslation" / "models"  # (an installed program's, no checkout)


def test_the_models_folder_given_in_the_environment_comes_first_in_a_package_too(places, as_package, monkeypatch,
                                                                                tmp_path):
    monkeypatch.setenv("TASLATION_MODELS_DIR", str(tmp_path / "given"))
    assert config.default_models_dir() == tmp_path / "given"


def test_a_package_looks_for_no_settings_file_in_its_program_folder(places, as_package):
    work, root, state = places
    (root / "taslation.toml").write_text('translator_model = "from-program"\n', "utf-8")
    assert Settings.config_file() is None  # (only the working directory and the state folder are looked in)
    (state / "taslation.toml").write_text('translator_model = "from-state"\n', "utf-8")
    assert Settings.config_file() == state / "taslation.toml"
    (work / "taslation.toml").write_text('translator_model = "from-cwd"\n', "utf-8")
    assert Settings.config_file() == work / "taslation.toml"


def test_without_the_marker_the_program_folder_s_settings_file_is_read_as_before(places):
    _work, root, state = places
    (root / "taslation.toml").write_text('translator_model = "from-program"\n', "utf-8")
    (state / "taslation.toml").write_text('translator_model = "from-state"\n', "utf-8")
    assert Settings.config_file() == root / "taslation.toml"


def test_a_package_offers_no_look_for_a_new_version(tmp_path, as_package, monkeypatch):
    from taslation.ui import groups, updates

    daily = SimpleNamespace(update_check="daily")
    assert not updates.start_check_due(daily, {}, 10 * updates.DAY_S, root=tmp_path)
    labels: list[str] = []
    menu = SimpleNamespace(add_command=lambda label, command: labels.append(label),
                           add_separator=lambda: labels.append("-"))
    groups.help_entries(SimpleNamespace(), menu, None)
    assert labels == ["How to use...", "Legal notice...", "-", "About TASlation"]
    # Help > Check for updates... called all the same (a key, an old menu): no dialog
    from taslation.ui import app as app_mod
    from taslation.ui.dialogs import updates as dialog

    monkeypatch.setattr(dialog, "UpdateDialog", lambda *a, **k: pytest.fail("a dialog was opened"))
    app_mod.App.open_updates(SimpleNamespace())


def test_without_the_marker_the_look_for_a_new_version_is_offered_as_before(tmp_path):
    from taslation.ui import groups, updates

    daily = SimpleNamespace(update_check="daily")
    assert updates.start_check_due(daily, {}, 10 * updates.DAY_S, root=tmp_path)  # (no .git there: no clone)
    labels: list[str] = []
    menu = SimpleNamespace(add_command=lambda label, command: labels.append(label),
                           add_separator=lambda: labels.append("-"))
    groups.help_entries(SimpleNamespace(), menu, None)
    assert labels == ["How to use...", "Legal notice...", "-", "Check for updates...", "About TASlation"]


@pytest.mark.parametrize("setting", ["daily", "off"])
def test_a_package_s_system_page_has_no_box_for_the_daily_look_and_keeps_the_setting(hidden_root, tmp_path,
                                                                                    as_package, setting):
    from taslation.devices import StageDevice
    from taslation.ui.dialogs import system_page
    from taslation.ui.dialogs.system_page import SystemPage

    settings = Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models", update_check=setting)
    page = SystemPage(hidden_root, settings, 400, look=lambda: [StageDevice("erase", "cpu", ("The paper fill",))])
    found, stack = [], [page]
    while stack:
        w = stack.pop(0)
        found.append(w)
        stack.extend(w.winfo_children())
    checks = [str(w.cget("text")).replace("\n", " ") for w in found if w.winfo_class() == "TCheckbutton"]
    assert checks == [system_page.REUSE_LABEL, system_page.GPU_SHORT_LABEL]
    assert page.update_check_value() == setting  # (a Save changes nothing of it)


# ------------------------------------------------------------------------------------------------- the build
def test_the_version_is_pyproject_s_in_four_parts(build):
    assert build.package_version("2.11.0") == "2.11.0.0"
    assert build.package_version(build.project()["version"]).startswith(build.project()["version"] + ".")
    with pytest.raises(build.BuildError):
        build.package_version("2.11")


def test_the_manifest_is_a_full_trust_desktop_program_under_a_trial_s_name(build):
    version = build.project()["version"]
    root = ET.fromstring(build.manifest(version))
    identity = root.find(f"{FOUNDATION}Identity")
    assert identity.attrib == {"Name": "TASlation.Trial", "Publisher": "CN=TASlation trial",
                               "Version": build.package_version(version), "ProcessorArchitecture": "x64"}
    assert "trial" in root.find(f"{FOUNDATION}Properties/{FOUNDATION}DisplayName").text
    assert root.find(f"{FOUNDATION}Properties/{FOUNDATION}PublisherDisplayName").text == "TASlation trial"
    family = root.find(f"{FOUNDATION}Dependencies/{FOUNDATION}TargetDeviceFamily").attrib
    assert family["Name"] == "Windows.Desktop" and family["MinVersion"] == "10.0.19041.0"  # (uap10:Parameters' own)
    capabilities = list(root.find(f"{FOUNDATION}Capabilities"))
    assert [(c.tag, c.attrib) for c in capabilities] == [(f"{RESCAP}Capability", {"Name": "runFullTrust"})]
    apps = root.findall(f"{FOUNDATION}Applications/{FOUNDATION}Application")
    assert [a.attrib["Id"] for a in apps] == ["TASlation", "TrialPython"]
    gui, python = apps
    assert gui.attrib["Executable"] == "python\\pythonw.exe"
    assert gui.attrib["EntryPoint"] == "Windows.FullTrustApplication"
    assert gui.attrib[f"{UAP10}Parameters"] == "-m taslation gui"
    assert gui.find(f"{UAP}VisualElements").get("AppListEntry") is None  # (the Start menu's entry)
    assert python.attrib["Executable"] == "python\\python.exe" and f"{UAP10}Parameters" not in python.attrib
    assert python.find(f"{UAP}VisualElements").get("AppListEntry") == "none"
    alias = python.find(f".//{UAP5}AppExecutionAlias")
    assert alias.attrib[f"{DESKTOP4}Subsystem"] == "console"
    assert [a.attrib["Alias"] for a in alias] == ["taslation-trial-python.exe"]
    # (a name of a person nowhere: the placeholder names only)
    assert not re.search(r"tamachi|@|O=|L=|S=|C=", build.manifest(version))


def test_every_file_the_manifest_names_is_one_the_build_puts_there(build):
    named = build.manifest_files(build.manifest("1.2.3"))
    assert sorted(named) == sorted(["python/pythonw.exe", "python/python.exe", "Assets/StoreLogo.png",
                                    "Assets/Square150x150Logo.png", "Assets/Square44x44Logo.png"])
    assert {f"Assets/{name}" for name in build.LOGOS} == {n for n in named if n.startswith("Assets/")}
    assert (ROOT / build.LOGO_SOURCE).is_file()
    assert build.LOGOS == {"StoreLogo.png": 50, "Square44x44Logo.png": 44, "Square150x150Logo.png": 150}


def test_the_program_s_files_go_in_and_no_install_update_or_developer_file_does(build):
    try:
        names = build.repo_files()
    except build.BuildError as e:
        pytest.skip(str(e))
    files = build.app_files(names)
    for needed in ("taslation/__main__.py", "taslation/packaged.py", "taslation/ui/assets/icons/taslation-512.png",
                   "setup_models.py", "engine-pin.json", "installer-texts.json", "taslation.toml.example",
                   "README.md", "LICENSE", "docs/THIRD_PARTY.md"):
        assert needed in files, needed
    # what the program reads in its folder at run time is there (Help > About's documents, the example settings)
    from taslation.ui.dialogs import about

    for rel in about.DOCUMENTS:
        assert rel.as_posix() in files
    assert config.EXAMPLE_FILENAME in files
    assert [n for n in names if n.startswith("docs/licenses/")] == [n for n in files if n.startswith("docs/licenses/")]
    assert [n for n in names if n.startswith("taslation/") and "__pycache__" not in n] == \
           [n for n in files if n.startswith("taslation/")]
    for left_out in ("install.cmd", "install.ps1", "install.sh", "update.cmd", "update.ps1", "update.py", "update.sh",
                     "uninstall.cmd", "uninstall.ps1", "check_update.py", "TASlation.sh", "TASlation.command",
                     "pyproject.toml", "CHANGELOG.md", "README.ja.md", "tools/build_msix.py"):
        assert left_out not in files, left_out
    assert not [f for f in files if f.startswith(("tests/", "tools/", ".github/", "docs/media/"))]
    assert not [f for f in files if build.forbidden("app/" + f)]


@pytest.mark.parametrize("rel, out", [
    ("python.exe", False), ("pythonw.exe", False), ("DLLs/_tkinter.pyd", False), ("tcl/tk8.6/tk.tcl", False),
    ("Lib/os.py", False), ("Lib/tkinter/__init__.py", False), ("Lib/site-packages", False), ("LICENSE.txt", False),
    ("Scripts/pip.exe", True), ("include/Python.h", True), ("libs/python313.lib", True), ("Doc/x.chm", True),
    ("Tools/scripts/x.py", True), ("Lib/test/test_os.py", True), ("Lib/test", True),
    ("Lib/idlelib/idle_test/x.py", True), ("Lib/site-packages/pip/__init__.py", True),
    ("Lib/__pycache__/os.cpython-313.pyc", True), ("Lib\\Test\\x.py", True), ("Lib/testing.py", False)])
def test_what_of_the_python_install_stays_out(build, rel, out):
    assert build.python_excluded(rel) is out


@pytest.mark.parametrize("rel, out", [
    ("torch/include/ATen/ATen.h", True), ("torch/share/cmake/Torch/TorchConfig.cmake", True),
    ("torch/lib/torch_cpu.lib", True), ("torch/lib/torch_cpu.dll", False), ("torch/__init__.py", False),
    ("torchvision/include/x.h", False), ("numpy/core/include/numpy/x.h", False)])
def test_only_torch_s_files_for_building_against_it_are_pruned(build, rel, out):
    assert build.site_pruned(rel) is out


@pytest.mark.parametrize("rel", [
    "app/engine/ggml-cuda.dll", "python/Lib/site-packages/torch/lib/cudart64_12.dll",
    "python/Lib/site-packages/torch/lib/cublasLt64_12.dll", "python/Lib/site-packages/torch/lib/torch_cuda.dll",
    "python/Lib/site-packages/torch/lib/c10_cuda.dll", "python/Lib/site-packages/nvidia/cudnn/bin/cudnn64_9.dll",
    "python/Lib/site-packages/nvidia/x/y.dll", "app/models/manga-ocr/model.safetensors", "x/model.gguf",
    "app/models/README.txt", "python/Lib/site-packages/a/NotoSansJP[wght].ttf", "app/ComicNeue-Bold.ttf",
    "app/install.cmd", "app/install.ps1", "app/install.sh", "app/update.cmd", "app/update.py", "app/uninstall.ps1",
    "app/check_update.py", "app/TASlation.sh", "app/pyproject.toml", "app/tests/test_x.py", "app/tools/x.py",
    "app/.github/workflows/x.yml", "app/docs/media/intro.gif", "app/.engine-new/llama-server.exe",
    "app/taslation.toml"])
def test_what_must_never_be_in_the_package(build, rel):
    assert build.forbidden(rel)


@pytest.mark.parametrize("rel", [
    "app/engine/ggml-vulkan.dll", "app/engine/llama-server.exe", "app/engine/ggml-cpu-x64.dll",
    "app/taslation/cli.py", "app/setup_models.py", "app/README.md", "app/docs/licenses/MIT-hyph-nl.txt",
    "app/taslation-packaged.txt", "python/DLLs/_tkinter.pyd", "python/Lib/site-packages/taslation-app.pth",
    "python/Lib/site-packages/torch/lib/torch_cpu.dll", "Assets/StoreLogo.png", "AppxManifest.xml"])
def test_what_may_be_in_the_package(build, rel):
    assert build.forbidden(rel) is None


def _layout(build, folder: Path) -> Path:
    for rel in ("app/engine/llama-server.exe", "app/engine/ggml-vulkan.dll", "app/taslation/__main__.py",
                "app/setup_models.py", "app/engine-pin.json", "python/pythonw.exe", "python/python.exe",
                "python/DLLs/_tkinter.pyd", *(f"Assets/{name}" for name in build.LOGOS)):
        (folder / rel).parent.mkdir(parents=True, exist_ok=True)
        (folder / rel).write_bytes(b"x")
    (folder / "app" / packaged.MARKER).write_text(build.MARKER_TEXT, "utf-8")
    pth = folder / "python" / "Lib" / "site-packages" / build.PTH_FILE
    pth.parent.mkdir(parents=True)
    pth.write_text(build.PTH_LINE + "\n", "utf-8")
    (folder / "AppxManifest.xml").write_text(build.manifest("1.2.3"), "utf-8")
    return folder


def test_the_layout_check_names_what_is_wrong(build, tmp_path):
    layout = _layout(build, tmp_path / "layout")
    assert build.check_layout(layout) == []
    (layout / "Assets" / "StoreLogo.png").unlink()
    (layout / "app" / "engine" / "ggml-cuda.dll").write_bytes(b"x")
    (layout / "app" / packaged.MARKER).unlink()
    problems = build.check_layout(layout)
    assert any(p.startswith("Assets/StoreLogo.png: named by the manifest") for p in problems)
    assert any(p.startswith("app/engine/ggml-cuda.dll: a CUDA file") for p in problems)
    assert any(packaged.MARKER in p for p in problems)
    sizes = build.sizes(layout)
    parts = sum(v for k, v in sizes.items() if k not in ("total", "of which torch"))
    assert sizes["total"] == parts + (layout / "AppxManifest.xml").stat().st_size  # (each part counted once)


def test_the_path_file_reaches_the_app_folder_from_site_packages(build, tmp_path):
    site = tmp_path / "python" / "Lib" / "site-packages"
    site.mkdir(parents=True)
    (tmp_path / "app").mkdir()
    import os

    # (site.addpackage joins a .pth file's line to the site-packages folder)
    assert Path(os.path.abspath(os.path.join(str(site), build.PTH_LINE))) == tmp_path / "app"


def test_the_build_refuses_an_output_folder_inside_the_checkout_before_doing_anything(build, capsys):
    out = ROOT / "build-msix-test"
    assert build.main(["--out", str(out), "--no-pack"]) == 1
    assert not out.exists()
    assert "::error title=MSIX build::--out" in capsys.readouterr().out


# ------------------------------------------------------------------------------------------------- the workflow
pytestmark_workflow = pytest.mark.skipif(not WORKFLOW.is_file(), reason="no .github here (GitHub's ZIP leaves it out)")


def _workflow() -> dict:
    yaml = pytest.importorskip("yaml")
    return yaml.safe_load(WORKFLOW.read_text("utf-8"))


def _steps() -> list[dict]:
    return _workflow()["jobs"]["package"]["steps"]


def _step(step_id: str) -> dict:
    found = [s for s in _steps() if s.get("id") == step_id]
    assert len(found) == 1, step_id
    return found[0]


@pytestmark_workflow
def test_it_is_started_by_a_ci_store_push_or_by_hand_and_may_only_read_the_repository():
    wf = _workflow()
    on = wf.get("on", wf.get(True))  # (YAML 1.1 reads the key `on` as true)
    assert on == {"push": {"branches": ["ci/store-**"]}, "workflow_dispatch": None}
    assert wf["permissions"] == {"contents": "read"}
    assert "${{ github.ref }}" in wf["concurrency"]["group"]
    assert list(wf["jobs"]) == ["package"]
    job = wf["jobs"]["package"]
    assert job["runs-on"] == "windows-2025" and 60 <= job["timeout-minutes"] <= 240
    assert job["defaults"]["run"]["shell"] == "pwsh"
    text = WORKFLOW.read_text("utf-8")
    assert "secrets." not in text and "pull_request" not in text and "GITHUB_TOKEN" not in text
    checkout = _steps()[0]
    assert checkout["uses"].startswith("actions/checkout@") and checkout["with"]["persist-credentials"] is False
    uses = [s["uses"] for s in _steps() if "uses" in s]
    assert all(u.split("/")[0] == "actions" for u in uses) and not any(u.startswith("actions/cache") for u in uses)
    for step in _steps():
        if "run" in step:
            assert 1 <= step.get("timeout-minutes", 0) <= 60 or step["name"] == "Job summary", step["name"]


@pytestmark_workflow
def test_it_keeps_the_check_folder_and_never_the_package():
    uploads = [s for s in _steps() if s.get("uses", "").startswith("actions/upload-artifact@")]
    assert len(uploads) == 1 and uploads[0]["if"] == "always()"
    assert uploads[0]["with"]["path"] == "${{ runner.temp }}/store-package/"
    text = WORKFLOW.read_text("utf-8")
    assert "download-artifact" not in text
    helpers = (HELPERS / "helpers.ps1").read_text("utf-8")
    assert "$CheckDir = Join-Path $env:RUNNER_TEMP 'store-package'" in helpers
    assert "$BuildDir = Join-Path $env:RUNNER_TEMP 'store-build'" in helpers  # (the package: another folder)
    for step in _steps():
        run = step.get("run", "")
        # nothing of the package is copied into the check folder
        assert not re.search(r"Copy-Item[^\n]*(BuildDir|\.msix|layout)", run), step["name"]


@pytestmark_workflow
def test_the_licences_are_agreed_in_the_models_step_only_with_install_ps1s_exact_sentences():
    install = (ROOT / "install.ps1").read_text("ascii")
    ocr_text = re.search(r"^\$OcrConsentText = '([^']+)'", install, re.M).group(1)
    plamo_text = re.search(r"^\$PlamoConsentText = '([^']+)'", install, re.M).group(1)
    wf = _workflow()
    assert "env" not in wf and "env" not in wf["jobs"]["package"]
    names = ("TASLATION_AGREE_OCR_LICENCE", "TASLATION_AGREE_PLAMO_LICENCE")
    with_consent = [s for s in _steps() if any(n in (s.get("env") or {}) for n in names)]
    models = _step("models")
    assert with_consent == [models]
    assert models["env"] == {names[0]: ocr_text, names[1]: plamo_text}
    run = models["run"]
    first_download = run.index("setup_models.py") if "setup_models.py" in run else run.index("$setup --agreed")
    assert run.index(f"-ceq '{ocr_text}'") < first_download and run.index(f"-ceq '{plamo_text}'") < first_download
    assert "if (-not ($ocr -and $plamo)) { Complete-Step $step }" in run
    assert "--agreed --brief --font --fonts --skip-page-models" in run
    assert "--translator-for English --brief --keep-partial --plamo-agreed TASLATION_AGREE_PLAMO_LICENCE" in run
    text = WORKFLOW.read_text("utf-8")
    above = text[:text.index(f"{names[0]}: ")]
    above = above[above.rindex("env:"):]
    assert "The repository owner has read the two licences below and agrees to them" in above
    assert "non-commercial" in above
    assert "https://creativecommons.org/licenses/by-nc-sa/4.0/" in above
    assert "https://plamo.preferredai.jp/info/plamo-community-license-en" in above


@pytestmark_workflow
def test_each_fact_has_a_step_of_its_own_and_the_kit_s_findings_fail_nothing():
    ids = [s.get("id") for s in _steps() if s.get("id")]
    assert ids == ["build", "sign", "install", "probe", "models", "translate", "gui", "standin", "hooks", "appcert",
                   "remove"]
    for step_id in ("probe", "models", "gui", "hooks", "appcert", "remove"):
        assert _step(step_id)["if"] == "always() && steps.install.outcome == 'success'", step_id
    for step_id in ("translate", "standin"):
        assert _step(step_id)["if"] == "always() && steps.models.outcome == 'success'", step_id
    for name in ("Job summary", "Keep the check folder"):
        assert [s for s in _steps() if s["name"] == name][0]["if"] == "always()"
    kit = _step("appcert")["run"]
    assert "Complete-Step" not in kit and kit.rstrip().endswith("exit 0") and "-packagefullname $env:PKG_FULL" in kit
    assert "Remove-AppxPackage" in _step("remove")["run"] and "Add-AppxPackage" in _step("install")["run"]
    # the translation: the package's Python through its alias, counted by install-check's own helper
    translate = _step("translate")["run"]
    assert ".github/store-package/translate-in-package.py tests/fixtures/sample_page.png --alias $AliasPath" in translate
    helper = (HELPERS / "translate-in-package.py").read_text("utf-8")
    assert '"install-check" / "translate-page.py"' in helper and "translate_page.translate(page, command" in helper
    # the window: the Start entry's application, activated by the shell
    assert '"shell:AppsFolder\\$($env:PKG_FAMILY)!TASlation"' in _step("gui")["run"]


@pytestmark_workflow
def test_the_workflow_and_the_build_name_the_same_package(build):
    text = WORKFLOW.read_text("utf-8")
    helpers = (HELPERS / "helpers.ps1").read_text("utf-8")
    assert f"-Subject '{build.PUBLISHER}'" in text  # (a package is signed by its publisher's certificate)
    assert f"$PackageName = '{build.IDENTITY_NAME}'" in helpers and f"$Alias = '{build.ALIAS}'" in helpers
    assert f"!{build.APP_ID}\"" in text
    assert f"'app\\{packaged.MARKER}'" in text
    assert f"Join-Path $BuildDir '{build.PACKAGE_FILE}'" in text


@pytestmark_workflow
def test_the_helpers_it_names_are_there_ascii_and_parse():
    text = WORKFLOW.read_text("utf-8")
    named = set(re.findall(r"\.github[/\\]store-package[/\\](\w[\w-]*\.\w+)", text))
    assert named == {"helpers.ps1", "probe.py", "translate-in-package.py", "summary.py"}
    for name in named:
        assert (HELPERS / name).is_file(), name
    for path in (WORKFLOW, TOOL, *(p for p in HELPERS.iterdir() if p.is_file())):
        assert all(b < 128 for b in path.read_bytes()), path.name
    for name in ("probe.py", "translate-in-package.py", "summary.py"):
        ast.parse((HELPERS / name).read_text("utf-8"))


@pytestmark_workflow
@pytest.mark.skipif(not shutil.which("pwsh"), reason="PowerShell 7 (the runner's shell) is not installed")
def test_every_step_and_helpers_ps1_parse_in_powershell_7(tmp_path):
    scripts = [HELPERS / "helpers.ps1"]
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


# ------------------------------------------------------------------------------------------------- the helpers
def test_install_check_s_counting_counts_another_command_s_result(tmp_path):
    page = tmp_path / "page.png"
    page.write_bytes(b"")
    page.with_suffix(".json").write_text(json.dumps({"bubbles": [{}, {}]}), "utf-8")
    fake = tmp_path / "fake.py"
    result = {"regions": [{"status": "translated", "source_text": "a", "translated_text": "A"},
                          {"status": "untranslated", "source_text": "b"}], "timings": {"ocr": 1.0}}
    fake.write_text(f"import sys\nprint({json.dumps(json.dumps(result))})\n"
                    "print('The translation program TASlation started was stopped.', file=sys.stderr)\n", "utf-8")
    counter = _load("translate_page", ROOT / ".github" / "install-check" / "translate-page.py")
    out = tmp_path / "counts.json"
    assert counter.translate(page, [sys.executable, str(fake)], tmp_path, out) == 0
    counts = json.loads(out.read_text("utf-8"))
    assert (counts["bubbles"], counts["read"], counts["translated"], counts["ok"]) == (2, 2, 1, True)
    assert counts["stopped_engine"] is True


def test_the_summary_lists_the_checks_and_the_kit_s_findings(tmp_path):
    summary = _load("store_summary", HELPERS / "summary.py")
    (tmp_path / "results.jsonl").write_text(
        json.dumps({"step": "Install", "what": "installed", "ok": True, "detail": ""}) + "\n"
        + json.dumps({"step": "Window", "what": "a window", "ok": False, "detail": "none"}) + "\n", "utf-8")
    (tmp_path / "facts.json").write_text(json.dumps({"build": {"sizes": {"total": 2_000_000}, "msix_bytes": 1e6}}),
                                         "utf-8")
    (tmp_path / "appcert.xml").write_text(
        '<?xml version="1.0"?><REPORT OVERALL_RESULT="FAIL"><REQUIREMENTS><REQUIREMENT>'
        '<TEST NAME="Blocked executables"><RESULT><![CDATA[PASS]]></RESULT></TEST>'
        '<TEST NAME="Branding"><RESULT><![CDATA[FAIL]]></RESULT><MESSAGES><MESSAGE TEXT="Default image"/>'
        "</MESSAGES></TEST></REQUIREMENT></REQUIREMENTS></REPORT>", "utf-8")
    kit = summary.appcert(tmp_path / "appcert.xml")
    assert kit["overall"] == "FAIL" and [(t["name"], t["result"]) for t in kit["tests"]] == [
        ("Blocked executables", "PASS"), ("Branding", "FAIL")]
    text = summary.markdown(tmp_path)
    assert "2 checks: 1 failed" in text and "| Window | a window | **FAILED** | none |" in text
    assert "- Branding: FAIL" in text and "Default image" in text and "Blocked executables" not in text
    assert "- the .msix: 1.0 MB" in text
    assert "No report" in summary.markdown(tmp_path / "missing")  # (a run that ended before the kit)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows' package identity")
def test_the_probe_says_this_process_has_no_package_identity():
    probe = _load("store_probe", HELPERS / "probe.py")
    assert probe.package_identity() == ""  # (a test run is no packaged process)


def test_the_windows_a_step_waits_for_are_counted_as_a_list():
    # (PowerShell gives $null for a script block that finds none, which has no Count under strict mode)
    text = (ROOT / ".github" / "workflows" / "store-package.yml").read_text("utf-8")
    assert "= & $tk" not in text and text.count("= @(& $tk)") == 2


def test_the_summary_names_a_step_that_stopped_before_its_checks():
    text = (ROOT / ".github" / "workflows" / "store-package.yml").read_text("utf-8")
    assert "STEPS: ${{ toJSON(steps) }}" in text and "Steps that did not end well" in text
