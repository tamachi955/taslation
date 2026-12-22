"""The TRIAL MSIX package (docs/DEVELOPMENT.md, "A trial MSIX package"): the marker `taslation.packaged` reads and
what it changes - the models folder the state folder's, no settings file looked for in the program folder, no look
for a new version offered - and that nothing changes without it; tools/build_msix.py's parts that need no Windows SDK
(the identity given to it, the two forms' manifests and their languages, the logos, what goes into the package, what
is left out as nothing runs it and what never may be in it, the ._pth file, the licences' file, the layout's check);
and .github/workflows/store-package.yml with its helpers: what starts it, what it may do, where the licences are
agreed, the two forms installed in turn, the isolation shown, that it never uploads a package. Nothing here builds,
installs or runs the package.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path, PureWindowsPath
from types import SimpleNamespace

import pytest

from taslation import config, packaged
from taslation.config import Settings

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "build_msix.py"
WORKFLOW = ROOT / ".github" / "workflows" / "store-package.yml"
HELPERS = ROOT / ".github" / "store-package"
LOCK_FILE = ROOT / "tools" / "msix-conda-lock.json"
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


# TASlation's ggml-vulkan.dll as the tests' pin names it: the checkout's pin with gpu_builds.vulkan filled with these
# bytes' values (the checkout's may still hold placeholders until the build's run is read)
TEST_DLL = b"TASlation's ggml-vulkan.dll, as the tests have it"
TEST_ZIP = b"PK the build's ZIP, as the tests have it"


def filled_pin(dll: bytes = TEST_DLL, archive: bytes = TEST_ZIP) -> str:
    """engine-pin.json of the checkout with gpu_builds.vulkan holding *archive*'s size and SHA-256 and *dll*'s."""
    import hashlib

    data = json.loads((ROOT / "engine-pin.json").read_text("utf-8"))
    entry = {k: v for k, v in data["gpu_builds"]["vulkan"].items() if k != "placeholder"}
    entry.update(bytes=len(archive), sha256=hashlib.sha256(archive).hexdigest(),
                 dll_sha256=hashlib.sha256(dll).hexdigest())
    data["gpu_builds"]["vulkan"] = entry
    return json.dumps(data, indent=1)


@pytest.fixture(autouse=True)
def tests_pin(build, tmp_path_factory, monkeypatch):
    """The pin the package's engine is checked against (`build_msix.PIN_SOURCE`): `filled_pin`'s."""
    path = tmp_path_factory.mktemp("pin") / "engine-pin.json"
    path.write_text(filled_pin(), "utf-8")
    monkeypatch.setattr(build, "PIN_SOURCE", path)
    return path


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


def test_a_package_leaves_another_tcl_s_variables_out_and_nothing_else_does(tmp_path):
    environ = {"TCL_LIBRARY": "C:/Tcl/lib/tcl8.5", "TK_LIBRARY": "C:/Tcl/lib/tk8.5", "PATH": "x"}
    assert packaged.leave_foreign_tcl(tmp_path, environ) == [] and len(environ) == 3  # (no marker: as it was)
    (tmp_path / packaged.MARKER).write_text("", "utf-8")
    assert packaged.leave_foreign_tcl(tmp_path, environ) == ["TCL_LIBRARY", "TK_LIBRARY"]
    assert environ == {"PATH": "x"}
    assert packaged.leave_foreign_tcl(tmp_path, environ) == []
    assert packaged.leave_foreign_tcl(environ={"TCL_LIBRARY": "y"}) == []  # (this checkout has no marker)


def test_python_dash_m_taslation_leaves_them_out_before_tkinter_is_imported():
    main = (ROOT / "taslation" / "__main__.py").read_text("utf-8")
    assert main.index("leave_foreign_tcl()") < main.index("from .cli import main")
    tree = ast.parse(main)
    assert [type(node).__name__ for node in tree.body][:2] == ["ImportFrom", "Expr"]  # (its first two statements)


@pytest.mark.skipif(sys.platform != "win32", reason=(
    "an installed package (MSIX) is Windows' alone, and only there does another Tcl's TCL_LIBRARY stop the Tcl: "
    "Tcl goes on from a library whose init.tcl fails to the next one it knows, and Python's Tcl on Windows knows none "
    "but its own folder, which CPython names only without TCL_LIBRARY; a Linux or macOS Tcl goes on to the library "
    "built into it, so the control starts there"))
def test_in_a_package_the_program_s_entry_starts_tcl_despite_another_tcl_s_variables(tmp_path):
    # `python -m taslation` as a package runs it (the marker in a program folder of its own), with a TCL_LIBRARY and
    # a TK_LIBRARY whose init.tcl and tk.tcl stop any Tcl that reads them; then the Tcl it would start (no window)
    hostile = tmp_path / "other-tcl"
    hostile.mkdir()
    (hostile / "init.tcl").write_text('error "another Tcl"\n', "ascii")
    (hostile / "tk.tcl").write_text('error "another Tk"\n', "ascii")
    program = tmp_path / "program"
    program.mkdir()
    (program / packaged.MARKER).write_text("", "utf-8")
    code = (
        "import os, runpy, sys, tkinter\n"
        "from pathlib import Path\n"
        "import taslation.packaged as p\n"
        f"p.ROOT = Path({str(program)!r})\n"
        "sys.argv = ['taslation', '--version']\n"
        "try:\n"
        "    runpy.run_module('taslation', run_name='__main__')\n"
        "except SystemExit:\n"
        "    pass\n"
        "print('left:', [n for n in ('TCL_LIBRARY', 'TK_LIBRARY') if n in os.environ])\n"
        "print('library:', tkinter.Tcl().eval('info library'))\n")
    env = {**_env_without_tcl(), "TCL_LIBRARY": str(hostile), "TK_LIBRARY": str(hostile),
           "TASLATION_STATE_DIR": str(tmp_path / "state"), "TASLATION_MODELS_DIR": str(tmp_path / "models")}
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120, env=env, cwd=ROOT,
                       stdin=subprocess.DEVNULL)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "left: []" in r.stdout and "library:" in r.stdout
    assert str(hostile) not in r.stdout.split("library:")[1]
    # the control: the same Tcl, the variables kept, does not start
    control = subprocess.run([sys.executable, "-c", "import tkinter; tkinter.Tcl()"], capture_output=True, text=True,
                             timeout=120, env=env, cwd=ROOT, stdin=subprocess.DEVNULL)
    assert control.returncode != 0 and "init.tcl" in control.stderr


def _env_without_tcl() -> dict[str, str]:
    import os

    return {k: v for k, v in os.environ.items() if k.upper() not in packaged.TCL_VARIABLES}


# ------------------------------------------------------------------------------------------------- the build
def test_the_version_is_pyproject_s_in_four_parts(build):
    assert build.package_version("2.11.0") == "2.11.0.0"
    assert build.package_version(build.project()["version"]).startswith(build.project()["version"] + ".")
    with pytest.raises(build.BuildError):
        build.package_version("2.11")


def _apps(text: str) -> list[ET.Element]:
    return ET.fromstring(text).findall(f"{FOUNDATION}Applications/{FOUNDATION}Application")


def test_the_store_form_is_one_full_trust_desktop_program_under_the_trial_s_placeholders(build):
    version = build.project()["version"]
    text = build.manifest(version, build.PLACEHOLDER, "store")
    assert text == build.manifest(version)  # (the store form is the default)
    root = ET.fromstring(text)
    identity = root.find(f"{FOUNDATION}Identity")
    assert identity.attrib == {"Name": "TASlation.Trial", "Publisher": "CN=TASlation trial",
                               "Version": build.package_version(version), "ProcessorArchitecture": "x64"}
    assert "trial" in root.find(f"{FOUNDATION}Properties/{FOUNDATION}DisplayName").text
    assert root.find(f"{FOUNDATION}Properties/{FOUNDATION}PublisherDisplayName").text == "TASlation trial"
    assert "not a release" in root.find(f"{FOUNDATION}Properties/{FOUNDATION}Description").text
    family = root.find(f"{FOUNDATION}Dependencies/{FOUNDATION}TargetDeviceFamily").attrib
    assert family["Name"] == "Windows.Desktop" and family["MinVersion"] == "10.0.19041.0"  # (uap10:Parameters' own)
    capabilities = list(root.find(f"{FOUNDATION}Capabilities"))
    assert [(c.tag, c.attrib) for c in capabilities] == [(f"{RESCAP}Capability", {"Name": "runFullTrust"})]
    # the kit's Application count: the Store takes a package of one application
    (gui,) = _apps(text)
    assert gui.attrib["Id"] == build.APP_ID == "TASlation"
    assert gui.attrib["Executable"] == "python\\pythonw.exe"
    assert gui.attrib["EntryPoint"] == "Windows.FullTrustApplication"
    assert gui.attrib[f"{UAP10}Parameters"] == build.GUI_PARAMETERS == "-I -m taslation gui"
    visual = gui.find(f"{UAP}VisualElements")
    assert visual.get("AppListEntry") is None  # (the Start menu's entry)
    assert visual.get("DisplayName") == root.find(f"{FOUNDATION}Properties/{FOUNDATION}DisplayName").text
    assert "AppExecutionAlias" not in text and build.ALIAS not in text and "python.exe\"" not in text
    # Microsoft's C++ runtime: its framework package named as Microsoft's page names it, with the version Visual
    # Studio ships as the least
    (vclibs,) = root.findall(f"{FOUNDATION}Dependencies/{FOUNDATION}PackageDependency")
    assert vclibs.attrib == {"Name": "Microsoft.VCLibs.140.00.UWPDesktop", "MinVersion": build.VCLIBS_MIN_VERSION,
                             "Publisher": "CN=Microsoft Corporation, O=Microsoft Corporation, L=Redmond, "
                                          "S=Washington, C=US"}
    assert re.fullmatch(r"14\.0\.\d+\.0", build.VCLIBS_MIN_VERSION)
    # (a name of a person nowhere: the placeholder names only)
    assert not re.search(r"tamachi|@|O=|L=|S=|C=", text.replace(build.VCLIBS_PUBLISHER, ""))


def test_the_trial_form_is_the_store_form_and_the_checks_second_application(build):
    store, trial = (build.manifest("1.2.3", build.PLACEHOLDER, form) for form in ("store", "trial"))
    assert [a.attrib["Id"] for a in _apps(trial)] == ["TASlation", "TrialPython"]
    assert ET.tostring(_apps(trial)[0]).strip() == ET.tostring(_apps(store)[0]).strip()  # (the same Start entry)
    python = _apps(trial)[1]
    assert python.attrib["Executable"] == "python\\python.exe" and f"{UAP10}Parameters" not in python.attrib
    assert python.find(f"{UAP}VisualElements").get("AppListEntry") == "none"
    alias = python.find(f".//{UAP5}AppExecutionAlias")
    assert alias.attrib[f"{DESKTOP4}Subsystem"] == "console"
    assert [a.attrib["Alias"] for a in alias] == ["taslation-trial-python.exe"]
    second = re.compile(r"    <Application Id=\"TrialPython\".*?</Application>\n", re.S)
    assert second.sub("", trial).replace("the trial form", "the store form") == store  # (nothing else differs)
    assert build.manifest_applications(store) == ["TASlation"]
    assert build.manifest_applications(trial) == ["TASlation", "TrialPython"]
    with pytest.raises(build.BuildError):
        build.manifest("1.2.3", build.PLACEHOLDER, "other")
    assert set(build.FORMS) == set(build.PACKAGE_FILES) == set(build.MANIFEST_FILES) == {"store", "trial"}


def test_the_manifest_lists_the_window_s_languages_as_the_store_s_tags_english_first(build):
    from taslation.i18n import UI_LANGUAGES

    assert list(build.PACKAGE_LANGUAGES) == list(UI_LANGUAGES)  # (one tag each, in the window's order)
    tags = [r.attrib["Language"] for r in
            ET.fromstring(build.manifest("1.2.3")).findall(f"{FOUNDATION}Resources/{FOUNDATION}Resource")]
    assert tags == list(build.PACKAGE_LANGUAGES.values()) and tags[0] == "en-us"  # (the first: the default)
    assert len(set(tags)) == len(tags) == 17
    for tag in tags:
        assert re.fullmatch(r"[a-z]{2}(-[A-Za-z]{2,4})?", tag), tag
    assert build.PACKAGE_LANGUAGES["zh"] == "zh-Hans" and build.PACKAGE_LANGUAGES["zh-tw"] == "zh-Hant"
    assert build.PACKAGE_LANGUAGES["pt"] == "pt-br"


def test_a_given_identity_goes_into_both_forms_and_drops_the_trial_s_words(build):
    given = build.Identity("Example.Publisher.Product", "CN=00000000-0000-0000-0000-000000000000", "Example",
                           "Example Product")
    assert not given.placeholder and build.PLACEHOLDER.placeholder
    for form in build.FORMS:
        text = build.manifest("1.2.3", given, form)
        root = ET.fromstring(text)
        assert root.find(f"{FOUNDATION}Identity").attrib["Name"] == "Example.Publisher.Product"
        assert root.find(f"{FOUNDATION}Identity").attrib["Publisher"] == "CN=00000000-0000-0000-0000-000000000000"
        assert root.find(f"{FOUNDATION}Properties/{FOUNDATION}PublisherDisplayName").text == "Example"
        assert _apps(text)[0].find(f"{UAP}VisualElements").get("DisplayName") == "Example Product"
        assert "trial" not in root.find(f"{FOUNDATION}Properties/{FOUNDATION}Description").text
    # (characters XML holds apart are written as XML has them)
    odd = build.Identity(display_name='A & B "<c>"')
    assert ET.fromstring(build.manifest("1.2.3", odd)).find(
        f"{FOUNDATION}Properties/{FOUNDATION}DisplayName").text == 'A & B "<c>"'


@pytest.mark.parametrize("key, value", [
    ("name", "ab"), ("name", "a" * 51), ("name", "a_b.c"), ("name", "con"), ("name", "COM1.x"), ("name", "lpt9.app"),
    ("name", "xn--abc"), ("name", "abc."), ("name", "a.xn--b"), ("publisher", "TASlation"), ("publisher", "CN="),
    ("publisher", "CN=a,O=b"), ("publisher", "X=a"), ("publisher_display_name", ""), ("display_name", " x"),
    ("display_name", "x "), ("display_name", "a\tb"), ("display_name", "x" * 257)])
def test_an_identity_the_manifest_schema_refuses_is_refused(build, key, value):
    assert build.identity_problems(build.PLACEHOLDER._replace(**{key: value}))
    with pytest.raises(build.BuildError, match="not valid"):
        build.read_identity(**{key: value})


@pytest.mark.parametrize("key, value", [
    ("name", "abc"), ("name", "Contoso.App-1"), ("name", "a" * 50), ("name", "console.x"), ("name", "conx"),
    ("publisher", "CN=Contoso"), ("publisher", "CN=Contoso, O=Contoso, L=Redmond, S=WA, C=US"),
    ("publisher", 'CN="Contoso, Inc."'), ("publisher", "CN=00000000-0000-0000-0000-000000000000"),
    ("publisher", "OID.2.5.4.97=x"), ("display_name", "x" * 256), ("publisher_display_name", "Contoso, Inc.")])
def test_an_identity_the_schema_allows_is_taken(build, key, value):
    assert build.identity_problems(build.PLACEHOLDER._replace(**{key: value})) == []
    assert getattr(build.read_identity(**{key: value}), key) == value


def test_the_identity_comes_from_a_file_outside_the_checkout_and_the_options_over_it(build, tmp_path):
    assert build.read_identity() == build.PLACEHOLDER
    assert build.read_identity(name=None, publisher=None) == build.PLACEHOLDER  # (an option not given)
    path = tmp_path / "identity.json"
    path.write_text(json.dumps({"name": "Contoso.App", "publisher": "CN=Contoso"}), "utf-8")
    got = build.read_identity(path)
    assert (got.name, got.publisher, got.display_name) == ("Contoso.App", "CN=Contoso", build.DISPLAY_NAME)
    assert build.read_identity(path, name="Contoso.Other").name == "Contoso.Other"
    for bad in ({"name": 1}, {"colour": "x"}, ["name"]):
        path.write_text(json.dumps(bad), "utf-8")
        with pytest.raises(build.BuildError, match="identity"):
            build.read_identity(path)
    path.write_text("{", "utf-8")
    with pytest.raises(build.BuildError):
        build.read_identity(path)
    with pytest.raises(build.BuildError, match="not an identity's key"):
        build.read_identity(colour="x")


def test_an_identity_file_inside_the_checkout_is_refused_before_it_is_read(build, capsys):
    inside = ROOT / "identity-test-never-written.json"
    assert not inside.exists()
    with pytest.raises(build.BuildError, match="inside the checkout"):
        build.read_identity(inside)
    assert build.main(["--out", str(ROOT.parent / "never"), "--identity", str(inside), "--no-pack"]) == 1
    assert "::error title=MSIX build::--identity" in capsys.readouterr().out


def test_every_file_the_manifests_name_is_one_the_build_puts_there(build):
    store = build.manifest_files(build.manifest("1.2.3"))
    trial = build.manifest_files(build.manifest("1.2.3", form="trial"))
    logos = ["Assets/StoreLogo.png", "Assets/Square150x150Logo.png", "Assets/Square44x44Logo.png"]
    assert sorted(store) == sorted(["python/pythonw.exe", *logos])
    assert sorted(trial) == sorted(["python/pythonw.exe", "python/python.exe", *logos])
    assert {f"Assets/{name}" for name in build.LOGOS} == set(logos)
    assert (ROOT / build.LOGO_SOURCE).is_file()
    assert build.LOGOS == {"StoreLogo.png": 50, "Square44x44Logo.png": 44, "Square150x150Logo.png": 150}


def test_the_logos_come_in_every_scale_and_the_app_list_icon_in_every_size_and_theme(build):
    files = build.logo_files()
    assert len(files) == 3 * 5 + 14 * 3
    # (the sizes as Microsoft's table has them: 125 % of 50 is 63, of 150 is 188)
    assert [files[f"StoreLogo.scale-{s}.png"] for s in build.LOGO_SCALES] == [50, 63, 75, 100, 200]
    assert [files[f"Square44x44Logo.scale-{s}.png"] for s in build.LOGO_SCALES] == [44, 55, 66, 88, 176]
    assert [files[f"Square150x150Logo.scale-{s}.png"] for s in build.LOGO_SCALES] == [150, 188, 225, 300, 600]
    for size in (16, 24, 32, 48, 256):
        for form in ("", "_altform-unplated", "_altform-lightunplated"):
            assert files[f"Square44x44Logo.targetsize-{size}{form}.png"] == size
    assert not any(name in files for name in build.LOGOS)  # (the plain names only without resources.pri)
    icons = ROOT / build.LOGO_ICONS
    assert {int(p.stem.split("-")[1]) for p in icons.glob("taslation-*.png")} >= {16, 24, 32, 48, 64, 256}
    ast.parse(build.LOGOS_CODE)


def test_without_resources_pri_the_logos_keep_their_plain_names_alone(build, tmp_path):
    layout = tmp_path / "layout"
    (layout / "Assets").mkdir(parents=True)
    for name in build.logo_files():
        (layout / "Assets" / name).write_bytes(name.encode())
    (layout / "resources.pri").write_bytes(b"x")
    build.plain_logos(layout)
    assert sorted(p.name for p in (layout / "Assets").iterdir()) == sorted(build.LOGOS)
    assert (layout / "Assets" / "StoreLogo.png").read_bytes() == b"StoreLogo.scale-100.png"
    assert not (layout / "resources.pri").exists()


def test_makepri_s_config_loses_its_packaging_element(build, tmp_path):
    config_file = tmp_path / "priconfig.xml"
    config_file.write_text('<?xml version="1.0" encoding="utf-8"?><resources targetOsVersion="10.0.0">'
                           '<index root="\\" startIndexAt="\\"><default><qualifier name="Language" value="en-US"/>'
                           '</default></index><packaging><autoResourcePackage qualifier="Language"/></packaging>'
                           "</resources>", "utf-8")
    build.strip_packaging(config_file)
    root = ET.parse(config_file).getroot()
    assert root.find("packaging") is None and root.find("index") is not None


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
                     "pyproject.toml", "CHANGELOG.md", "README.ja.md", "tools/build_msix.py",
                     "tools/msix-licences/Apache-2.0.txt"):
        assert left_out not in files, left_out
    assert not [f for f in files if f.startswith(("tests/", "tools/", ".github/", "docs/media/"))]
    assert not [f for f in files if build.forbidden("app/" + f)]
    assert build.LICENCES_FILE not in names  # (made by the build, never in the checkout)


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


@pytest.mark.parametrize("rel, why", [
    ("Lib/site-packages/numpy/random/tests/data/sfc64_np126.pkl.gz", "tests"),
    ("Lib/site-packages/networkx/algorithms/flow/tests/gl1.gpickle.bz2", "tests"),
    ("Lib/site-packages/sympy/core/tests/test_basic.py", "tests"),
    ("Lib/site-packages/torch/include/ATen/ATen.h", "building"),
    ("Lib/site-packages/torch/lib/torch_cpu.lib", "building"),
    ("Lib/site-packages/networkx/generators/atlas.dat.gz", "atlas"),
    ("Lib/site-packages/setuptools/cli-64.exe", "launchers"), ("Lib/site-packages/setuptools/gui.exe", "launchers"),
    ("Lib/site-packages/setuptools/cli-arm64.exe", "launchers"), ("Lib/site-packages/torch/bin/protoc.exe", "protoc"),
    ("Lib/site-packages/cv2/opencv_videoio_ffmpeg4110_64.dll", "FFmpeg"),
    ("python-3.13.17-amd64.exe", "installer"), ("tcl/nmake/x86_64-w64-mingw32-nmakehlp.exe", "build helper"),
    ("Lib/venv/scripts/nt/venvlauncher.exe", "venv"), ("Lib/ensurepip/_bundled/pip-26.0-py3-none-any.whl", "pip"),
    # what something runs stays: numpy.testing and torch.testing are imported at run time, a file named test too
    ("Lib/site-packages/numpy/testing/__init__.py", None), ("Lib/site-packages/torch/testing/_internal/x.py", None),
    ("Lib/site-packages/numpy/_core/_test.py", None), ("Lib/site-packages/sympy/testing/x.py", None),
    ("Lib/site-packages/torch/lib/torch_cpu.dll", None), ("Lib/site-packages/torch/lib/libiomp5md.dll", None),
    ("Lib/site-packages/torch/lib/uv.dll", None), ("Lib/site-packages/setuptools/__init__.py", None),
    ("Lib/site-packages/networkx/generators/atlas.py", None), ("Lib/site-packages/cv2/cv2.pyd", None),
    ("python.exe", None), ("pythonw.exe", None), ("python313.dll", None), ("DLLs/tcl86t.dll", None),
    ("tcl/tcl8.6/init.tcl", None), ("Lib/venv/__init__.py", None), ("Lib/ensurepip/__init__.py", None),
    ("Lib/site-packages/tests_helper.py", None), ("Lib/site-packages/foo/tests", None)])
def test_what_nothing_runs_is_left_out_by_name_and_nothing_else(build, rel, why):
    said = build.pruned(rel)
    if why is None:
        assert said is None, said
    else:
        assert said and why.lower() in said.lower(), said


def test_the_pruning_deletes_only_what_it_names_and_never_a_file_the_run_used(build, tmp_path):
    python = tmp_path / "python"
    for rel in ("python.exe", "python-3.13.17-amd64.exe", "Lib/site-packages/numpy/tests/test_a.py",
                "Lib/site-packages/numpy/testing/__init__.py", "Lib/site-packages/setuptools/cli.exe",
                "Lib/site-packages/torch/bin/protoc.exe"):
        (python / rel).parent.mkdir(parents=True, exist_ok=True)
        (python / rel).write_bytes(b"12345")
    with pytest.raises(build.BuildError, match="used by the program's run"):
        build.prune(python, {"lib/site-packages/numpy/tests/test_a.py"})
    assert (python / "Lib/site-packages/numpy/tests/test_a.py").is_file()  # (nothing deleted)
    left_out = build.prune(python, {"python.exe", "lib/site-packages/numpy/testing/__init__.py"})
    assert sorted(p.relative_to(python).as_posix() for p in python.rglob("*") if p.is_file()) == [
        "Lib/site-packages/numpy/testing/__init__.py", "python.exe"]
    assert not (python / "Lib/site-packages/numpy/tests").exists() and not (python / "Lib/site-packages/torch").exists()
    assert sum(n["files"] for n in left_out.values()) == 4 and sum(n["bytes"] for n in left_out.values()) == 20


def test_the_run_before_and_after_is_compared_import_by_import(build):
    before = {"imported": ["a", "b", "c"], "exercised": {"torch": "ok", "tcl": "ok", "cv2": "Error: x"}}
    after = {"imported": ["a", "c"], "exercised": {"torch": "ok", "tcl": "TclError: y", "cv2": "Error: x"}}
    assert build.compare_runs(before, after) == ["import b", "tcl: TclError: y"]
    assert build.compare_runs(before, before) == []
    for code in (build.EXERCISE, build.VERIFY):
        ast.parse(code)
    for needed in ("numpy.testing", "torch.testing", "networkx.generators.atlas", "sys.addaudithook",
                   '"ctypes.dlopen"', "EnumProcessModules", "os._exit(0)"):
        assert needed in build.EXERCISE, needed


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
    "app/docs/PACKAGE_LICENSES.txt", "app/taslation-packaged.txt", "python/DLLs/_tkinter.pyd",
    "python/python313._pth", "python/Lib/site-packages/torch/lib/torch_cpu.dll", "Assets/StoreLogo.png",
    "Assets/Square44x44Logo.targetsize-16_altform-unplated.png", "resources.pri", "AppxManifest.xml"])
def test_what_may_be_in_the_package(build, rel):
    assert build.forbidden(rel) is None


def test_the_check_wants_what_the_models_helpers_need(build, tmp_path):
    """The helper processes of taslation/ocr/ggml: their module, ggml's libraries with a processor backend, safetensors'
    numpy part."""
    layout = _layout(build, tmp_path / "layout")
    before = build.check_layout(layout)
    for rel in build.HELPER_FILES:
        (layout / rel).rename(layout / "aside")
        assert f"{rel}: missing" in build.check_layout(layout) and f"{rel}: missing" not in before, rel
        (layout / "aside").rename(layout / rel)
    (layout / "app" / "engine" / "ggml-cpu-x64.dll").unlink()
    assert any("no ggml-cpu-*.dll" in p for p in build.check_layout(layout))


def _layout(build, folder: Path) -> Path:
    for rel in ("app/engine/llama-server.exe", "app/engine/ggml-vulkan.dll", "app/taslation/__main__.py",
                "app/setup_models.py", "app/engine-pin.json", "app/docs/PACKAGE_LICENSES.txt", "python/pythonw.exe",
                "python/python.exe", "python/python313.dll", "python/DLLs/_tkinter.pyd",
                "python/Lib/site-packages/distutils-precedence.pth", "app/engine/ggml-cpu-x64.dll", *build.HELPER_FILES,
                *(f"Assets/{name}" for name in build.LOGOS)):
        (folder / rel).parent.mkdir(parents=True, exist_ok=True)
        (folder / rel).write_bytes(b"x")
    (folder / "app" / packaged.MARKER).write_text(build.MARKER_TEXT, "utf-8")
    (folder / "python" / build.pth_name(folder / "python")).write_text("\n".join(build.PTH_LINES) + "\n", "utf-8")
    (folder / "AppxManifest.xml").write_text(build.manifest("1.2.3"), "utf-8")
    pin = json.loads(filled_pin())
    (folder / "app" / "engine-pin.json").write_text(build.package_pin(filled_pin())[0], "utf-8")
    (folder / "app" / "engine" / "ggml-vulkan.dll").write_bytes(TEST_DLL)
    for name in build.BUILD_TEXTS:
        (folder / "app" / "engine" / name).write_text("x", "utf-8")
    entry = pin["gpu_builds"]["vulkan"]
    (folder / "app" / "engine" / "engine-installed.json").write_text(json.dumps(
        {"tag": pin["tag"], "variant": "vulkan", "build": {"name": "vulkan", "file": entry["file"],
                                                           "sha256": entry["sha256"], "dll": "ggml-vulkan.dll",
                                                           "dll_sha256": entry["dll_sha256"]}}), "utf-8")
    return folder


def test_the_layout_check_names_what_is_wrong(build, tmp_path):
    layout = _layout(build, tmp_path / "layout")
    assert build.check_layout(layout) == []
    (layout / "Assets" / "StoreLogo.png").unlink()
    (layout / "app" / "engine" / "ggml-cuda.dll").write_bytes(b"x")
    (layout / "app" / packaged.MARKER).unlink()
    (layout / "python" / "Lib" / "site-packages" / "taslation-app.pth").write_text("..\\..\\..\\app\n", "utf-8")
    (layout / "Assets" / "Square150x150Logo.png").write_bytes(b"x" * build.IMAGE_LIMIT)
    (layout / "python" / "python313._pth").write_text("DLLs\nLib\nimport site\n", "utf-8")
    problems = build.check_layout(layout)
    assert any(p.startswith("Assets/StoreLogo.png: named by the manifest") for p in problems)
    assert any(p.startswith("app/engine/ggml-cuda.dll: a CUDA file") for p in problems)
    assert any(packaged.MARKER in p for p in problems)
    assert any(p.startswith("python/Lib/site-packages/taslation-app.pth: a .pth file") for p in problems)
    assert any(p.startswith("Assets/Square150x150Logo.png: 204800 bytes") for p in problems)
    assert any(p.startswith("python/python313._pth: missing or not the lines") for p in problems)
    assert not any("distutils-precedence.pth" in p for p in problems)


def _setup_models():
    return _load("setup_models_package_pin", ROOT / "setup_models.py")


def test_the_package_s_engine_pin_keeps_the_vulkan_build_alone_and_setup_models_reads_it(build, tmp_path):
    """engine-pin.json goes into the package with gpu_builds.vulkan alone (TASlation's ggml-vulkan.dll, the engine of
    every Windows computer with a GPU): every other key as the checkout has it, and setup_models.py and the program
    read it - the build there for the Vulkan variant, for every GPU."""
    from taslation import llama_server, osys

    text = filled_pin()
    checkout = json.loads(text)
    assert build.PIN_FILE == llama_server.PIN_FILE and build.PIN_BUILDS == llama_server.BUILDS_KEY
    # (the package's DLL by Windows' name on every system: the package is Windows', llama_server's VULKAN_DLL this one's)
    assert build.PACKAGE_BUILD == llama_server.BUILD_VULKAN
    assert build.PACKAGE_DLL == llama_server.library_name("vulkan", osys.WINDOWS)
    with_another = json.dumps({**checkout, "gpu_builds": {**checkout["gpu_builds"], "other": {"variant": "cuda"}}})
    packed, left_out = build.package_pin(with_another)
    data = json.loads(packed)
    assert left_out == ["other"] and list(data[build.PIN_BUILDS]) == ["vulkan"]
    assert data == checkout
    app = tmp_path / "app"
    app.mkdir()
    (app / "engine-pin.json").write_text(packed, "utf-8")
    setup_models = _setup_models()
    pin = setup_models.read_engine_pin(app / "engine-pin.json")
    got = setup_models.engine_build(pin, "vulkan", "vulkan")
    assert got is not None and got["dll_sha256"] == checkout["gpu_builds"]["vulkan"]["dll_sha256"]
    assert setup_models.engine_build(pin, "vulkan", "cpu") is None
    if osys.family() == osys.WINDOWS:
        assert sorted(llama_server.pinned_builds(app)) == ["vulkan"]
    with pytest.raises(build.BuildError):
        build.package_pin("[]")


def test_a_pin_with_placeholders_stops_the_build_plainly(build):
    """No package with a ggml-vulkan.dll that cannot be checked: the pin's gpu_builds.vulkan with placeholders - the
    field, or a SHA-256 of zeros - is refused, and build() refuses it first of all, before anything is downloaded."""
    setup_models = _setup_models()
    checkout = json.loads(filled_pin())
    entry = checkout["gpu_builds"]["vulkan"]
    cases = [{**entry, "placeholder": "PLACEHOLDER"}, {**entry, "sha256": "0" * 64}, {**entry, "dll_sha256": "0" * 64}]
    for case in cases:
        assert build.build_placeholder(case) and setup_models.build_placeholder(case)
        with pytest.raises(build.BuildError, match="PLACEHOLDERS"):
            build.package_build({**checkout, "gpu_builds": {"vulkan": case}})
        with pytest.raises(build.BuildError, match="PLACEHOLDERS"):
            build.package_pin(json.dumps({**checkout, "gpu_builds": {"vulkan": case}}))
    assert not build.build_placeholder(entry) and not setup_models.build_placeholder(entry)
    for wrong in ({"variant": "cpu"}, {"dll": "ggml-cuda.dll"}, {"tag": "b1"}, {"gpus": None}, {"bytes": 0},
                  {"sha256": "x"}, {"url": ""}):
        with pytest.raises(build.BuildError, match="not a build of"):
            build.package_build({**checkout, "gpu_builds": {"vulkan": {**entry, **wrong}}})
    with pytest.raises(build.BuildError, match="names no gpu_builds.vulkan"):
        build.package_build({**checkout, "gpu_builds": {}})
    real = json.loads((ROOT / "engine-pin.json").read_text("utf-8"))
    if build.build_placeholder(real["gpu_builds"]["vulkan"]):  # (the checkout's pin before the build's run is read)
        with pytest.raises(build.BuildError, match="PLACEHOLDERS"):
            build.package_build(real)
    tree = ast.parse(TOOL.read_text("utf-8"))
    body = ast.get_source_segment(TOOL.read_text("utf-8"),
                                  next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "build"))
    assert body.index("package_build(json.loads(pin_source))") < body.index("check_host()") < body.index("copy_python(")


def test_the_engine_zip_given_is_checked_against_the_pin(build, tmp_path):
    entry = build.package_build(json.loads(filled_pin()))
    good = tmp_path / entry["file"]
    good.write_bytes(TEST_ZIP)
    assert build.zip_problem(good, entry) is None
    bad = tmp_path / "other.zip"
    bad.write_bytes(TEST_ZIP[:-1] + b"?")
    assert "SHA-256" in build.zip_problem(bad, entry)
    bad.write_bytes(TEST_ZIP + b"!")
    assert "bytes, the pin names" in build.zip_problem(bad, entry)
    assert "not there" in build.zip_problem(tmp_path / "none.zip", entry)


def test_a_part_of_a_build_s_zip_is_never_in_the_package_but_its_files_are(build):
    """The build's ZIP never goes in (what setup_models.py unpacked from it does: its DLL, llama.cpp's licence text and
    TASlation's notice, beside the release's files); no CUDA file either."""
    setup_models = _setup_models()
    assert tuple(build.BUILD_TEXTS) == tuple(setup_models.ENGINE_BUILD_TEXTS)
    assert build.PLACEHOLDER_SHA256 == setup_models.PLACEHOLDER_SHA256
    entries = json.loads(filled_pin())[build.PIN_BUILDS].values()
    for name in [*(e["file"] for e in entries), "taslation-ggml-cuda-b1-tu11x.zip"]:
        assert build.BUILD_ZIP.match(name.lower()), name
        assert build.forbidden(f"app/.engine-download/{name}") and build.forbidden(f"app/engine/{name}")
    for name in setup_models.build_files("ggml-vulkan.dll"):
        assert build.forbidden(f"app/engine/{name}") is None, name
    assert build.forbidden("app/engine/ggml-cuda.dll")


def test_the_layout_check_names_a_pin_or_an_engine_that_is_not_the_pin_s_vulkan_build(build, tmp_path):
    layout = _layout(build, tmp_path / "layout")
    assert build.check_layout(layout) == []
    pin, stamp = layout / "app" / "engine-pin.json", layout / "app" / "engine" / "engine-installed.json"
    checkout = json.loads(filled_pin())
    pin.write_text(json.dumps({**checkout, "gpu_builds": {**checkout["gpu_builds"], "x": {}}}), "utf-8")
    assert any(p.startswith("app/engine-pin.json: not the checkout's pin with gpu_builds.vulkan alone (gpu_builds: "
                            "vulkan, x)") for p in build.check_layout(layout))
    pin.write_text(build.package_pin(filled_pin())[0], "utf-8")
    good = json.loads(stamp.read_text("utf-8"))
    for written, said in (({**good, "variant": "cuda"}, "the engine is 'cuda' of"),
                          ({**good, "tag": "b1"}, "the engine is 'vulkan' of 'b1', not"),
                          ({k: v for k, v in good.items() if k != "build"}, "the engine has llama.cpp's own"),
                          ({**good, "build": {**good["build"], "dll_sha256": "1" * 64}},
                           "the engine has TASlation's build 'vulkan' of other bytes"),
                          ({**good, "build": {**good["build"], "name": "tu11x"}},
                           "the engine has TASlation's build 'tu11x'")):
        stamp.write_text(json.dumps(written), "utf-8")
        assert any(p.startswith("app/engine/engine-installed.json: " + said) for p in build.check_layout(layout)), said
    stamp.write_text(json.dumps(good), "utf-8")
    assert build.check_layout(layout) == []
    (layout / "app" / "engine" / "ggml-vulkan.dll").write_bytes(b"llama.cpp's own")
    assert any(p.startswith("app/engine/ggml-vulkan.dll: not the bytes the pin names") for p in build.check_layout(layout))
    (layout / "app" / "engine" / "ggml-vulkan.dll").write_bytes(TEST_DLL)
    (layout / "app" / "engine" / "TASLATION-BUILD.txt").unlink()
    assert any(p.startswith("app/engine/TASLATION-BUILD.txt: missing") for p in build.check_layout(layout))
    (layout / "app" / "engine" / "TASLATION-BUILD.txt").write_text("x", "utf-8")
    stamp.unlink()
    assert "app/engine/engine-installed.json: not read (FileNotFoundError)" in build.check_layout(layout)
    # against a pin with placeholders nothing passes
    holder = {**checkout, "gpu_builds": {"vulkan": {**checkout["gpu_builds"]["vulkan"], "placeholder": "x"}}}
    assert any("PLACEHOLDERS" in p for p in build.engine_problems(layout, json.dumps(holder)))


def test_the_build_installs_the_vulkan_release_with_taslation_s_dll_from_the_package_s_pin(build):
    """build() writes the package's pin before setup_models.py --engine vulkan --engine-build vulkan runs from it (the
    ZIP given, if any, put where setup_models.py takes a whole download up, after the build checked it), and stops when
    the engine is not the pin's build."""
    assert build.PACKAGE_ENGINE == "vulkan" and build.PACKAGE_BUILD == "vulkan"
    tree = ast.parse(TOOL.read_text("utf-8"))
    body = ast.get_source_segment(TOOL.read_text("utf-8"),
                                  next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "build"))
    setup_models = _setup_models()
    assert build.ENGINE_DOWNLOADS == setup_models.ENGINE_DOWNLOADS
    checked = body.index("wrong = zip_problem(engine_zip, engine_build)")
    pin_at = body.index("package_pin(pin_source)")
    placed = body.index('shutil.copyfile(engine_zip, downloads / engine_build["file"])')
    engine_at = body.index('"--engine", PACKAGE_ENGINE, "--engine-build", PACKAGE_BUILD]')
    assert checked < pin_at < placed < engine_at < body.index("wrong = engine_problems(layout, pin_source)")
    assert '"engine": engine_facts' in body


def test_the_packaged_program_never_installs_an_engine_and_doctor_names_the_package_s_repair(build, tmp_path,
                                                                                            as_package, monkeypatch):
    """The package's setup window downloads models and fonts alone (setup_models.py --package-setup: no engine), no
    module of the program starts setup_models.py --engine, and doctor's lines on the Vulkan engine in a package name
    TASlation's build, and Windows' repair where its file is not the one the package put there; doctor does not look
    for the C++ runtime in System32 in a package."""
    from taslation import cli, llama_server, osys

    setup_models = _setup_models()
    source = ast.get_source_segment((ROOT / "setup_models.py").read_text("utf-8"),
                                    next(n for n in ast.parse((ROOT / "setup_models.py").read_text("utf-8")).body
                                         if isinstance(n, ast.FunctionDef) and n.name == "setup_package"))
    assert "install_engine" not in source and "engine" not in source.lower().replace("engines", "")
    for path in (ROOT / "taslation").rglob("*.py"):
        text = path.read_text("utf-8")
        assert '"--engine"' not in text and "'--engine'" not in text and "--engine-build" not in text, path
    # a package is Windows' alone: on another system the doctor's look is made as on Windows (its DLL's name, its
    # installer's)
    monkeypatch.setattr(osys, "family", lambda platform=None: osys.WINDOWS)
    monkeypatch.setattr(llama_server, "VULKAN_DLL", llama_server.library_name("vulkan", osys.WINDOWS))
    layout = _layout(build, tmp_path / "layout")
    app = layout / "app"
    (app / "engine" / "llama-server.exe").write_bytes(b"x")
    exe = app / "engine" / "llama-server.exe"
    lines = cli.backend_lines(exe, app, gpu="NVIDIA GeForce GTX 1660 Ti")
    assert len(lines) == 1 and "TASlation's build for every GPU" in lines[0] and "install.cmd" not in lines[0]
    (app / "engine" / "ggml-vulkan.dll").write_bytes(b"changed")
    lines = cli.backend_lines(exe, app, gpu="AMD Radeon RX 7600")
    assert lines == ["  ggml-vulkan.dll: not the file the package put there (not TASlation's build vulkan) -> "
                     + cli.PACKAGE_REPAIR]
    assert setup_models.build_installed(json.loads((app / "engine" / "engine-installed.json").read_text("utf-8"))) \
        == ("vulkan", json.loads(filled_pin())["gpu_builds"]["vulkan"]["sha256"])
    assert cli.vc_runtime_line(tmp_path / "an empty System32") is None


def test_with_resources_pri_a_logo_is_there_as_its_scale_variants(build, tmp_path):
    layout = _layout(build, tmp_path / "layout")
    for name in build.LOGOS:
        (layout / "Assets" / name).unlink()
        (layout / "Assets" / name.replace(".png", ".scale-200.png")).write_bytes(b"x")
    assert any("named by the manifest, not there" in p for p in build.check_layout(layout))
    (layout / "resources.pri").write_bytes(b"x")
    assert build.check_layout(layout) == []


def test_the_trial_manifest_beside_the_layout_is_checked_too(build, tmp_path):
    layout = _layout(build, tmp_path / "layout")
    (tmp_path / build.MANIFEST_FILES["trial"]).write_text(build.manifest("1.2.3", form="trial"), "utf-8")
    assert build.check_layout(layout) == []
    (layout / "python" / "python.exe").unlink()
    assert "python/python.exe: named by the manifest, not there" in build.check_layout(layout)


def test_the_sizes_count_each_part_once(build, tmp_path):
    layout = _layout(build, tmp_path / "layout")
    sizes = build.sizes(layout)
    parts = sum(v for k, v in sizes.items() if k != "total" and not k.startswith("of which"))
    assert sizes["total"] == parts + (layout / "AppxManifest.xml").stat().st_size


def test_the_pth_file_sits_beside_python_s_dll_and_reaches_the_app_folder(build, tmp_path):
    import ntpath

    (tmp_path / "python313.dll").write_bytes(b"x")
    (tmp_path / "python3.dll").write_bytes(b"x")
    assert build.pth_name(tmp_path) == "python313._pth"
    (tmp_path / "python314.dll").write_bytes(b"x")
    with pytest.raises(build.BuildError):
        build.pth_name(tmp_path)
    # (Python joins a ._pth file's lines to its folder; no `import site` line: no site, no user site)
    assert ntpath.normpath(ntpath.join("C:\\pkg\\python", build.PTH_LINES[-1])) == "C:\\pkg\\app"
    assert "import site" not in build.PTH_LINES and build.PTH_LINES[:3] == ("DLLs", "Lib", "Lib\\site-packages")


def test_findings_name_the_programs_archives_and_names_the_kit_would_flag(build, tmp_path):
    layout = _layout(build, tmp_path / "layout")
    assert build.findings(layout) == {"executables": [], "archives": [], "non_ascii_names": []}
    for rel in ("python/Lib/site-packages/x/helper.exe", "python/Lib/site-packages/x/data.json.gz",
                "app/docs/caf\u00e9.txt"):
        (layout / rel).parent.mkdir(parents=True, exist_ok=True)
        (layout / rel).write_bytes(b"x")
    found = build.findings(layout)
    assert found["executables"] == ["python/Lib/site-packages/x/helper.exe"]
    assert found["archives"] == ["python/Lib/site-packages/x/data.json.gz"]
    assert found["non_ascii_names"] == ["app/docs/caf\u00e9.txt"]


# ------------------------------------------------------------------------------------------------- the licences
def test_the_fallback_licence_texts_are_the_upstream_files_as_committed(build):
    import hashlib

    assert set(build.FALLBACK_SHA256) == {entry[1] for entry in build.FALLBACK_LICENCES.values()}
    for name, digest in build.FALLBACK_SHA256.items():
        data = (build.FALLBACK_DIR / name).read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha256(data).hexdigest() == digest, name
        assert all(b < 128 for b in data), name
    pin = json.loads((ROOT / "engine-pin.json").read_text("utf-8"))
    assert build.pinned_engine() == pin["tag"]
    for component, (stated, _name, url) in build.FALLBACK_LICENCES.items():
        assert url.startswith("https://raw.githubusercontent.com/") and url.endswith("/LICENSE")
        assert build.fallback_text(component, stated[0])[0] == url.replace("{engine}", pin["tag"])
    assert build.fallback_text("llama.cpp", "MIT")[0] == (  # (at the release engine-pin.json pins)
        f"https://raw.githubusercontent.com/ggml-org/llama.cpp/{pin['tag']}/LICENSE")
    assert "Apache License" in build.fallback_text("tokenizers", "Apache Software License")[1]
    assert "The ggml authors" in build.fallback_text("llama.cpp", "MIT")[1]
    assert build.fallback_text("tokenizers", "MIT") is None  # (a text only for the licence it is)
    assert build.fallback_text("numpy", "BSD-3-Clause") is None


def _dist(site: Path, name: str, version: str, meta: str, files: dict[str, str] | None = None) -> Path:
    info = site / f"{name}-{version}.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_text(f"Metadata-Version: 2.4\nName: {name}\nVersion: {version}\n{meta}", "utf-8")
    for rel, text in (files or {}).items():
        (info / rel).parent.mkdir(parents=True, exist_ok=True)
        (info / rel).write_text(text, "utf-8")
    return info


def test_the_licences_file_names_every_component_with_its_texts_and_what_to_look_at(build, tmp_path):
    layout = tmp_path / "layout"
    site = layout / "python" / "Lib" / "site-packages"
    site.mkdir(parents=True)
    (layout / "python" / "LICENSE.txt").write_text("PSF LICENSE AGREEMENT\n", "utf-8")
    _dist(site, "numpy", "2.5.5", "License-Expression: BSD-3-Clause AND 0BSD\n", {"licenses/LICENSE.txt": "numpy's"})
    _dist(site, "tokenizers", "0.23.3", "Classifier: License :: OSI Approved :: Apache Software License\n")
    _dist(site, "tqdm", "4.70.1", "License-Expression: MPL-2.0 AND MIT\n", {"LICENCE": "tqdm's"})
    _dist(site, "manga", "1.0", "License: Apache License\n  Version 2.0, January 2004\n", {"COPYING": "x"})
    sbom = {"components": [{"name": "colored", "version": "3.1.1", "licenses": [{"license": {"id": "MPL-2.0"}}],
                            "purl": "pkg:cargo/colored@3.1.1"},
                           {"name": "serde", "version": "1", "licenses": [{"expression": "MIT OR Apache-2.0"}]}]}
    _dist(site, "hf-xet", "1.8.0", "License-Expression: Apache-2.0\n",
          {"licenses/LICENSE": "hf's", "sboms/hf.cyclonedx.json": json.dumps(sbom)})
    (site / "numpy.libs").mkdir()
    (site / "numpy.libs" / "libscipy_openblas64_-abc.dll").write_bytes(b"x")
    (layout / "app" / "engine").mkdir(parents=True)
    (layout / "app" / "engine" / "LICENSE-LLVM-OpenMP").write_text("LLVM's", "utf-8")
    text, facts = build.package_licences(layout, "b1")  # (a release's tag, as engine-pin.json gives it)
    assert facts["components"] == 1 + 5 + 1  # (Python, the five, llama.cpp)
    for line in ("- Python ", "- numpy 2.5.5: BSD-3-Clause AND 0BSD", "- tokenizers 0.23.3: Apache Software License",
                 "- manga 1.0: Apache License", "- llama.cpp (the translation program, app\\engine) b1: MIT"):
        assert line in text, line
    assert "PSF LICENSE AGREEMENT" in text and "numpy's" in text and "LLVM's" in text
    assert "python/Lib/site-packages/numpy-2.5.5.dist-info/licenses/LICENSE.txt" in text  # (its place in the package)
    assert "python/Lib/site-packages/manga-1.0.dist-info/COPYING" in text
    assert "Apache License" in text and "The ggml authors" in text  # (the two fallbacks)
    assert sorted(f.split(":")[0] for f in facts["fallbacks"]) == ["llama.cpp (the translation program, app\\engine)",
                                                                   "tokenizers"]
    look = "\n".join(facts["to_look_at"])
    assert "tqdm 4.70.1: MPL-2.0 AND MIT" in look and "colored 3.1.1 (MPL-2.0" in look and "serde" not in look
    assert "source https://crates.io/crates/colored/3.1.1" in look  # (MPL-2.0 asks where the source is)
    assert "libscipy_openblas64_-abc.dll" in look and "GCC-exception" in look
    assert "numpy 2.5.5" not in look and all(ord(c) < 128 for c in text)


@pytest.mark.parametrize("purl, where", [
    ("pkg:cargo/colored@3.1.1", "https://crates.io/crates/colored/3.1.1"),
    ("pkg:cargo/option-ext@0.2.0?checksum=x", "https://crates.io/crates/option-ext/0.2.0"),
    ("pkg:pypi/tqdm@4.70.1", "https://pypi.org/project/tqdm/4.70.1/"),
    ("pkg:github/a/b@v1", "pkg:github/a/b@v1"), ("", "")])
def test_an_sbom_component_s_source_is_named_by_its_package_url(build, purl, where):
    assert build.source_of(purl) == where


def test_a_component_without_a_licence_text_stops_the_build(build, tmp_path):
    layout = tmp_path / "layout"
    site = layout / "python" / "Lib" / "site-packages"
    site.mkdir(parents=True)
    (layout / "python" / "LICENSE.txt").write_text("PSF\n", "utf-8")
    _dist(site, "loguru", "0.7.3", "Classifier: License :: OSI Approved :: MIT License\n")
    with pytest.raises(build.BuildError, match="no licence text for: loguru 0.7.3"):
        build.package_licences(layout)


# ------------------------------------------------------------------------------------------------- torch from conda-forge
# (tools/msix_native.py and tools/msix-conda-lock.json: nothing here downloads; the packages and DLLs are made here)
@pytest.fixture(scope="module")
def native(build):
    return build.native


def _pe(path: Path, imports: dict | None = None, delay: dict | None = None, exports=(),
        forwards: dict | None = None, linker: tuple[int, int] = (14, 44)) -> Path:
    """A minimal PE32+ file at *path*: one section at RVA 0x1000 holding its import, delay-import and export tables
    (*forwards*: exported names forwarded, 'module.name')."""
    import struct

    imports, delay, forwards = imports or {}, delay or {}, forwards or {}
    base, data = 0x1000, bytearray()

    def put(blob: bytes) -> int:
        while len(data) % 8:
            data.append(0)
        data.extend(blob)
        return base + len(data) - len(blob)

    def cstr(text: str) -> int:
        return put(text.encode("ascii") + b"\0")

    def thunks(names) -> int:
        rvas = [put(b"\0\0" + n.encode("ascii") + b"\0") for n in names]
        return put(b"".join(struct.pack("<Q", r) for r in rvas) + b"\0" * 8)

    descriptors = [(thunks(names), cstr(dll)) for dll, names in imports.items()]
    import_dir = put(b"".join(struct.pack("<IIIII", t, 0, 0, n, t) for t, n in descriptors) + b"\0" * 20) \
        if descriptors else 0
    delays = [(cstr(dll), thunks(names)) for dll, names in delay.items()]
    delay_dir = put(b"".join(struct.pack("<8I", 1, n, 0, 0, t, 0, 0, 0) for n, t in delays) + b"\0" * 32) \
        if delays else 0
    export_dir = export_size = 0
    names = sorted(set(exports) | set(forwards))
    if names:
        header = put(b"\0" * 40)
        name_rvas = [cstr(x) for x in names]
        targets = [cstr(forwards[x]) if x in forwards else base for x in names]
        funcs = put(b"".join(struct.pack("<I", t) for t in targets))
        table = put(b"".join(struct.pack("<I", r) for r in name_rvas))
        ordinals = put(b"".join(struct.pack("<H", i) for i in range(len(names))))
        struct.pack_into("<IIHHIIIIIII", data, header - base, 0, 0, 0, 0, cstr("x.dll"), 1, len(names), len(names),
                         funcs, table, ordinals)
        export_dir, export_size = header, base + len(data) - header
    raw = bytes(data) + b"\0" * (-len(data) % 0x200)
    optional = bytearray(240)
    struct.pack_into("<HBB", optional, 0, 0x20B, *linker)
    struct.pack_into("<I", optional, 108, 16)
    for i, (rva, size) in {0: (export_dir, export_size), 1: (import_dir, 20 * (len(descriptors) + 1)),
                           13: (delay_dir, 32 * (len(delays) + 1))}.items():
        struct.pack_into("<II", optional, 112 + 8 * i, rva, size if rva else 0)
    head = bytearray(0x200)
    head[0:2] = b"MZ"
    struct.pack_into("<I", head, 0x3C, 0x40)
    head[0x40:0x44] = b"PE\0\0"
    struct.pack_into("<HHIIIHH", head, 0x44, 0x8664, 1, 0, 0, 0, 240, 0x2022)
    head[0x58:0x58 + 240] = optional
    head[0x148:0x170] = struct.pack("<8sIIIIIIHHI", b".data", len(raw), base, len(raw), 0x200, 0, 0, 0, 0, 0xC0000040)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(bytes(head) + raw)
    return path


def _info(native, imports=None, delay=None, exports=(), forwards=None, linker="14.44"):
    return native.PEInfo(0x8664, {k.lower(): set(v) for k, v in (imports or {}).items()},
                         {k.lower(): set(v) for k, v in (delay or {}).items()}, set(exports) | set(forwards or {}),
                         dict(forwards or {}), linker)


LLVM_SAYS = {"CompanyName": "LLVM", "ProductName": "LLVM* OpenMP* Runtime Library",
             "LegalCopyright": "Copyright (c) 1997-2019 Intel Corporation.  All rights reserved."}
INTEL_SAYS = {"CompanyName": "Intel Corporation", "ProductName": "Intel(R) OpenMP* Runtime Library",
              "FileDescription": "Intel(R) OpenMP* Runtime Library", "version": "5.0.2026.213"}
VCOMP_FIVE = ["_vcomp_barrier", "_vcomp_for_static_end", "_vcomp_for_static_simple_init_i8", "_vcomp_fork",
              "_vcomp_set_num_threads"]
TORCH_LIB = "python/Lib/site-packages/torch/lib"


def test_the_lock_names_each_package_with_its_address_digest_size_and_licence(native):
    data = LOCK_FILE.read_bytes()
    assert all(b < 128 for b in data)
    lock = native.read_lock()
    assert native.lock_problems(lock) == [] and lock["torch_version"] == "2.15.0"
    by = {p["name"]: p for p in lock["packages"]}
    assert set(by) == {"pytorch", "libtorch", "llvm-openmp", "mkl", "libblas", "libcblas", "libabseil",
                       "libprotobuf", "fmt", "sleef", "libuv", "libzlib"}
    assert by["pytorch"]["build"].startswith("cpu_mkl_py313_") and by["libtorch"]["build"].startswith("cpu_mkl_")
    assert by["llvm-openmp"]["licence"] == "Apache-2.0 WITH LLVM-exception"
    assert by["mkl"]["licence"] == "LicenseRef-IntelSimplifiedSoftwareOct2022"
    assert by["libblas"]["build"].endswith("_mkl") and by["libcblas"]["build"].endswith("_mkl")
    for p in lock["packages"]:
        assert p["url"] == "https://conda.anaconda.org/conda-forge/win-64/" + p["file"] and p["gives"], p["name"]
        assert not re.search(r"\bL?GPL", p["licence"]), p["name"]
    # what is not taken: Intel's OpenMP never, TBB (and the LGPL behind it) nor Microsoft's runtime from conda
    assert "intel-openmp" not in by and "tbb" not in by and "vc14_runtime" not in by and "vcomp14" not in by
    assert "LGPL" in lock["not_taken"]["tbb"] and "not taken from conda-forge" in lock["not_taken"]["vc14_runtime"]


@pytest.mark.parametrize("change, said", [
    (lambda lock: lock["packages"][0].update(url="https://example.org/x.conda"), "address is not the channel's"),
    (lambda lock: lock["packages"][1].update(sha256="abc"), "not a SHA-256"),
    (lambda lock: lock["packages"][2].update(size=0), "has no size"),
    (lambda lock: lock["packages"].append(dict(lock["packages"][3])), "twice"),
    (lambda lock: lock["not_taken"].update(mkl="x"), "both taken and not taken"),
    (lambda lock: lock["not_taken"].update(tbb=" "), "without a reason"),
    (lambda lock: lock["python_requirements"].append("optree>=0.13"), "not_taken does not say so"),
    (lambda lock: lock["packages"][0].update(file="pytorch.conda"), "not pytorch-"),
    (lambda lock: lock.update(channel="https://repo.example.org/"), "not conda-forge's"),
    (lambda lock: lock.update(packages=lock["packages"][1:]), "pytorch and libtorch")])
def test_what_is_wrong_with_a_lock_is_named(native, change, said):
    lock = json.loads(LOCK_FILE.read_text("utf-8"))
    lock["not_taken"].pop("optree")  # (so that a requirement of it is one not_taken does not name)
    change(lock)
    assert any(said in p for p in native.lock_problems(lock)), native.lock_problems(lock)


def test_every_dependency_the_packages_name_is_taken_or_said_not_to_be(native):
    lock = native.read_lock()
    # what the locked packages' index.json files name (read from conda-forge's packages; the build reads them again)
    depends = {
        "pytorch": ["filelock", "fmt >=12.1.0,<12.2.0a0", "fsspec >=0.8.5", "jinja2", "libabseil * cxx17*",
                    "libblas * *mkl", "libcblas >=3.11.0,<4.0a0", "libprotobuf >=7.35.1,<7.35.2.0a0",
                    "libtorch 2.15.0 cpu_mkl_h77cb779_104", "libuv >=1.52.1,<2.0a0", "libzlib >=1.3.2,<2.0a0",
                    "llvm-openmp >=23.1.7", "mkl >=2026.2.1,<2027.0a0", "networkx >=2.5.1", "numpy >=1.25,<3",
                    "optree >=0.13.0", "pybind11", "pybind11-abi 12", "python >=3.13,<3.14.0a0",
                    "python_abi 3.13.* *_cp313", "scikit-build-core", "setuptools >=77.0.3", "sleef >=3.9.0,<4.0a0",
                    "sympy >=1.13.3", "typing_extensions >=4.13.0", "ucrt >=10.0.20348.0", "vc >=14.3,<15",
                    "vc14_runtime >=14.44.35211"],
        "mkl": ["llvm-openmp >=23.1.6", "tbb >=2023.2.0", "ucrt >=10.0.20348.0", "vc >=14.3,<15",
                "vc14_runtime >=14.44.35211"],
        "libblas": ["mkl >=2026.1.0,<2027.0a0"], "libcblas": ["libblas 3.11.0 12_h8455456_mkl"], "llvm-openmp": []}
    assert native.closure_problems(lock, depends) == []
    depends["libtorch"] = ["intel-openmp >=2026"]
    assert native.closure_problems(lock, depends) == [
        "intel-openmp (which libtorch needs: 'intel-openmp >=2026') is neither taken nor said not to be"]
    assert native.spec_name("libabseil * cxx17*") == "libabseil" and native.spec_name("numpy>=1.25") == "numpy"


def test_a_package_is_downloaded_once_and_checked_against_the_lock(native, tmp_path):
    import hashlib
    import io

    body = b"a conda package"
    package = {"name": "fmt", "file": "fmt-1-h_0.conda", "url": "https://conda.anaconda.org/conda-forge/win-64/fmt",
               "size": len(body), "sha256": hashlib.sha256(body).hexdigest()}
    calls = []

    def opener(request, timeout):
        calls.append(request.full_url)
        return io.BytesIO(body)

    got = native.fetch(package, tmp_path, opener=opener)
    assert got.read_bytes() == body and len(calls) == 1
    assert native.fetch(package, tmp_path, opener=opener) == got and len(calls) == 1  # (kept, checked again)
    with pytest.raises(native.NativeError, match="SHA-256"):
        native.fetch({**package, "file": "other.conda", "sha256": "0" * 64}, tmp_path,
                     opener=lambda r, timeout: io.BytesIO(body), tries=1)
    assert not list(tmp_path.glob("*.part"))


def _conda(path: Path, files: dict[str, bytes], index: dict, licences: dict[str, str] | None = None,
           placeholders=()) -> Path:
    """A .conda at *path* whose two members are plain tars (the tests' reader of zstd untars them)."""
    import io
    import tarfile
    import zipfile

    def tar(members: dict[str, bytes]) -> bytes:
        out = io.BytesIO()
        with tarfile.open(fileobj=out, mode="w") as t:
            for name, blob in members.items():
                entry = tarfile.TarInfo(name)
                entry.size = len(blob)
                t.addfile(entry, io.BytesIO(blob))
        return out.getvalue()

    paths = {"paths": [{"_path": rel, **({"prefix_placeholder": "/x"} if rel in placeholders else {})}
                       for rel in files]}
    info = {"info/index.json": json.dumps(index).encode(), "info/paths.json": json.dumps(paths).encode(),
            **{f"info/licenses/{k}": v.encode() for k, v in (licences or {}).items()}}
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("metadata.json", "{}")
        z.writestr(f"info-{path.stem}.tar.zst", tar(info))
        z.writestr(f"pkg-{path.stem}.tar.zst", tar(files))
    return path


def _untar(archive: Path, dest: Path) -> None:
    import tarfile

    with tarfile.open(archive) as t:
        t.extractall(dest, filter="data")


def test_a_conda_package_is_unpacked_and_placed_in_site_packages_torch_lib_or_beside_python(native, tmp_path):
    python = tmp_path / "python"
    python.mkdir()
    files = {"share/doc/libtorch/licensing/third-party-programs.txt": b"tpp",
             "share/doc/libtorch/licensing/same.txt": b"BSD",
             "Lib/site-packages/torch/__init__.py": b"x", "Lib/site-packages/torch/__pycache__/a.cpython-313.pyc": b"c",
             "Library/bin/torch_cpu.dll": b"dll", "Library/bin/protoc.exe": b"exe", "Library/include/a.h": b"h",
             "Library/lib/torch.lib": b"lib", "Scripts/torchrun.exe": b"exe"}
    folder = native.unpack(_conda(tmp_path / "libtorch-1-h_0.conda", files, {"name": "libtorch"}, {"LICENSE": "BSD"}),
                           tmp_path / "unpacked", _untar)
    assert native.index_of(folder) == {"name": "libtorch"} and len(native.paths_of(folder)) == len(files)
    # (MKL's package keeps its third-party notices among its files; a text given twice is given once)
    assert native.licence_files(folder) == [("info/licenses/LICENSE", "BSD"),
                                            ("share/doc/libtorch/licensing/third-party-programs.txt", "tpp")]
    placed = native.place(folder, python, "libtorch")
    assert placed == {"Lib/site-packages/torch/__init__.py": "libtorch",
                      "Lib/site-packages/torch/lib/torch_cpu.dll": "libtorch"}
    assert (python / "Lib/site-packages/torch/lib/torch_cpu.dll").read_bytes() == b"dll"
    with pytest.raises(native.NativeError, match="would take the place of"):
        native.place(folder, python, "libtorch")
    mkl = native.unpack(_conda(tmp_path / "mkl-1-h_0.conda", {"Library/bin/mkl_rt.2.dll": b"m"}, {"name": "mkl"}),
                        tmp_path / "mkl", _untar)
    assert native.place(mkl, python, "mkl") == {"mkl_rt.2.dll": "mkl"} and (python / "mkl_rt.2.dll").is_file()
    marked = native.unpack(_conda(tmp_path / "fmt-1-h_0.conda", {"Library/bin/fmt.dll": b"f"}, {"name": "fmt"},
                                  placeholders=("Library/bin/fmt.dll",)), tmp_path / "fmt", _untar)
    with pytest.raises(native.NativeError, match="prefix placeholder"):
        native.place(marked, python, "fmt")
    import zipfile

    with zipfile.ZipFile(tmp_path / "bad.conda", "w") as z:
        z.writestr("other.txt", "x")
    with pytest.raises(native.NativeError, match="not a .conda"):
        native.unpack(tmp_path / "bad.conda", tmp_path / "bad", _untar)


@pytest.mark.parametrize("rel, package, to", [
    ("Lib/site-packages/torch/__init__.py", "pytorch", "Lib/site-packages/torch/__init__.py"),
    ("Lib/site-packages/torch/_C.cp313-win_amd64.pyd", "pytorch", "Lib/site-packages/torch/_C.cp313-win_amd64.pyd"),
    ("Lib/site-packages/torch/__pycache__/x.cpython-313.pyc", "pytorch", None),
    ("Library/bin/torch_python.dll", "pytorch", "Lib/site-packages/torch/lib/torch_python.dll"),
    ("Library/bin/torch_cpu.dll", "libtorch", "Lib/site-packages/torch/lib/torch_cpu.dll"),
    ("Library/bin/libomp.dll", "llvm-openmp", "Lib/site-packages/torch/lib/libomp.dll"),
    ("Library/bin/libiomp5md.dll", "llvm-openmp", "Lib/site-packages/torch/lib/libiomp5md.dll"),
    ("Library/bin/mkl_rt.2.dll", "mkl", "mkl_rt.2.dll"), ("Library/bin/mkl_avx512.2.dll", "mkl", "mkl_avx512.2.dll"),
    ("Library/bin/protoc.exe", "libprotobuf", None), ("Library/include/torch/x.h", "libtorch", None),
    ("Library/lib/libomp.lib", "llvm-openmp", None), ("Library/share/cmake/x.cmake", "libtorch", None),
    ("Scripts/torchrun.exe", "pytorch", None), ("zlib.dll", "libzlib", None), ("share/mkl/x.txt", "mkl", None)])
def test_where_each_file_of_a_conda_package_goes(native, rel, package, to):
    assert native.placement(rel, package) == to


@pytest.mark.parametrize("importer, dll, said", [
    ("python/mkl_tbb_thread.3.dll", "tbb12.dll", "TBB"), ("python/mkl_tbb_thread.dll", "TBB12.dll", "TBB"),
    ("python/mkl_blacs_msmpi_lp64.2.dll", "msmpi.dll", "Microsoft MPI"),
    ("python/mkl_blacs_msmpi_ilp64.2.dll", "msmpi.dll", "Microsoft MPI"),
    ("python/mkl_blacs_intelmpi_ilp64.2.dll", "impi.dll", "Intel MPI"),
    # nothing else: another file, another DLL, another file of MKL
    ("python/mkl_tbb_thread.3.dll", "msmpi.dll", None), ("python/mkl_core.3.dll", "tbb12.dll", None),
    ("python/Lib/site-packages/torch/lib/torch_cpu.dll", "tbb12.dll", None),
    ("python/mkl_blacs_msmpi_lp64.2.dll", "impi.dll", None), ("python/tbb12.dll", "tbb12.dll", None)])
def test_only_mkl_s_parts_loaded_on_request_may_import_what_nothing_has_and_each_says_why(native, importer, dll, said):
    why = native.unmet_by_design(importer, dll)
    assert (why is None) if said is None else (said in why), why


def test_mkl_goes_whole(native):
    assert not hasattr(native, "MKL_LEFT_OUT") and not hasattr(native, "mkl_left_out")
    for _file, _dll, why in native.UNMET_BY_DESIGN:
        assert "only" in why and "nothing" in why or "MKL_THREADING_LAYER=TBB" in why


def test_the_pe_reader_reads_imports_delayed_imports_exports_and_forwarders(native, tmp_path):
    path = _pe(tmp_path / "a.dll", imports={"libomp.dll": ["__kmpc_fork_call"], "KERNEL32.dll": ["GetProcAddress"]},
               delay={"nvcuda.dll": ["cuInit"]}, exports=["omp_in_parallel"],
               forwards={"omp_get_max_threads": "libomp.omp_get_max_threads"})
    info = native.pe_info(path)
    assert info.machine == 0x8664 and info.linker == "14.44"
    assert native.pe_info(_pe(tmp_path / "c.dll", linker=(14, 51))).linker == "14.51"
    assert info.imports == {"libomp.dll": {"__kmpc_fork_call"}, "kernel32.dll": {"GetProcAddress"}}
    assert info.delay_imports == {"nvcuda.dll": {"cuInit"}}
    assert info.exports == {"omp_in_parallel", "omp_get_max_threads"}
    assert info.forwards == {"omp_get_max_threads": "libomp.omp_get_max_threads"}
    assert native.forward_module("libomp.omp_get_max_threads") == "libomp.dll"
    (tmp_path / "b.dll").write_bytes(b"not a program file" * 8)
    with pytest.raises(native.NativeError, match="not a PE file"):
        native.pe_info(tmp_path / "b.dll")


def test_intel_s_openmp_is_known_by_what_the_file_says_of_itself_not_by_its_name(native):
    forwarder = _info(native, forwards={"omp_get_max_threads": "libomp.omp_get_max_threads",
                                        "__kmpc_fork_call": "libomp.__kmpc_fork_call"})
    libomp = _info(native, exports=["omp_get_max_threads", "__kmpc_fork_call"])
    llvm = native.Native({f"{TORCH_LIB}/libiomp5md.dll": forwarder, f"{TORCH_LIB}/libomp.dll": libomp},
                         {f"{TORCH_LIB}/libiomp5md.dll": {}, f"{TORCH_LIB}/libomp.dll": LLVM_SAYS})
    assert native.openmp_problems(llvm) == []  # (LLVM's: it forwards all to a file that says LLVM)
    assert native.maker(LLVM_SAYS) == "LLVM"  # (its copyright line names Intel: not read)
    silent = native.Native(llvm.info, {f"{TORCH_LIB}/libiomp5md.dll": {}, f"{TORCH_LIB}/libomp.dll": {}})
    assert ["not shown to be LLVM" in p for p in native.openmp_problems(silent)] == [True]
    intel = native.Native({f"{TORCH_LIB}/libiomp5md.dll": libomp}, {f"{TORCH_LIB}/libiomp5md.dll": INTEL_SAYS})
    assert ["Intel's OpenMP" in p and "Intel Corporation" in p for p in native.openmp_problems(intel)] == [True]
    renamed = native.Native({"python/omp.dll": libomp}, {"python/omp.dll": INTEL_SAYS})
    assert ["python/omp.dll: Intel's OpenMP" in p for p in native.openmp_problems(renamed)] == [True]
    # torch_cpu.dll of PyPI's wheel imports these five from libiomp5md.dll: LLVM's has none of them
    torch_cpu = _info(native, imports={"libiomp5md.dll": VCOMP_FIVE})
    vcomp = native.Native({**llvm.info, f"{TORCH_LIB}/torch_cpu.dll": torch_cpu},
                          {**llvm.says, f"{TORCH_LIB}/torch_cpu.dll": {}})
    found = native.openmp_problems(vcomp)
    assert len(found) == 1 and "does not export them" in found[0] and "_vcomp_fork" in found[0]
    elsewhere = native.Native({f"{TORCH_LIB}/torch_cpu.dll": _info(native, imports={"vcomp140.dll": ["_vcomp_fork"]})},
                              {f"{TORCH_LIB}/torch_cpu.dll": {}})
    assert ["vcomp140.dll, which is not in the package" in p for p in native.openmp_problems(elsewhere)] == [True]


def test_what_nothing_imports_is_left_out_and_mkl_stays_whole(native):
    placed = {"Lib/site-packages/torch/lib/torch_cpu.dll": "libtorch", "Lib/site-packages/torch/lib/libomp.dll":
              "llvm-openmp", "Lib/site-packages/torch/lib/libiomp5md.dll": "llvm-openmp",
              "Lib/site-packages/torch/lib/sleef.dll": "sleef", "Lib/site-packages/torch/lib/sleefquad.dll": "sleef",
              "Lib/site-packages/torch/lib/libprotoc.dll": "libprotobuf", "mkl_rt.2.dll": "mkl",
              "mkl_intel_thread.2.dll": "mkl", "mkl_avx512.2.dll": "mkl", "mkl_scalapack_lp64.2.dll": "mkl",
              "mkl_tbb_thread.2.dll": "mkl", "Lib/site-packages/torch/lib/tbbbind.dll": "libtorch",
              "Lib/site-packages/torch/__init__.py": "pytorch"}
    info = {"python/Lib/site-packages/torch/_C.pyd": _info(native, imports={"torch_cpu.dll": ["x"]}),
            f"{TORCH_LIB}/torch_cpu.dll": _info(native, imports={"libomp.dll": ["__kmpc_fork_call"],
                                                                 "mkl_rt.2.dll": ["dgemm"], "sleef.dll": ["s"]}),
            f"{TORCH_LIB}/libomp.dll": _info(native, exports=["omp_get_max_threads"]),
            f"{TORCH_LIB}/libiomp5md.dll": _info(native, forwards={"omp_get_max_threads": "libomp.omp_get_max_threads"}),
            f"{TORCH_LIB}/sleef.dll": _info(native), f"{TORCH_LIB}/sleefquad.dll": _info(native),
            f"{TORCH_LIB}/libprotoc.dll": _info(native), f"{TORCH_LIB}/tbbbind.dll": _info(native),
            "python/mkl_rt.2.dll": _info(native), "python/mkl_avx512.2.dll": _info(native),
            "python/mkl_intel_thread.2.dll": _info(native, imports={"libiomp5md.dll": ["omp_get_max_threads"]}),
            "python/mkl_scalapack_lp64.2.dll": _info(native),
            "python/mkl_tbb_thread.2.dll": _info(native, imports={"tbb12.dll": ["x"]})}
    out = native.native_left_out(native.Native(info, {}), placed)
    # (MKL's all stay, the cluster's and TBB's layer too; torch's own stay, imported or not)
    assert out == {f"{TORCH_LIB}/sleefquad.dll": native.NOT_IMPORTED, f"{TORCH_LIB}/libprotoc.dll": native.NOT_IMPORTED}
    # (an MKL file's import keeps what it imports)
    info["python/mkl_core.2.dll"] = _info(native, imports={"sleefquad.dll": ["x"]})
    out = native.native_left_out(native.Native(info, {}), {**placed, "mkl_core.2.dll": "mkl"})
    assert set(out) == {f"{TORCH_LIB}/libprotoc.dll"}


def test_an_import_is_found_beside_its_file_or_python_or_in_windows_and_microsoft_s_runtime_is_said_apart(native):
    info = {f"{TORCH_LIB}/torch_cpu.dll": _info(native, imports={
                "c10.dll": ["x"], "api-ms-win-crt-runtime-l1-1-0.dll": ["y"], "kernel32.dll": ["z"],
                "msvcp140.dll": ["a"], "vcruntime140.dll": ["b"], "libscipy_openblas.dll": ["c"], "gone.dll": ["d"]},
                delay={"nvcuda.dll": ["e"]}),
            f"{TORCH_LIB}/c10.dll": _info(native), "python/vcruntime140.dll": _info(native),
            "python/Lib/site-packages/numpy.libs/libscipy_openblas.dll": _info(native)}
    info["python/mkl_tbb_thread.3.dll"] = _info(native, imports={"tbb12.dll": ["x"], "gone.dll": ["y"]})
    info["python/mkl_blacs_msmpi_lp64.2.dll"] = _info(native, imports={"msmpi.dll": ["MPI_Init"]})
    problems, vc, unmet = native.import_problems(native.Native(info, {}), lambda dll: dll == "kernel32.dll")
    # (MKL's TBB layer may import tbb12.dll, not gone.dll: it is no blind spot)
    assert problems == [f"{TORCH_LIB}/torch_cpu.dll imports gone.dll, which is neither in the package nor Windows'",
                        "python/mkl_tbb_thread.3.dll imports gone.dll, which is neither in the package nor Windows'"]
    assert [(u["file"], u["imports"]) for u in unmet] == [("python/mkl_blacs_msmpi_lp64.2.dll", "msmpi.dll"),
                                                          ("python/mkl_tbb_thread.3.dll", "tbb12.dll")]
    assert all(u["why"] for u in unmet)
    assert vc == {"msvcp140.dll": [f"{TORCH_LIB}/torch_cpu.dll"], "vcruntime140.dll": [f"{TORCH_LIB}/torch_cpu.dll"]}
    found = native.resolve(native.Native(info, {}), f"{TORCH_LIB}/torch_cpu.dll", "vcruntime140.dll")
    assert found == "python/vcruntime140.dll"


def test_each_name_imported_from_the_c_runtime_is_looked_for_in_the_framework_s_copy(native, tmp_path):
    framework = tmp_path / "Microsoft.VCLibs.140.00.UWPDesktop_x64"
    framework.mkdir()
    _pe(framework / "msvcp140.dll", exports=["?a@std", "?b@std"])
    _pe(framework / "VCRUNTIME140.dll", exports=["memcpy", "__C_specific_handler"])
    layout = tmp_path / "layout"
    # python.org's copy beside python.exe exports more, but the package's processes take the framework's (the runs)
    _pe(layout / "python" / "vcruntime140.dll", exports=["memcpy", "__C_specific_handler", "__std_new_one"])
    _pe(layout / "python" / "Lib" / "site-packages" / "torch" / "lib" / "c10.dll",
        imports={"msvcp140.dll": ["?a@std"], "VCRUNTIME140.dll": ["memcpy", "__std_new_one"]}, linker=(14, 40))
    _pe(layout / "python" / "Lib" / "site-packages" / "torch" / "lib" / "libomp.dll",
        imports={"vcruntime140.dll": ["memcpy"]})
    _pe(layout / "app" / "engine" / "ggml-vulkan.dll", imports={"msvcp140.dll": ["?c@std"]}, linker=(14, 52))
    out = tmp_path / "names.json"
    assert native.main(["runtime-names", str(layout), str(framework), "--out", str(out)]) == 1  # (a name missing)
    found = json.loads(out.read_text("utf-8"))
    torch_lib = "python/Lib/site-packages/torch/lib"
    assert found["msvcp140.dll"] == {"names": 2, "framework": str(framework / "msvcp140.dll"), "package_copies": [],
                                     "missing": {"?c@std": ["app/engine/ggml-vulkan.dll"]}}
    assert found["vcruntime140.dll"] == {"names": 2, "framework": str(framework / "VCRUNTIME140.dll"),
                                         "package_copies": ["python/vcruntime140.dll"],
                                         "missing": {"__std_new_one": [f"{torch_lib}/c10.dll"]}}
    _pe(framework / "msvcp140.dll", exports=["?a@std", "?b@std", "?c@std"])
    _pe(framework / "VCRUNTIME140.dll", exports=["memcpy", "__C_specific_handler", "__std_new_one"])
    assert native.main(["runtime-names", str(layout), str(framework), "--out", str(out)]) == 0
    # a DLL the framework does not hold: every name it is asked for is missing
    (framework / "msvcp140.dll").unlink()
    assert native.runtime_names(native.read_native(layout), framework)["msvcp140.dll"]["missing"] == {
        "?a@std": [f"{torch_lib}/c10.dll"]}
    assert native.runtime_names(native.Native({}, {}), None) == {}


def test_the_newest_build_tools_that_linked_a_file_importing_the_c_runtime_are_named(native):
    info = {"python/python313.dll": _info(native, imports={"vcruntime140.dll": ["a"]}, linker="14.42"),
            f"{TORCH_LIB}/c10.dll": _info(native, imports={"msvcp140.dll": ["b"], "vcruntime140.dll": ["c"]},
                                          linker="14.44"),
            "python/numpy/_core/x.pyd": _info(native, imports={"vcruntime140.dll": ["d"]}, linker="14.9"),
            "python/other.dll": _info(native, imports={"kernel32.dll": ["e"]}, linker="14.51")}
    _problems, vc, _unmet = native.import_problems(native.Native(info, {}), lambda dll: True)
    found = native.toolsets(native.Native(info, {}), vc)
    # (14.44 is newer than 14.9: the minor numbers are numbers; a file importing no runtime does not count)
    assert found["newest"] == "14.44" and found["by"] == [f"{TORCH_LIB}/c10.dll"]
    assert found["per_dll"]["vcruntime140.dll"] == {
        "newest": "14.44", "by": [f"{TORCH_LIB}/c10.dll"], "importers": 3,
        # every importer by its linker's version, oldest first (a runtime older than some names them)
        "linkers": {"14.9": ["python/numpy/_core/x.pyd"], "14.42": ["python/python313.dll"],
                    "14.44": [f"{TORCH_LIB}/c10.dll"]}}
    assert native.toolsets(native.Native({}, {}), {}) == {"newest": "", "by": [], "per_dll": {}}


def test_the_native_checks_stop_the_conda_build_and_are_facts_with_pypi_s_torch(build, tmp_path):
    layout = tmp_path / "layout"
    lib = layout / "python" / "Lib" / "site-packages" / "torch" / "lib"
    _pe(lib / "torch_cpu.dll", imports={"libiomp5md.dll": VCOMP_FIVE, "api-ms-win-crt-heap-l1-1-0.dll": ["malloc"],
                                        "vcruntime140.dll": ["memcpy"]})
    _pe(lib / "libiomp5md.dll", exports=VCOMP_FIVE + ["omp_get_max_threads"])

    def says(path):
        return INTEL_SAYS if path.name == "libiomp5md.dll" else {}

    census = {"openmp": [{"path": str(lib / "libiomp5md.dll"), "entry_points": ["omp_get_max_threads"]}],
              "mkl": [], "vc_runtime": []}
    problems, facts = build.native_checks(layout, census, strict=True, says=says)
    assert ["Intel's OpenMP" in p for p in problems] == [True]
    assert facts["openmp_files"][f"{TORCH_LIB}/libiomp5md.dll"]["whose"] == "Intel"
    assert facts["openmp_runtimes_held"] == census["openmp"] and facts["import_problems"] == []
    loose, facts = build.native_checks(layout, census, strict=False, says=says)
    assert loose == [] and facts["problems"] == problems  # (PyPI's torch: facts alone)
    two = {**census, "openmp": census["openmp"] * 2}
    assert any("held 2 OpenMP runtimes" in p for p in build.native_checks(layout, two, strict=True, says=says)[0])
    assert facts["vc_toolsets"]["newest"] == "14.44" and facts["unmet_by_design"] == []
    # MKL's TBB layer imports tbb12.dll, which nothing has: a fact, unless the run loaded it
    _pe(layout / "python" / "mkl_tbb_thread.3.dll", imports={"tbb12.dll": ["x"]})
    _problems, facts = build.native_checks(layout, census, strict=True, says=says)
    assert [u["file"] for u in facts["unmet_by_design"]] == ["python/mkl_tbb_thread.3.dll"]
    assert not any("mkl_tbb_thread" in p for p in facts["problems"])
    loaded = {**census, "modules": ["C:\\Windows\\System32\\kernel32.dll",
                                    "D:\\a\\layout\\python\\MKL_TBB_THREAD.3.dll"]}
    found = build.native_checks(layout, loaded, strict=True, says=says)[0]
    assert any("mkl_tbb_thread.3.dll was loaded in the program's run" in p and "tbb12.dll" in p for p in found)
    # llama.cpp's files count among those importing the C++ runtime
    _pe(layout / "app" / "engine" / "llama-server.exe", imports={"msvcp140.dll": ["x"]}, linker=(14, 50))
    facts = build.native_checks(layout, census, strict=True, says=says)[1]
    assert facts["vc_toolsets"]["newest"] == "14.50" and facts["vc_toolsets"]["by"] == ["app/engine/llama-server.exe"]
    assert facts["vc_runtime"]["msvcp140.dll"]["importers"] == 1
    assert build.version_tuple("14.44.35211.0") >= build.version_tuple(build.CONDA_VC_RUNTIME)


def test_conda_s_dlls_nothing_loads_are_deleted_before_any_run(build, tmp_path):
    layout = tmp_path / "layout"
    python = layout / "python"
    lib = python / "Lib" / "site-packages" / "torch" / "lib"
    _pe(lib / "torch_cpu.dll", imports={"mkl_rt.2.dll": ["dgemm"]})
    _pe(lib / "libprotoc.dll")
    _pe(python / "mkl_rt.2.dll")
    _pe(python / "mkl_cdft_core.2.dll")
    placed = {"Lib/site-packages/torch/lib/torch_cpu.dll": "libtorch",
              "Lib/site-packages/torch/lib/libprotoc.dll": "libprotobuf", "mkl_rt.2.dll": "mkl",
              "mkl_cdft_core.2.dll": "mkl"}
    torch = {"placed": placed, "packages": [{"name": n} for n in ("libtorch", "libprotobuf", "mkl")]}
    gone = build.conda_left_out(layout, torch)
    assert set(gone) == {"Lib/site-packages/torch/lib/libprotoc.dll"}
    assert not (lib / "libprotoc.dll").exists()
    assert (lib / "torch_cpu.dll").exists() and (python / "mkl_rt.2.dll").exists()
    assert (python / "mkl_cdft_core.2.dll").exists()  # (MKL whole: its cluster part, which nothing imports, too)
    sizes = build.mkl_sizes(layout, torch)
    assert list(sizes["kept"]) == ["mkl_cdft_core.2.dll", "mkl_rt.2.dll"] and sizes["missing"] == []
    assert sizes["dlls_in_mkl"] == 2 and sizes["kept_bytes"] > 0
    assert sizes["held_by_package"]["libprotobuf"] == 0
    (python / "mkl_cdft_core.2.dll").unlink()
    assert build.mkl_sizes(layout, torch)["missing"] == ["mkl_cdft_core.2.dll"]


def test_the_census_counts_the_libraries_that_implement_openmp(native):
    ast.parse(native.CENSUS)
    if sys.platform != "win32":
        return
    space: dict = {}
    exec(native.CENSUS, space)
    held = space["census"]()
    assert held["modules"] and set(held) == {"modules", "openmp", "mkl", "vc_runtime"}
    assert all(set(e) == {"path", "entry_points"} for e in held["openmp"])


@pytest.mark.skipif(sys.platform != "win32", reason="Windows' version resources")
def test_a_file_says_who_made_it_in_its_version_resource(native, tmp_path):
    import os

    said = native.file_says(Path(os.environ["SystemRoot"]) / "System32" / "kernel32.dll")
    assert "Microsoft" in said["CompanyName"] and re.fullmatch(r"\d+\.\d+\.\d+\.\d+", said["version"])
    assert native.maker(said) == "" and native.maker(INTEL_SAYS) == "Intel"
    assert native.file_says(_pe(tmp_path / "plain.dll")) == {}


def test_torch_s_own_requirements_are_its_metadata_s_less_its_extras(build):
    meta = ("Metadata-Version: 2.4\nName: torch\nVersion: 2.15.0\nRequires-Dist: filelock\n"
            "Requires-Dist: typing-extensions>=4.13.0\nRequires-Dist: sympy>=1.13.3\n"
            "Requires-Dist: nvidia-nccl-cu13==2.28; platform_system == \"Linux\"\n"
            "Requires-Dist: optree>=0.13.0; extra == \"optree\"\nRequires-Dist: opt-einsum>=3.3; extra == 'opt-einsum'\n")
    assert build.torch_requirements(meta) == ["filelock", "typing-extensions>=4.13.0", "sympy>=1.13.3",
                                              'nvidia-nccl-cu13==2.28; platform_system == "Linux"']
    report = {"install": [{"metadata": {"name": "Typing_Extensions", "version": "4.15.0"}},
                          {"metadata": {"name": "sympy", "version": "1.14.0"}}]}
    assert build.pip_would_install(report) == {"sympy": "1.14.0", "typing-extensions": "4.15.0"}


def test_pip_is_never_let_replace_conda_forge_s_torch(build, tmp_path, monkeypatch):
    commands = []

    def run(command, what, **kw):
        commands.append([str(c) for c in command])
        if "--dry-run" in commands[-1]:
            report = Path(commands[-1][commands[-1].index("--report") + 1])
            report.write_text(json.dumps({"install": [{"metadata": {"name": "torch", "version": "2.16.0"}}]}), "utf-8")

    monkeypatch.setattr(build, "run", run)
    py = tmp_path / "python.exe"
    with pytest.raises(build.BuildError, match="pip would install torch 2.16.0 over conda-forge's"):
        build.install_requirements(py, ["torch>=2.1", "numpy"], "conda", torch_deps=["sympy>=1.13.3"], scratch=tmp_path)
    assert commands[-1][-3:] == ["torch>=2.1", "numpy", "sympy>=1.13.3"] and "--dry-run" in commands[-1]
    commands.clear()
    assert build.install_requirements(py, ["numpy"], "pypi", "2.15.0") == {}
    assert commands[1][-3:] == ["torch==2.15.0", "--index-url", build.TORCH_INDEX] and commands[2][-1] == "numpy"


def test_the_licences_file_holds_each_conda_package_s_own_texts_and_no_intel_openmp(build, tmp_path):
    layout = tmp_path / "layout"
    site = layout / "python" / "Lib" / "site-packages"
    site.mkdir(parents=True)
    (layout / "python" / "LICENSE.txt").write_text("PSF\n", "utf-8")
    _dist(site, "torch", "2.15.0", "License-Expression: BSD-3-Clause\n", {"licenses/LICENSE": "torch's"})
    (site / "torch" / "lib").mkdir(parents=True)
    (site / "torch" / "lib" / "libiomp5md.dll").write_bytes(b"x")  # (LLVM's forwarder, under Intel's name)
    (layout / "python" / "mkl_rt.2.dll").write_bytes(b"x")
    conda = [{"name": "mkl", "version": "2026.2.1", "file": "mkl-2026.2.1-h_12.conda",
              "licence": "LicenseRef-IntelSimplifiedSoftwareOct2022",
              "texts": [("mkl-2026.2.1-h_12.conda: info/licenses/license.txt", "Intel Simplified Software License"),
                        ("mkl-2026.2.1-h_12.conda: info/licenses/tpp.txt", "Third Party Programs")],
              "files": ["python/mkl_rt.2.dll"]},
             {"name": "llvm-openmp", "version": "23.1.7", "file": "llvm-openmp-23.1.7-h_0.conda",
              "licence": "Apache-2.0 WITH LLVM-exception",
              "texts": [("llvm-openmp-23.1.7-h_0.conda: info/licenses/openmp/LICENSE.TXT", "LLVM Exceptions")],
              "files": ["python/Lib/site-packages/torch/lib/libiomp5md.dll"]}]
    text, facts = build.package_licences(layout, "b1", conda)
    assert "- mkl (conda-forge's mkl-2026.2.1-h_12.conda) 2026.2.1: LicenseRef-IntelSimplifiedSoftwareOct2022" in text
    assert "Intel Simplified Software License" in text and "Third Party Programs" in text and "LLVM Exceptions" in text
    assert ("- llvm-openmp (conda-forge's llvm-openmp-23.1.7-h_0.conda): "
            "python/Lib/site-packages/torch/lib/libiomp5md.dll") in text
    assert "Intel's OpenMP" not in text and facts["bundled"] == []
    assert "\nNot in this package\n" in text and "- Microsoft.VCLibs.140.00.UWPDesktop: Microsoft's C++ runtime" in text
    assert facts["not_in_package"] == ["Microsoft.VCLibs.140.00.UWPDesktop"]
    assert any(line.startswith("mkl (conda-forge's") for line in facts["to_look_at"])  # (LicenseRef: to look at)
    assert facts["conda"] == ["mkl (conda-forge's mkl-2026.2.1-h_12.conda) 2026.2.1: "
                              "LicenseRef-IntelSimplifiedSoftwareOct2022",
                              "llvm-openmp (conda-forge's llvm-openmp-23.1.7-h_0.conda) 23.1.7: "
                              "Apache-2.0 WITH LLVM-exception"]
    pypi_text, pypi = build.package_licences(layout, "b1")  # (PyPI's torch: the wheel's file is Intel's)
    assert "Intel's OpenMP runtime, in torch" in pypi_text and pypi["conda"] == []


def test_the_build_takes_torch_from_conda_forge_unless_told_and_its_exercise_reaches_mkl(build):
    import inspect

    assert build.TORCH_ROUTES == ("conda", "pypi", "lean")
    assert inspect.signature(build.build).parameters["torch_route"].default == "conda"
    for needed in ("torch.linalg.inv", "torch.fft.rfft", "def census()", '"census": held'):
        assert needed in build.EXERCISE, needed
    # (LAPACK where torch has it: the lean torch is built without, as nothing TASlation runs calls it)
    assert "if torch._C.has_lapack:" in build.EXERCISE
    assert build.EXERCISE.index("if torch._C.has_lapack:") < build.EXERCISE.index("torch.linalg.inv")
    for needed in ('"torch_parallel"', '"torch_mkl"', '"torch_openmp"'):
        assert needed in build.VERIFY, needed
    source = TOOL.read_text("utf-8")
    before = source.index('exercise(py, layout, scratch, "before")')
    assert source.index("conda_left_out(layout, torch)") < before
    assert "--mkl-whole" not in source and "mkl_whole" not in source
    assert 'problems.append("MKL goes whole' in source
    assert source.index('step("torch imports in the package') < before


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


def _helpers() -> str:
    return (HELPERS / "helpers.ps1").read_text("utf-8")


@pytestmark_workflow
def test_it_is_started_by_a_ci_store_push_or_by_hand_and_may_only_read_the_repository():
    wf = _workflow()
    on = wf.get("on", wf.get(True))  # (YAML 1.1 reads the key `on` as true)
    # torch: lean wherever nothing says otherwise - every push (the Store's package), by hand by default, and called
    # by lean-torch.yml; conda-forge's only when chosen by hand (or by a caller)
    assert on == {"push": {"branches": ["ci/store-**"]},
                  "workflow_dispatch": {"inputs": {"torch": {
                      "description": on["workflow_dispatch"]["inputs"]["torch"]["description"], "type": "choice",
                      "options": ["lean", "conda"], "default": "lean"}}},
                  "workflow_call": {"inputs": {"torch": {
                      "description": on["workflow_call"]["inputs"]["torch"]["description"], "type": "string",
                      "default": "lean"}}}}
    assert wf["permissions"] == {"contents": "read"}
    assert "${{ github.ref }}" in wf["concurrency"]["group"]
    assert list(wf["jobs"]) == ["lean_wheel", "package"]
    job = wf["jobs"]["package"]
    # (actions: read for the engine step's artifacts of engine-vulkan.yml's runs)
    assert job["permissions"] == {"contents": "read", "actions": "read"}
    assert job["needs"] == "lean_wheel" and job["if"] == "${{ !cancelled() }}"
    assert job["runs-on"] == "windows-2025" and 60 <= job["timeout-minutes"] <= 300
    assert job["defaults"]["run"]["shell"] == "pwsh"
    text = WORKFLOW.read_text("utf-8")
    assert "secrets." not in text and "pull_request" not in text and "GITHUB_TOKEN" not in text
    checkout = _steps()[0]
    assert checkout["uses"].startswith("actions/checkout@") and checkout["with"]["persist-credentials"] is False
    uses = [s["uses"] for s in _steps() if "uses" in s]
    assert all(u.split("/")[0] == "actions" for u in uses)
    # three caches read - the lean torch's wheel by the lock or from the branch's cache (torch: lean only, by the
    # lean_wheel job's route) and main's models (LaMa and the layout model for the comparison) - and none written
    caches = [s for s in _steps() if s.get("uses", "").startswith("actions/cache")]
    assert [s["uses"].split("@")[0] for s in caches] == ["actions/cache/restore"] * 3
    assert caches[0]["id"] == "locked_wheel"
    assert caches[0]["if"] == "(inputs.torch || 'lean') == 'lean' && needs.lean_wheel.outputs.route == 'lock'"
    assert caches[1]["id"] == "lean_wheel"
    assert caches[1]["if"] == "(inputs.torch || 'lean') == 'lean' && needs.lean_wheel.outputs.route == 'cache'"
    assert caches[2]["id"] == "page_models_cache"
    for step in _steps():
        if "run" in step:
            assert 1 <= step.get("timeout-minutes", 0) <= 60 or step["name"] == "Job summary", step["name"]


@pytestmark_workflow
def test_the_lock_s_wheel_is_fetched_by_a_job_of_its_own_the_one_that_may_write_the_repository_s_contents():
    """A draft release's asset answers only a token with push access: the lean_wheel job alone has contents: write,
    runs the checkout's tools/lean_torch.py and nothing else, and hands the checked wheel over through the branch's
    cache; a ci/torch-... branch without the lock's wheel takes its own cache."""
    job = _workflow()["jobs"]["lean_wheel"]
    assert job["if"] == "(inputs.torch || 'lean') == 'lean'" and job["permissions"] == {"contents": "write"}
    assert job["outputs"] == {"route": "${{ steps.route.outputs.route }}", "said": "${{ steps.route.outputs.said }}",
                              "sha256": "${{ steps.key.outputs.lock_sha256 }}"}
    steps = {s.get("id") or s["name"]: s for s in job["steps"]}
    assert list(steps) == ["Check out the repository", "Set up: Python 3.13", "key", "cached", "fetch", "keep", "route"]
    assert steps["Check out the repository"]["with"]["persist-credentials"] is False
    assert all(s["uses"].split("/")[0] == "actions" for s in job["steps"] if "uses" in s)
    assert steps["key"]["run"].startswith("python tools/lean_torch.py key ")
    assert steps["cached"]["with"] == {"key": "lean-torch-locked-${{ steps.key.outputs.lock_sha256 }}",
                                       "path": "C:\\lt\\dist\\locked", "lookup-only": True}
    fetch = steps["fetch"]
    assert fetch["if"] == "steps.key.outputs.lock == 'ready' && steps.cached.outputs.cache-hit != 'true'"
    assert fetch["run"] == "python -u tools/lean_torch.py fetch --dest C:\\lt\\dist\\locked"
    assert fetch["env"] == {"GH_TOKEN": "${{ github.token }}"} and fetch["continue-on-error"] is True
    # the token in that one step alone
    assert [s for s in job["steps"] if "github.token" in json.dumps(s)] == [fetch]
    assert steps["keep"]["uses"].startswith("actions/cache/save@") and steps["keep"]["with"] == {
        "key": "lean-torch-locked-${{ steps.key.outputs.lock_sha256 }}", "path": "C:\\lt\\dist\\locked"}
    route = steps["route"]["run"]
    assert "$env:BRANCH -like 'ci/torch-*'" in route and "$route = 'lock'" in route and "$route = 'cache'" in route
    assert steps["route"]["env"]["BRANCH"] == "${{ github.ref_name }}"
    # the package job: the wheel by the route, checked again by the build against the lock
    build = _step("build")
    assert build["env"]["LEAN_ROUTE"] == "${{ needs.lean_wheel.outputs.route }}"
    assert "'--lean-wheel', 'C:\\lt\\dist\\locked', '--lean-lock', 'tools/lean-torch-lock.json'" in build["run"]
    assert "'--lean-wheel', 'C:\\lt\\dist\\final')" in build["run"]
    assert "($came['by'] -eq $env:LEAN_ROUTE)" in build["run"]
    assert _step("locked_wheel")["with"] == {"key": "lean-torch-locked-${{ needs.lean_wheel.outputs.sha256 }}",
                                             "path": "C:\\lt\\dist\\locked"}


@pytestmark_workflow
@pytest.mark.skipif(not shutil.which("pwsh"), reason="PowerShell 7 (the runner's shell) is not installed")
@pytest.mark.parametrize("env, route", [
    ({"LOCK": "ready", "CACHED": "true", "BRANCH": "ci/store-3"}, "lock"),
    ({"LOCK": "ready", "CACHED": "", "FETCHED": "success", "KEPT": "success", "BRANCH": "ci/store-3"}, "lock"),
    ({"LOCK": "ready", "CACHED": "", "FETCHED": "failure", "KEPT": "", "BRANCH": "ci/torch-2"}, "cache"),
    ({"LOCK": "undelivered", "BRANCH": "ci/torch-2"}, "cache"),
    ({"LOCK": "stale", "BRANCH": "ci/store-3"}, ""),
    ({"LOCK": "ready", "CACHED": "", "FETCHED": "failure", "KEPT": "", "BRANCH": "main"}, "")])
def test_the_route_of_the_lean_wheel_is_the_lock_s_else_a_ci_torch_branch_s_cache(tmp_path, env, route):
    step = next(s for s in _workflow()["jobs"]["lean_wheel"]["steps"] if s.get("id") == "route")
    out = tmp_path / "out.txt"
    out.write_text("", "utf-8")
    script = tmp_path / "route.ps1"
    script.write_text(step["run"], "utf-8")
    full = {**{k: v for k, v in os.environ.items() if k not in ("LOCK", "CACHED", "FETCHED", "KEPT", "BRANCH")},
            "RELEASE": "lean-torch-x", **env, "GITHUB_OUTPUT": str(out)}
    r = subprocess.run(["pwsh", "-NoProfile", "-File", str(script)], env=full, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    values = dict(line.split("=", 1) for line in out.read_text("utf-8").splitlines())
    assert values["route"] == route and values["said"]


@pytestmark_workflow
def test_it_keeps_the_check_folder_and_the_package_only_for_a_submission():
    uploads = [s for s in _steps() if s.get("uses", "").startswith("actions/upload-artifact@")]
    assert len(uploads) == 3 and uploads[2]["if"] == "always()" and uploads[2]["name"] == "Keep the check folder"
    assert uploads[2]["with"]["path"] == "${{ runner.temp }}/store-package/"
    # both forms signed with the runner's certificate, for a check on a computer of the owner's: the trial
    # placeholders' identity alone, a ci/store-local-... branch, every step before ended well, the public certificate
    # beside it, for 1 day
    local = uploads[1]
    assert local["if"] == ("success() && steps.build.outputs.identity != 'partner-center' && "
                           "startsWith(github.ref_name, 'ci/store-local-')")
    assert local["with"]["path"].splitlines() == ["${{ runner.temp }}/store-build/TASlation-trial.msix",
                                                  "${{ runner.temp }}/store-build/TASlation-store.msix",
                                                  "${{ runner.temp }}/store-build/trial.cer"]
    assert local["with"]["retention-days"] == 1 and local["with"]["if-no-files-found"] == "error"
    # the store form for a submission: Partner Center's identity, a ci/store-submit-... branch or by hand, every step
    # before ended well; the unsigned copy kept aside before the signing, for 3 days
    submit = uploads[0]
    # ... and the lean torch of the lock (route lock: its wheel checked by size and SHA-256), never conda-forge's
    lean_lock = "(inputs.torch || 'lean') == 'lean' && needs.lean_wheel.outputs.route == 'lock'"
    assert submit["if"] == ("success() && steps.build.outputs.identity == 'partner-center' && " + lean_lock + " && "
                            "(startsWith(github.ref_name, 'ci/store-submit-') || github.event_name == "
                            "'workflow_dispatch')")
    assert submit["with"]["path"] == "${{ runner.temp }}/store-submission/"
    assert submit["with"]["retention-days"] == 3 and submit["with"]["if-no-files-found"] == "error"
    names = [s["name"] for s in _steps()]
    aside = names.index("The store form kept aside, unsigned, for a submission")
    assert aside < names.index("Sign both with a certificate made on this runner and trusted on it alone")
    assert _steps()[aside]["if"] == "steps.build.outputs.identity == 'partner-center' && " + lean_lock
    assert "'store-build\\TASlation-store.msix'" in _steps()[aside]["run"] and "store-submission" in _steps()[aside]["run"]
    text = WORKFLOW.read_text("utf-8")
    assert "download-artifact" not in text
    assert "$CheckDir = Join-Path $env:RUNNER_TEMP 'store-package'" in _helpers()
    assert "$BuildDir = Join-Path $env:RUNNER_TEMP 'store-build'" in _helpers()  # (the packages: another folder)
    for step in _steps():
        run = step.get("run", "")
        # nothing of the packages is copied into the check folder (the store form for a submission goes elsewhere)
        if step["name"] != "The store form kept aside, unsigned, for a submission":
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
    # the package's own first-run window does the download, ticked by setup-window.py (which compares the sentences
    # itself); no setup_models.py run of the step's own any more
    first_download = run.index("& $AliasPath -u $driver --out $out --pictures $CheckDir")
    assert run.index(f"-ceq '{ocr_text}'") < first_download and run.index(f"-ceq '{plamo_text}'") < first_download
    assert "if (-not ($ocr -and $plamo)) { Complete-Step $step }" in run
    assert "setup_models.py" not in run and "--agreed" not in run and "--plamo-agreed" not in run
    assert "$driver = Join-Path $env:GITHUB_WORKSPACE '.github\\store-package\\setup-window.py'" in run
    assert "Push-Location $work" in run  # (a folder of its own: no settings file of the checkout)
    assert "foreach ($c in @($seen['checks'])) { Add-Check $step" in run
    text = WORKFLOW.read_text("utf-8")
    above = text[:text.index(f"{names[0]}: ")]
    above = above[above.rindex("env:"):]
    assert "The repository owner has read the two licences below and agrees to them" in above
    assert "non-commercial" in above
    assert "https://creativecommons.org/licenses/by-nc-sa/4.0/" in above
    assert "https://plamo.preferredai.jp/info/plamo-community-license-en" in above


@pytestmark_workflow
def test_each_fact_has_a_step_of_its_own_and_the_kit_runs_on_the_store_form():
    ids = [s.get("id") for s in _steps() if s.get("id")]
    assert ids == ["engine", "locked_wheel", "lean_wheel", "build", "sign", "vclibs", "install", "probe", "isolation", "models", "translate",
                   "gui", "standin", "hooks", "runtime", "build_pypi", "page_models_cache", "page_models", "helpers",
                   "compare",
                   "remove_trial", "install_store", "store_gui", "appcert", "remove", "framework_only"]
    assert _step("install")["if"] == "always() && steps.sign.outcome == 'success'"  # (the framework's findings aside)
    for step_id in ("probe", "isolation", "models", "gui", "hooks", "remove_trial"):
        assert _step(step_id)["if"] == "always() && steps.install.outcome == 'success'", step_id
    for step_id in ("translate", "standin"):
        assert _step(step_id)["if"] == "always() && steps.models.outcome == 'success'", step_id
    assert _step("install_store")["if"] == "always() && steps.sign.outcome == 'success'"
    for step_id in ("store_gui", "appcert"):
        assert _step(step_id)["if"] == "always() && steps.install_store.outcome == 'success'", step_id
    assert _step("remove")["if"] == "always() && steps.install_store.outcome != 'skipped'"
    for name in ("Job summary", "Keep the check folder"):
        assert [s for s in _steps() if s["name"] == name][0]["if"] == "always()"
    kit = _step("appcert")["run"]
    assert "Complete-Step" not in kit and kit.rstrip().endswith("exit 0") and "-packagefullname $env:PKG_FULL" in kit
    # one layout, two forms: the trial form installed first (its alias), the store form after its removal
    assert "Install-Package $step (Join-Path $BuildDir 'TASlation-trial.msix')" in _step("install")["run"]
    assert "Install-Package $step (Join-Path $BuildDir 'TASlation-store.msix')" in _step("install_store")["run"]
    assert "Remove-Package $step" in _step("remove_trial")["run"] and "Remove-Package $step" in _step("remove")["run"]
    assert "Remove-AppxPackage" in _helpers() and "Add-AppxPackage" in _helpers()
    store = _step("install_store")["run"]
    assert "it has no alias" in store and "one application, TASlation" in store and "resources.pri" in store
    assert "tools/build_msix.py --out $BuildDir" in _step("build")["run"]  # (built once)
    assert "the store form has one application" in _step("build")["run"]
    # the translation: the package's Python through its alias, counted by install-check's own helper
    translate = _step("translate")["run"]
    assert ".github/store-package/translate-in-package.py tests/fixtures/sample_page.png --alias $AliasPath" in translate
    helper = (HELPERS / "translate-in-package.py").read_text("utf-8")
    assert '"install-check" / "translate-page.py"' in helper and "translate_page.translate(page, command" in helper
    # the windows: the Start entry's application, activated by the shell, in both forms
    assert '"shell:AppsFolder\\$($env:PKG_FAMILY)!TASlation"' in _helpers()
    assert "Start-EntryWindow $step (Join-Path $CheckDir 'window.png')" in _step("gui")["run"]
    assert "Start-EntryWindow $step (Join-Path $CheckDir 'window-store.png')" in _step("store_gui")["run"]
    assert "DpiAwarenessOf" in _helpers() and "GetWindowDpiAwarenessContext" in _helpers()


@pytestmark_workflow
def test_torch_comes_from_conda_forge_and_is_compared_with_pypi_s_findings_only():
    setup = [s for s in _steps() if s.get("name", "").startswith("Set up: what the build needs")]
    assert len(setup) == 1 and "--require-hashes" in setup[0]["run"] and "--only-binary ':all:'" in setup[0]["run"]
    assert "-r .github/store-package/build-requirements.txt" in setup[0]["run"]
    lines = [line for line in (HELPERS / "build-requirements.txt").read_text("utf-8").splitlines()
             if line and not line.startswith("#")]
    assert lines and all(re.fullmatch(r"[\w.-]+==[\w.]+ --hash=sha256:[0-9a-f]{64}", line) for line in lines)
    assert _steps().index(setup[0]) < _steps().index(_step("build"))  # (set up before the build)
    build_run = _step("build")["run"]
    # conda-forge's torch unless lean-torch.yml calls it with torch: lean (the wheel its cache restored, or a plain
    # failure that says where it comes from)
    assert _step("build")["env"]["TORCH_ROUTE"] == "${{ inputs.torch || 'lean' }}"
    assert "tools/build_msix.py --out $BuildDir --torch $route @lean" in build_run
    assert "$lean = @('--lean-wheel', 'C:\\lt\\dist\\final')" in build_run
    assert "run .github/workflows/lean-torch.yml on this branch first" in build_run
    assert _step("lean_wheel")["with"]["path"] == "C:\\lt\\dist\\final"
    for needed in ("no file of Intel''s OpenMP runtime in the package", "the program''s run held one OpenMP runtime",
                   "pip check: the installed set is consistent", "every DLL the python folder''s files import"):
        assert needed in build_run, needed
    pypi, compare = _step("build_pypi"), _step("compare")
    assert pypi["if"] == "always() && steps.build.outcome == 'success'" and pypi["continue-on-error"] is True
    assert "tools/build_msix.py --out $pypiDir --torch pypi @pack" in pypi["run"] and "$pack = @('--no-pack')" in pypi["run"]
    assert compare["if"] == "always() && steps.build_pypi.outcome == 'success' && steps.models.outcome == 'success'"
    # findings only with conda-forge's torch; with the lean torch the models' agreement is a check that fails the job
    assert compare["continue-on-error"] == "${{ (inputs.torch || 'lean') != 'lean' }}"
    run = compare["run"]
    assert ".github/store-package/compare-torch.py \"--$route\" (Join-Path $BuildDir 'layout')" in run
    assert "--models $env:MODELS_OUTSIDE" in run and "--rounds 5" in run and "Set-Fact 'compare_torch'" in run
    assert "--page-models (Join-Path $env:GITHUB_WORKSPACE 'models')" in run
    assert "$fail = if ($route -eq 'lean') { $false } else { $null }" in run
    # with the lean torch, where the time goes besides (a finding): torch.profiler's operators of both layouts
    assert ("$profiling = if ($route -eq 'lean') { @('--profile-out', (Join-Path $CheckDir 'torch-profile.json')) } "
            "else { @() }") in run and "--rounds 5 --repeats 2 @profiling 2>&1" in run
    assert "where the time goes, $name torch against PyPI's" in run and "$null $found['profile']['said']" in run
    for model in ("lama", "layout", "readers"):  # (missing or apart: $fail - never a finding with the lean torch)
        assert f"$(if ($m['{model}']['ok']) {{ $true }} else {{ $fail }}) $m['{model}']['said']" in run, model
    for said in ("LaMa load", "window cold", "tiled cold", "layout model cold", "readers charspot",
                 "after import torch: commit", "peak commit", "OpenBLAS keeps buffers for"):
        assert said in run, said
    assert "$false" not in pypi["run"]  # (the second layout: findings only)
    ids = [s.get("id") for s in _steps() if s.get("id")]
    assert ids.index("hooks") < ids.index("build_pypi") < ids.index("page_models") < ids.index("compare") < \
        ids.index("remove_trial")
    script = (HELPERS / "compare-torch.py").read_text("utf-8")
    for needed in ('"MKL_CBWR": "COMPATIBLE"', '"MKL_ENABLE_INSTRUCTIONS": "AVX2"', 'found["cpu"]["vendor"] == "Intel"',
                   "routes if i % 2 == 0 else routes[::-1]", "translate_page", "tests/fixtures/sample_page.png",
                   "the lean torch has no MKL", "lama_input", "GetProcessMemoryInfo", "mpscheck.compare_lama",
                   "mpscheck.compare_layout", "mpscheck._maker(mpscheck.LAMA", "mpscheck._maker(mpscheck.LAYOUT",
                   "CharspotEngine(", "NarEngine(", "CptEngine(", "openblas_get_config"):
        assert needed in script, needed
    assert "MKL_DEBUG_CPU_TYPE" not in script and "MKL_DEBUG_CPU_TYPE" not in WORKFLOW.read_text("utf-8")


@pytestmark_workflow
def test_lama_and_the_layout_model_come_from_main_s_models_cache_or_setup_models_py_at_its_pins():
    from taslation.config import LAMA_MODEL, LAYOUT_MODEL
    from taslation.mpscheck import LAMA, LAYOUT, files_of

    cache, step = _step("page_models_cache"), _step("page_models")
    # the models cache as tests.yml, audit.yml and gpu-checks.yml take it (main's newest by its prefix)
    assert cache["uses"] == "actions/cache/restore@v5" and cache["with"]["path"] == "models"
    assert cache["with"]["key"] == "models-${{ hashFiles('setup_models.py') }}"
    assert cache["with"]["restore-keys"] == "models-"
    assert step["if"] == cache["if"] == "always() && steps.build_pypi.outcome == 'success'"
    assert step["continue-on-error"] == "${{ (inputs.torch || 'lean') != 'lean' }}"
    run = step["run"]
    # what the cache lacks: setup_models.py itself (its pins and SHA-256), by the PyPI layout's Python (with torch)
    assert ("& (Join-Path $layout 'python\\python.exe') -I (Join-Path $layout 'app\\setup_models.py') "
            "--models-dir $dir --agreed --brief --skip-ocr") in run
    assert "$fail = if ($env:TORCH_ROUTE -eq 'lean') { $false } else { $null }" in run
    # the files named are those mpscheck loads, as config pins them
    models = Path("M")
    # (Windows' paths, as the step's PowerShell names them, whatever system runs the test)
    named = [str(PureWindowsPath(*f.relative_to(models).parts)) for part in (LAMA, LAYOUT) for f in files_of(part, models)]
    assert named == [f"{LAMA_MODEL.dirname}\\{LAMA_MODEL.installed[0]}",
                     *(f"{LAYOUT_MODEL.dirname}\\{n}" for n, _sha in LAYOUT_MODEL.files)]
    assert "$files = @(" + ", ".join(f"'{n}'" for n in named) + ")" in run
    for never in ("Invoke-WebRequest", "curl", "huggingface.co"):
        assert never not in run, never


def test_the_comparison_says_what_differs_between_two_readings(tmp_path):
    compare = _load("compare_torch", HELPERS / "compare-torch.py")
    a = [{"order": 0, "unit": 0, "kind": "bubble", "bbox": [10, 10, 50, 80], "text_box": [12, 12, 48, 78],
          "source_text": "x", "status": "untranslated", "ocr_confidence": 0.91}]
    near = [dict(a[0], bbox=[11, 10, 50, 81], ocr_confidence=0.905)]
    assert compare.same_regions(a, near) == (True, [], 0.005)
    other = [dict(a[0], source_text="y", bbox=[20, 10, 50, 80])]
    same, notes, _most = compare.same_regions(a, other)
    assert not same and any("source_text 'x' against 'y'" in n for n in notes) and any("bbox" in n for n in notes)
    assert compare.same_regions(a, a + a)[1][0] == "1 regions against 2"
    assert compare.stats([3.0, 1.0, 2.0]) == {"n": 3, "median": 2.0, "least": 1.0, "most": 3.0}
    assert compare.stats([]) == {"n": 0}
    run = {"process": 9.0, "started_to_script": 0.1, "import_torch": 1.5, "setup": 4.0,
           "pages": {"p.png": {"cold": 2.0, "warm": [1.0, 1.2], "regions": a, "error": ""}}}
    runs = {"conda": [run, run], "pypi": [run, {"error": "exit code 1"}]}
    speed = compare.speed(runs["pypi"])
    assert speed["failed"] == ["exit code 1"] and speed["warm_s"]["p.png"]["median"] == 1.1
    found = compare.results(runs)
    assert found["equal"] is True and found["stable"] == {"conda": True, "pypi": True}
    lean = compare.results({"lean": [run], "pypi": [run]}, ("lean", "pypi"))
    assert lean["equal"] is True and lean["stable"] == {"lean": True, "pypi": True}
    # every model's times counted apart, cold and warm; a model that did not run is named
    models = {"lama": {"load": 2.0, "window": {"cold": 0.9, "warm": [0.5, 0.7]},
                       "tiled": {"cold": 3.0, "warm": [2.0, 2.2]}},
              "layout": {"load": 1.0, "cold": 0.8, "warm": [0.4, 0.6]},
              "readers": {"load": 3.0, "seconds": {"charspot": 0.2, "nar": 0.3, "cpt": 0.9}, "crops": {}}}
    timed = dict(run, models=models, memory_after_import={"working_set_mb": 190.0, "commit_mb": 390.0},
                 memory_at_end={"working_set_mb": 900.0, "peak_working_set_mb": 1500.0, "peak_commit_mb": 2000.0},
                 openblas={"threads": 4, "config": "OpenBLAS 0.3.34 DYNAMIC_ARCH"})
    none = {"lama": {"error": "no model"}, "layout": {"error": "no model"}, "readers": {"error": "no model"}}
    timed_speed = compare.speed([timed, dict(run, models=none)])
    assert timed_speed["lama_window_warm_s"]["median"] == 0.6 and timed_speed["lama_tiled_cold_s"]["n"] == 1
    assert timed_speed["layout_warm_s"]["median"] == 0.5 and timed_speed["readers_cpt_s"]["median"] == 0.9
    assert timed_speed["models_errors"] == {"lama": ["no model"], "layout": ["no model"], "readers": ["no model"]}
    assert timed_speed["memory_at_end"]["peak_working_set_mb"] == {"n": 1, "median": 1500.0, "least": 1500.0,
                                                                   "most": 1500.0}
    assert timed_speed["memory_after_import"]["commit_mb"]["median"] == 390.0
    assert timed_speed["openblas"]["threads"] == 4
    assert compare.speed([run])["models_errors"] == {}  # (a round without models: nothing said of them)
    assert [p for p in compare.PAGES if not (ROOT / p).is_file()] == []
    assert "MKL_DEBUG" not in (HELPERS / "compare-torch.py").read_text("utf-8")


def test_every_model_s_outputs_are_judged_by_mpscheck_s_own_bounds(tmp_path, monkeypatch):
    import numpy as np

    compare = _load("compare_torch", HELPERS / "compare-torch.py")
    picture = np.full((4, 5, 3), 0.4, np.float32)
    scores, ids = np.array([0.9, 0.2, 0.01]), np.array([0, 1, 2])
    boxes = np.array([[1.0, 2.0, 30.0, 40.0]] * 3)
    for prefix, levels, px in (("a", 1, 0.01), ("b", 0, 0.0)):  # (a: the one judged, b: PyPI's, the reference)
        for shape in compare.LAMA_SHAPES:
            np.save(tmp_path / f"{prefix}-lama-{shape}.npy", picture + np.float32(levels / 255))
        np.savez(tmp_path / f"{prefix}-layout.npz", scores=scores, ids=ids, boxes=boxes + px)
    judged = compare.judge(str(tmp_path / "a"), str(tmp_path / "b"))
    assert judged["lama"]["window"]["ok"] and judged["lama"]["tiled"]["ok"] and judged["layout"]["ok"]
    assert "at most 1 of 255 levels apart" in judged["lama"]["window"]["found"]
    np.save(tmp_path / "a-lama-tiled.npy", picture + np.float32(3 / 255))  # (beyond LAMA_LEVELS)
    np.savez(tmp_path / "a-layout.npz", scores=scores, ids=np.array([1, 1, 2]), boxes=boxes)  # (another class)
    judged = compare.judge(str(tmp_path / "a"), str(tmp_path / "b"))
    assert judged["lama"]["window"]["ok"] and not judged["lama"]["tiled"]["ok"] and not judged["layout"]["ok"]
    (tmp_path / "a-lama-window.npy").unlink()
    assert compare.judge(str(tmp_path / "a"), str(tmp_path / "b"))["lama"]["window"] == \
        {"ok": False, "found": "no picture of both"}
    # the readers: the same texts from each, charspot's score within CONFIDENCE_SLACK
    crops = {"p.png#0": {"charspot": "x", "charspot_score": 0.9, "nar": "x", "cpt": "x"}}
    same = compare.same_readers({"crops": crops}, {"crops": crops})
    assert same["ok"] and same["crops"] == 1 and same["differences"] == []
    other = {"p.png#0": dict(crops["p.png#0"], cpt="y", charspot_score=0.85)}
    found = compare.same_readers({"crops": other}, {"crops": crops})
    assert not found["ok"] and found["differences"][0] == "p.png#0: cpt 'y' against 'x'"
    assert "charspot's score up to 0.0500 apart" in found["differences"]
    assert not compare.same_readers({"crops": {}}, {"crops": {}})["ok"]  # (nothing read is not the same)
    # the outside: the first good round of each layout judged by the reference layout's Python; a model missing in
    # either is not the same, whatever the other gave
    for route, src in (("lean", "a"), ("pypi", "b")):
        for f in tmp_path.glob(f"{src}-*"):
            shutil.copy(f, tmp_path / f.name.replace(f"{src}-", f"models-{route}-1-", 1))
    np.save(tmp_path / "models-lean-1-lama-window.npy", picture)
    readers = {"crops": crops, "seconds": {}}
    good = {"models": {"lama": {"load": 1.0}, "layout": {"load": 1.0}, "readers": readers}}
    runs = {"lean": [{"error": "exit code 1"}, good], "pypi": [{"error": "no result"}, good]}
    real = subprocess.run

    def here(command, **kwargs):  # (the reference layout's python.exe: this one)
        assert command[0].endswith("python.exe") and command[2:4] == [command[2], "--judge"]
        return real([sys.executable, *command[1:]], **kwargs)

    monkeypatch.setattr(compare.subprocess, "run", here)
    judged = compare.models_judged(tmp_path / "pypi-layout", tmp_path, runs, ("lean", "pypi"))
    assert judged["lama"]["ok"] is False and "tiled: at most 3 of 255 levels apart" in judged["lama"]["said"]
    assert judged["layout"]["ok"] is False and judged["readers"]["ok"] is True
    missing = {"models": {"lama": {"error": "no model: lama-manga.safetensors"}, "layout": {"load": 1.0},
                          "readers": readers}}
    judged = compare.models_judged(tmp_path / "pypi-layout", tmp_path, {"lean": [missing], "pypi": [good]},
                                   ("lean", "pypi"))
    assert judged["lama"] == {"ok": False, "error": {"lean": "no model: lama-manga.safetensors"},
                              "said": "lean: no model: lama-manga.safetensors"}
    # a round without the models (or none at all) is not the same either
    judged = compare.models_judged(tmp_path / "pypi-layout", tmp_path, {"lean": [{"pages": {}}], "pypi": []},
                                   ("lean", "pypi"))
    assert judged["readers"]["said"] == "lean: not run; pypi: no round" and not judged["layout"]["ok"]


def _profiled_run(ops: dict, shapes: dict | None = None, seconds: float = 0.7) -> dict:
    return {"seconds": seconds, "profiled_seconds": seconds * 1.1, "profiler": "torch.profiler",
            "ops": [{"name": n, "self_ms": ms, "total_ms": ms, "calls": calls} for n, (ms, calls) in ops.items()],
            "shapes": [{"name": n, "shapes": s, "self_ms": ms, "total_ms": ms, "calls": 1}
                       for (n, s), ms in (shapes or {}).items()]}


def test_where_the_time_goes_puts_the_operators_of_both_torches_side_by_side():
    compare = _load("compare_torch", HELPERS / "compare-torch.py")
    lean = _profiled_run({"aten::mkldnn_convolution": (400.0, 90), "aten::_fft_c2r": (30.0, 18),
                          "aten::_fft_r2c": (25.0, 18), "aten::add": (5.0, 40), "aten::only_lean": (2.0, 1)},
                         {("aten::addmm", "[[512], [1, 256], [256, 512]]"): 9.0, ("aten::addmm", "[[8]]"): 1.0,
                          ("aten::lean_only", "[]"): 50.0})
    pypi = _profiled_run({"aten::mkldnn_convolution": (390.0, 90), "aten::_fft_c2r": (8.0, 18),
                          "aten::_fft_r2c": (7.0, 18), "aten::add": (5.5, 40)},
                         {("aten::addmm", "[[512], [1, 256], [256, 512]]"): 4.0, ("aten::addmm", "[[8]]"): 1.0},
                         seconds=0.6)
    table = compare.profile_tables(lean, pypi, top=4)
    assert [r["name"] for r in table["rows"]] == ["aten::mkldnn_convolution", "aten::_fft_c2r", "aten::_fft_r2c",
                                                  "aten::add"]
    assert table["rows"][1] == {"name": "aten::_fft_c2r", "ours_ms": 30.0, "ours_calls": 18, "pypi_ms": 8.0,
                                "pypi_calls": 18, "difference_ms": 22.0}
    assert table["every_operator_ms"] == [462.0, 410.5, 51.5] and table["seconds"] == [0.7, 0.6]
    # an operator one torch has not is there with the other's time alone
    only = compare.profile_tables(lean, pypi)["rows"]
    assert {"name": "aten::only_lean", "ours_ms": 2.0, "ours_calls": 1, "pypi_ms": None, "pypi_calls": None,
            "difference_ms": 2.0} in only
    # the shapes apart most among the groups both kept (a group one kept alone is not compared)
    assert [r["name"] for r in table["shapes_apart"]] == ["aten::addmm [[512], [1, 256], [256, 512]]",
                                                          "aten::addmm [[8]]"]
    assert table["shapes_apart"][0]["difference_ms"] == 5.0
    assert compare.PROFILE_TOP == 15 and compare.FFT_PAIRS == 36 and compare.FFT_SHAPES[0] == (1, 192, 32, 33)


def test_where_the_time_goes_runs_each_layout_s_python_once_and_keeps_all_it_found(tmp_path, monkeypatch):
    compare = _load("compare_torch", HELPERS / "compare-torch.py")
    lama = {"lean": _profiled_run({"aten::_fft_c2r": (30.0, 18)}), "pypi": _profiled_run({"aten::_fft_c2r": (8.0, 18)})}
    commands = []

    def here(command, **kwargs):  # (each layout's python.exe, run with --profile: what it would have written)
        commands.append(command)
        route = "lean" if "lean" in command[0] else "pypi"
        target = Path(command[command.index("--out") + 1])
        regions = json.loads(Path(command[command.index("--regions") + 1]).read_text("utf-8"))
        assert list(regions) == ["p/sample_page.png"] and regions["p/sample_page.png"] == [{"text_box": [1, 2, 30, 40]}]
        info = ["ATen/Parallel:", "at::get_num_threads() : 2", "Intel(R) oneAPI Math Kernel Library" if route == "pypi"
                else "OpenMP 201511 (a.k.a. OpenMP 4.5)", "std::thread::hardware_concurrency() : 4"]
        target.write_text(json.dumps({"torch": "2.15.0", "threads": 2, "logical": 4, "capability": "AVX512",
                                      "mkl": route == "pypi", "parallel_info": info, "processor": {},
                                      "fft_pairs_s": {"(1, 192, 32, 33)": {"1": 0.1, "2": 0.05, "4": 0.04}},
                                      "linear_rows_us": {"[1,768]x[768,768]": 211.3 if route == "lean" else 112.4},
                                      "lama_window": lama[route],
                                      "cpt": {"error": "FileNotFoundError: no model"} if route == "lean" else
                                      _profiled_run({"aten::addmm": (100.0, 300)})}), "utf-8")
        return subprocess.CompletedProcess(command, 0, b"", b"")

    monkeypatch.setattr(compare.subprocess, "run", here)
    run = {"pages": {"sample_page.png": {"regions": [{"text_box": [1, 2, 30, 40]}]}}}
    layouts = {"lean": tmp_path / "lean-layout", "pypi": tmp_path / "pypi-layout"}
    out = tmp_path / "check" / "torch-profile.json"
    out.parent.mkdir()
    found = compare.profile(layouts, tmp_path, {"lean": [{"error": "x"}, run], "pypi": [run]}, ("lean", "pypi"),
                            ["p/sample_page.png"], tmp_path / "models", out)
    assert len(commands) == 2 and all(c[1] == "-I" and c[3] == "--profile" for c in commands)
    assert commands[0][0] == str(layouts["lean"] / "python" / "python.exe")  # (ours first)
    assert commands[0][-2:] == ["--page-models", str(tmp_path / "models")]
    assert found["runs"]["lama_window"]["rows"][0]["difference_ms"] == 22.0
    assert found["runs"]["cpt"] == {"error": {"lean": "FileNotFoundError: no model"}}
    assert found["facts"]["pypi"]["mkl"] is True and found["facts"]["lean"]["threads"] == 2
    assert found["said"].startswith("LaMa, the window: every operator 30.0 ms against 8.0 ms; most apart "
                                    "aten::_fft_c2r +22.0 ms; CPT, every crop: not profiled (lean: ")
    assert "FFT pairs on (1, 192, 32, 33): lean 1 thread 0.1 s, 2 threads 0.05 s, 4 threads 0.04 s" in found["said"]
    assert "products of one row, us a call: [1,768]x[768,768] 211.3 against 112.4" in found["said"]
    assert found["facts"]["lean"]["linear_rows_us"] == {"[1,768]x[768,768]": 211.3}
    assert found["said"].endswith("threads 2 of 4 (AVX512) against 2 of 4 (AVX512)")
    kept = json.loads(out.read_text("utf-8"))
    assert set(kept) == {"routes", "inner", "compared"}
    assert kept["inner"]["pypi"]["cpt"]["ops"][0]["name"] == "aten::addmm"
    # a layout whose python wrote nothing: its error, the other still compared where it can be
    monkeypatch.setattr(compare.subprocess, "run",
                        lambda command, **kw: subprocess.CompletedProcess(command, 3, b"", b"Traceback\nOSError: x"))
    found = compare.profile(layouts, tmp_path, {"lean": [run], "pypi": [run]}, ("lean", "pypi"),
                            ["p/sample_page.png"], None, out)
    assert found["facts"]["lean"] == {"error": "exit code 3: Traceback | OSError: x"}
    assert found["runs"]["lama_window"]["error"]["lean"] == "exit code 3: Traceback | OSError: x"


def test_the_profile_s_timing_and_profiler_run_with_the_torch_here():
    """`fft_pairs` and `profiled` with the torch of the test's environment: the same code the layouts run."""
    torch = pytest.importorskip("torch")
    compare = _load("compare_torch", HELPERS / "compare-torch.py")
    own = torch.get_num_threads()
    monkey = compare.FFT_SHAPES
    try:
        compare.FFT_SHAPES = ((1, 4, 8, 9),)
        pairs = compare.fft_pairs(torch)
    finally:
        compare.FFT_SHAPES = monkey
    assert list(pairs) == ["(1, 4, 8, 9)"] and "1" in pairs["(1, 4, 8, 9)"] and torch.get_num_threads() == own
    # the CPT reader's products of one row, as its decoding makes them: microseconds a call
    assert compare.LINEAR_ROWS == ((768, 768), (768, 6822), (3072, 768), (768, 3072))
    rows = compare.linear_rows(torch, ((16, 8), (8, 32)))
    assert list(rows) == ["[1,16]x[16,8]", "[1,8]x[8,32]"] and all(v > 0 for v in rows.values())
    linear = torch.nn.Linear(16, 8)
    x = torch.rand(2, 16)

    def call():
        with torch.inference_mode():
            return torch.fft.rfftn(linear(x), dim=(-1,))

    got = compare.profiled(torch, call)
    assert "error" not in got, got.get("error")
    names = {r["name"] for r in got["ops"]}
    assert {"aten::addmm", "aten::_fft_r2c"} <= names, names
    assert got["ops"] == sorted(got["ops"], key=lambda r: -r["self_ms"]) and got["seconds"] >= 0
    assert any(r["name"] == "aten::addmm" and "16" in r["shapes"] for r in got["shapes"])
    assert compare._capability(torch)


@pytestmark_workflow
def test_microsoft_s_c_runtime_framework_package_is_shown_on_the_runner_before_the_install():
    ids = [s.get("id") for s in _steps() if s.get("id")]
    assert ids.index("sign") < ids.index("vclibs") < ids.index("install")
    step = _step("vclibs")
    assert step["if"] == "always() && steps.build.outcome == 'success'"
    run = step["run"]
    for needed in ("Get-AppxPackage -AllUsers -Name", "''X64''", "$build['vclibs']",
                   "ExtensionSDKs\\Microsoft.VCLibs.Desktop\\14.0",
                   "Appx\\Retail\\x64\\Microsoft.VCLibs.x64.14.00.Desktop.appx", "SDKManifest.xml",
                   "FrameworkIdentity-Retail", "Get-AuthenticodeSignature", "O=Microsoft Corporation",
                   "verify /pa", "Get-FileHash -LiteralPath $appx -Algorithm SHA256", "AppxManifest.xml",
                   "Add-AppxPackage -Path '$appx'", "VCLIBS_DIR=", "$native['vc_runtime'].Keys", "'14.44.35211'",
                   "$native['vc_toolsets']['per_dll']", "$perDll[$dll]['linkers']", "$facts['newer_than_framework']",
                   "Set-Fact 'vclibs'", "Complete-Step $step"):
        assert needed in run, needed
    # every DLL it holds that the package imports is a check; how new it is against the files' linkers, and against
    # what conda-forge's packages ask (with conda-forge's torch alone), are findings that name the files (decided:
    # the framework's runtime is used all the same)
    assert "Add-Check $step 'it holds every C++ runtime DLL the package''s files import' ($missing.Count -eq 0)" in run
    assert ("Add-Check $step \"$($dll): the files importing it linked by build tools newer than the framework's copy "
            "($(if ($copy) { $copy } else { 'not in it' })) (Microsoft's rule; findings)\" $null") in run
    assert "if ($env:TORCH_ROUTE -eq 'conda') {" in run and "(vc14_runtime >= $condaAsks; findings)\" $null" in run
    # name by name, for every file: a check (tools/msix_native.py runtime-names)
    assert ("& python tools/msix_native.py runtime-names (Join-Path $BuildDir 'layout') $inUse[0].InstallLocation "
            "--out $names") in run
    assert ("Add-Check $step 'every name the package''s files import from the C++ runtime is exported by the "
            "framework''s copy' ($code -eq 0 -and $byName.Count -gt 0)") in run
    assert step["env"]["TORCH_ROUTE"] == "${{ inputs.torch || 'lean' }}"
    # nothing is downloaded: Visual Studio's copy on the runner, or what Windows has
    for never in ("Invoke-WebRequest", "Invoke-RestMethod", "curl", "http", "aka.ms", "Start-BitsTransfer"):
        assert never not in run, never
    # the newer copy is installed, never an older one over a newer
    assert "[version]$copy['version'] -gt [version]$top[0].Version" in run


@pytestmark_workflow
def test_the_package_s_process_says_where_its_c_runtime_comes_from_then_runs_with_system32_s_copies_gone():
    compare = _load("compare_torch", HELPERS / "compare-torch.py")
    ids = [s.get("id") for s in _steps() if s.get("id")]
    assert ids.index("hooks") < ids.index("runtime") < ids.index("build_pypi")
    assert ids[-1] == "framework_only"  # (last: System32's copies are moved away)
    runtime, alone = _step("runtime"), _step("framework_only")
    assert runtime["if"] == "always() && steps.models.outcome == 'success'"
    assert alone["if"] == "always() && steps.runtime.outcome != 'skipped' && steps.sign.outcome == 'success'"
    pages = "$pages = @(" + ", ".join(f"'{p}'" for p in compare.PAGES) + ")"
    for run in (runtime["run"], alone["run"]):
        assert pages in run  # (the comparison's pages)
        assert ("& $AliasPath -u .github/store-package/compare-torch.py --inner --native tools/msix_native.py "
                "--repeats 0 --engine $engine") in run
        assert "Join-Path $env:PKG_DIR 'app\\engine\\llama-server.exe'" in run and "Get-RuntimeHeld $seen" in run
    run = runtime["run"]
    for needed in ("its msvcp140.dll is the framework package''s", "no C++ runtime DLL of System32 is in its process",
                   "$env:TASLATION_MODELS_DIR = $env:MODELS_OUTSIDE", "Set-Fact 'runtime_in_package'",
                   "robocopy $env:MODELS_OUTSIDE $kept /E /NFL", "$LASTEXITCODE -lt 8"):
        assert needed in run, needed
    assert "/XF" not in run  # (the translation model kept too: the last step translates a page)
    run = alone["run"]
    control = "& python -I -c \"import ctypes; ctypes.WinDLL('msvcp140.dll', winmode=0x800)\""
    assert control in run  # (LOAD_LIBRARY_SEARCH_SYSTEM32: System32 alone)
    order = ["Import-Certificate -FilePath (Join-Path $BuildDir 'trial.cer')",
             "Install-Package $step (Join-Path $BuildDir 'TASlation-trial.msix')",
             "a plain process loads msvcp140.dll from System32 before (the control)", "takeown /F $file /A",
             "icacls $file /grant '*S-1-5-32-544:F'",
             "Move-Item -LiteralPath $file -Destination (Join-Path $away $name)",
             "a plain process can no longer load msvcp140.dll from System32 (the control)",
             "$env:TASLATION_MODELS_DIR = Join-Path $env:RUNNER_TEMP 'store-readers-models'",
             "compare-torch.py --same (Join-Path $CheckDir 'runtime-in-package.json') $out",
             "Set-Fact 'framework_only'",
             # a page translated as the translate step does it, with System32's copies still away
             ("& python -u .github/store-package/translate-in-package.py tests/fixtures/sample_page.png "
              "--alias $AliasPath"),
             "taslation translate in the package translated a page with System32''s copies gone",
             "the translation program it started ran from the package (app\\engine)",
             "Stop-Process -Id $p.Id", "Set-Fact 'translate_framework_only' $done", "} finally {",
             "Move-Item -LiteralPath (Join-Path $away $name) -Destination (Join-Path $system $name)",
             "System32''s copies put back", "Remove-Package $step",
             "Get-ChildItem -Path 'Cert:\\LocalMachine\\TrustedPeople'",
             "Complete-Step $step"]
    assert [run.index(x) for x in order] == sorted(run.index(x) for x in order)
    body = run[run.index("try {"):run.index("} finally {")]
    assert not re.search(r"(?m)(^|[;{])\s*exit\b(?!\s*=)", body) and "Complete-Step" not in body  # (put back always)
    assert "$away = Join-Path $env:SystemDrive 'system32-cpp-runtime-away'" in run  # (System32's volume)
    put_back = [s for s in _steps() if s.get("name", "").startswith("System32's copies of the C++ runtime put back")]
    assert len(put_back) == 1 and put_back[0]["if"] == "always() && steps.framework_only.outcome != 'skipped'"
    names = [s.get("name") for s in _steps()]
    assert names.index(put_back[0]["name"]) == names.index(alone["name"]) + 1 < names.index("Job summary")
    assert "$away = Join-Path $env:SystemDrive 'system32-cpp-runtime-away'" in put_back[0]["run"]
    # the runtime's files as its redistributable puts them into System32; never .NET's own
    files = re.search(r"\$CppRuntimeFiles = @\(([^)]*)\)", _helpers()).group(1)
    named = re.findall(r"'([\w.]+)'", files)
    assert {"msvcp140.dll", "msvcp140_atomic_wait.dll", "vcruntime140.dll", "vcruntime140_1.dll",
            "vcruntime140_threads.dll", "concrt140.dll"} <= set(named) and not [n for n in named if "clr" in n]
    assert "takeown" not in _helpers() and "Move-Item" not in _helpers()


@pytest.mark.skipif(not shutil.which("pwsh"), reason="PowerShell 7 (the runner's shell) is not installed")
@pytest.mark.skipif(sys.platform != "win32", reason=(
    "helpers.ps1's Get-RuntimeHeld runs on the Windows runner alone: Windows' paths and its System32 "
    "([Environment]::SystemDirectory)"))
def test_each_runtime_dll_a_process_held_is_said_to_come_from_the_framework_the_package_or_system32(tmp_path):
    seen = tmp_path / "seen.json"
    framework, package = tmp_path / "Microsoft.VCLibs_x64", tmp_path / "TASlation_x64"
    system = os.environ.get("SystemRoot", r"C:\Windows") + r"\System32"
    paths = [str(framework / "msvcp140.dll"), str(package / "python" / "vcruntime140.dll"),
             str(package / "python" / "numpy.libs" / "msvcp140-a4c2.dll"), system + r"\VCRUNTIME140_1.dll",
             r"D:\elsewhere\concrt140.dll"]
    seen.write_text(json.dumps({"census": {"vc_runtime": paths}}), "utf-8")
    env = {**os.environ, "RUNNER_TEMP": str(tmp_path), "VCLIBS_DIR": str(framework) + "\\", "PKG_DIR": str(package)}
    command = (f". '{HELPERS / 'helpers.ps1'}'; $s = Get-Content -LiteralPath '{seen}' -Raw | ConvertFrom-Json "
               "-AsHashtable; Get-RuntimeHeld $s | ConvertTo-Json -Depth 4")
    r = subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", "-Command", command], capture_output=True, text=True,
                       timeout=120, stdin=subprocess.DEVNULL, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    out = json.loads(r.stdout)
    assert [(e["name"], e["from"]) for e in out["held"]] == [
        ("msvcp140.dll", "framework"), ("vcruntime140.dll", "package"), ("msvcp140-a4c2.dll", "package"),
        ("vcruntime140_1.dll", "System32"), ("concrt140.dll", "other")]
    assert out["held"][0]["version"] == "?"  # (no such file here)


def test_two_readings_of_the_same_pages_are_compared_region_by_region(tmp_path):
    compare = _load("compare_torch", HELPERS / "compare-torch.py")
    region = {"order": 0, "unit": 0, "kind": "bubble", "bbox": [10, 10, 50, 80], "text_box": [12, 12, 48, 78],
              "source_text": "x", "status": "untranslated", "ocr_confidence": 0.91}
    a = {"pages": {"p.png": {"regions": [region], "error": ""}, "q.png": {"regions": [], "error": ""}}}
    assert compare.same_readings(a, a)["same"] is True
    other = {"pages": {"p.png": {"regions": [dict(region, source_text="y")], "error": ""}}}
    found = compare.same_readings(a, other)
    assert found["same"] is False and found["pages"]["p.png"]["same"] is False
    assert found["pages"]["q.png"] == {"same": False, "differences": ["not read in the second"]}
    failed = {"pages": {"p.png": {"regions": [region], "error": "boom"}, "q.png": {"regions": [], "error": ""}}}
    assert compare.same_readings(a, failed)["same"] is False
    assert compare.same_readings({"pages": {}}, {"pages": {}})["same"] is False  # (nothing read is not the same)
    (tmp_path / "a.json").write_text(json.dumps(a), "utf-8")
    r = subprocess.run([sys.executable, str(HELPERS / "compare-torch.py"), "--same", str(tmp_path / "a.json"),
                        str(tmp_path / "a.json"), "--out", str(tmp_path / "same.json")], capture_output=True,
                       timeout=120, stdin=subprocess.DEVNULL)
    assert r.returncode == 0 and json.loads((tmp_path / "same.json").read_text("utf-8"))["same"] is True
    script = (HELPERS / "compare-torch.py").read_text("utf-8")
    assert 'subprocess.run([str(args.engine), "--version"]' in script and 'out["engine"]' in script


@pytestmark_workflow
def test_the_package_s_python_runs_without_dash_i_and_its_isolation_is_shown_against_a_hostile_environment():
    text = WORKFLOW.read_text("utf-8")
    # (the ._pth file isolates it: the checks run it as a person's program would be run, -I given by no one)
    assert "$AliasPath -I" not in text and "PYTHONPATH = $env:GITHUB_WORKSPACE" not in text
    run = _step("isolation")["run"]
    for needed in ("$env:PYTHONPATH = Join-Path $hostile 'path'", "$env:PYTHONUSERBASE = Join-Path $hostile 'userbase'",
                   "$env:PYTHONHOME = Join-Path $hostile 'home'", "Push-Location $hostile",
                   "New-MarkingModules (Join-Path $hostile 'path')", "New-MarkingModules $hostile $markers 'cwd'",
                   "isolation --hostile $hostile --out $out", "the control", "Remove-Item Env:PYTHONHOME"):
        assert needed in run, needed
    assert run.index("the control") < run.index("$env:PYTHONHOME =")  # (the runner's Python would not start with it)
    store = _step("store_gui")["run"]
    assert "site.getusersitepackages()" in store and "} finally {" in store and "Remove-Item -LiteralPath $created" in store
    assert store.index("New-MarkingModules $userSite") < store.index("Start-EntryWindow")
    probe = (HELPERS / "probe.py").read_text("utf-8")
    assert 'children = {"sys.executable": [sys.executable], "python.exe":' in probe
    assert '"TCL_LIBRARY"' in probe


@pytestmark_workflow
def test_the_models_and_state_folders_are_the_ones_the_packaged_program_names():
    text = WORKFLOW.read_text("utf-8")
    assert ".taslation\\models" not in text and "Join-Path $StateDir 'models'" not in text
    probe_step = _step("probe")["run"]
    assert '"MODELS_INSIDE=$($seen[\'models_dir\'])" >> $env:GITHUB_ENV' in probe_step
    assert '"MODELS_OUTSIDE=$(Resolve-PackagePath $seen[\'models_dir\'])" >> $env:GITHUB_ENV' in probe_step
    assert "models_dir_outside_package" in probe_step
    # the package's own data folder, as packaged.py names it (DATA_FOLDER under Packages\<family>), one real path
    expected = "Packages\\$($env:PKG_FAMILY)\\" + "\\".join(packaged.DATA_FOLDER) + "\\models"
    assert f'$expected = Join-Path $env:LOCALAPPDATA "{expected}"' in probe_step
    for needed in ("$modelsFolder['same_in_child']", "$modelsFolder['read_back']",
                   "both files are found from outside the package at that same path", "Remove-Item -LiteralPath $file"):
        assert needed in probe_step, needed
    assert "$models = $env:MODELS_OUTSIDE" in _step("models")["run"]
    assert "'--models', $env:MODELS_INSIDE" in _step("standin")["run"]
    assert "function Resolve-PackagePath" in _helpers() and "LocalCache\\Local" in _helpers()
    probe = (HELPERS / "probe.py").read_text("utf-8")
    assert 'and inside and facts["models_dir_outside_package"]' in probe
    assert 'facts["models_dir_is_package_data"] = data is not None and config.default_models_dir() == data / "models"' in probe
    # llama-server's -m in that folder (the translation), the folder gone with the trial form, the state folder kept
    assert "llama-server read its model from the package''s data folder" in _step("translate")["run"]
    remove = _step("remove_trial")["run"]
    assert "its models folder went with it" in remove and "-not (Test-Path -LiteralPath $env:MODELS_OUTSIDE)" in remove
    assert remove.index("$before = @(Get-StateEntries)") < remove.index("Remove-Package $step")
    assert "TASlation''s state folder stays with all it held" in remove and "$lost.Count -eq 0" in remove
    store = _step("store_gui")["run"]
    assert store.index("'no models are there for it'") < store.index("Start-EntryWindow")


@pytestmark_workflow
def test_both_forms_windows_get_to_the_legal_notice_and_the_entry_starts_despite_another_tcl():
    from taslation import notice

    assert f"$NoticeTitle = '{notice.TITLES['en']}'" in _helpers()
    for step_id, picture in (("gui", "window.png"), ("store_gui", "window-store.png")):
        assert f"Start-EntryWindow $step (Join-Path $CheckDir '{picture}') $NoticeTitle" in _step(step_id)["run"]
    assert "it is the legal notice, '$Expect'" in _helpers()
    run = _step("isolation")["run"]
    for needed in ("$env:TCL_LIBRARY = Join-Path $hostile 'tcl'", "$env:TK_LIBRARY = Join-Path $hostile 'tk'",
                   "Start-AliasWindow $step (Join-Path $CheckDir 'tcl-window-console.txt') $NoticeTitle",
                   "Remove-Item Env:TCL_LIBRARY, Env:TK_LIBRARY", "tk\\tk.tcl", "tcl_library_left_out"):
        assert needed in run, needed
    assert run.index("Start-AliasWindow") < run.index("Remove-Item Env:TCL_LIBRARY")
    assert "-ArgumentList @('-m', 'taslation', 'gui')" in _helpers() and "function Watch-Window" in _helpers()
    probe = (HELPERS / "probe.py").read_text("utf-8")
    assert 'TCL_LEFT_OUT = "from taslation.packaged import leave_foreign_tcl' in probe


@pytestmark_workflow
def test_the_workflow_and_the_build_name_the_same_package(build):
    text = WORKFLOW.read_text("utf-8")
    helpers = _helpers()
    assert "-Subject $Publisher" in text  # (a package is signed by its publisher's certificate: build.json's)
    assert f"$Publisher = '{build.PUBLISHER}'" in helpers and ".identity.publisher" in helpers
    assert f"$PackageName = '{build.IDENTITY_NAME}'" in helpers and ".identity.name" in helpers
    assert f"$Alias = '{build.ALIAS}'" in helpers and f"$GuiParameters = '{build.GUI_PARAMETERS}'" in helpers
    assert f"!{build.APP_ID}\"" in helpers
    assert f"'app\\{packaged.MARKER}'" in helpers
    for name in build.PACKAGE_FILES.values():
        assert f"'{name}'" in text, name


@pytestmark_workflow
def test_the_helpers_it_names_are_there_ascii_and_parse():
    text = WORKFLOW.read_text("utf-8")
    named = set(re.findall(r"\.github[/\\]store-package[/\\](\w[\w-]*\.\w+)", text))
    assert named == {"helpers.ps1", "probe.py", "translate-in-package.py", "summary.py", "setup-window.py",
                     "build-requirements.txt", "compare-torch.py"}
    for name in named:
        assert (HELPERS / name).is_file(), name
    for path in (WORKFLOW, TOOL, TOOL.with_name("msix_native.py"), LOCK_FILE,
                 *(p for p in HELPERS.iterdir() if p.is_file()),
                 *(p for p in (ROOT / "tools" / "msix-licences").iterdir() if p.is_file())):
        assert all(b < 128 for b in path.read_bytes()), path.name
    for name in ("probe.py", "translate-in-package.py", "summary.py", "setup-window.py", "compare-torch.py"):
        ast.parse((HELPERS / name).read_text("utf-8"))


@pytestmark_workflow
@pytest.mark.skipif(not shutil.which("pwsh"), reason="PowerShell 7 (the runner's shell) is not installed")
def test_every_step_and_helpers_ps1_parse_in_powershell_7(tmp_path):
    scripts = [HELPERS / "helpers.ps1"]
    for job_name, job in _workflow()["jobs"].items():  # (the lean_wheel job's steps too)
        for i, step in enumerate(job["steps"]):
            if "run" in step:
                scripts.append(tmp_path / f"{job_name}-step{i:02d}.ps1")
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


def test_the_summary_says_how_the_lean_wheel_came():
    summary = _load("store_summary_lean", HELPERS / "summary.py")
    lean = {"wheel": "torch-2.15.0+lean-cp313-cp313-win_amd64.whl", "wheel_bytes": 63418847, "recipe": "83c7",
            "revision": 3, "openblas": "0.3.34", "openmp": "llvm-openmp 23.1.7", "msvc_toolset": "14.40"}
    lines = summary.torch_source({"route": "lean", "version": "2.15.0", "native": {},
                                  "lean": {**lean, "delivered": {"by": "lock", "release": "lean-torch-83c7",
                                                                 "run": 41, "url": "x"}}})
    assert lines[1] == ("  - the wheel torch-2.15.0+lean-cp313-cp313-win_amd64.whl (63.4 MB), recipe 83c7 (revision 3); "
                        "OpenBLAS 0.3.34, llvm-openmp 23.1.7; MSVC toolset 14.40; by tools/lean-torch-lock.json: "
                        "release lean-torch-83c7, built by run 41")
    lines = summary.torch_source({"route": "lean", "version": "2.15.0", "native": {},
                                  "lean": {**lean, "delivered": {"by": "cache"}}})
    assert lines[1].endswith("; from this branch's cache (lean-torch.yml's)")


def test_the_summary_shows_where_the_time_goes_side_by_side():
    summary = _load("store_summary", HELPERS / "summary.py")
    compare = _load("compare_torch", HELPERS / "compare-torch.py")
    lean = _profiled_run({"aten::_fft_c2r": (30.0, 18), "aten::a|b": (1.0, 2)},
                         {("aten::addmm", "[[512], [1, 256]]"): 9.0})
    pypi = _profiled_run({"aten::_fft_c2r": (8.0, 18)}, {("aten::addmm", "[[512], [1, 256]]"): 4.0}, seconds=0.6)
    info = ["ATen/Parallel:", "at::get_num_threads() : 2", "at::get_num_interop_threads() : 2",
            "OpenMP 201511 (a.k.a. OpenMP 4.5)", "omp_get_max_threads() : 2", "MKL not available",
            "std::thread::hardware_concurrency() : 4", "ATen parallel backend: OpenMP"]
    prof = {"routes": ["lean", "pypi"],
            "facts": {"lean": {"torch": "2.15.0+lean", "threads": 2, "logical": 4, "capability": "AVX512",
                               "mkl": False, "parallel_info": info,
                               "fft_pairs_s": {"(1, 192, 32, 33)": {"1": 0.1076, "2": 0.0537, "4": 0.05}},
                               "linear_rows_us": {"[1,768]x[768,768]": 211.3, "[1,768]x[768,6822]": 115.0}},
                      "pypi": {"error": "exit code 1: OSError"}},
            "runs": {"lama_window": compare.profile_tables(lean, pypi),
                     "cpt": {"error": {"lean": "FileNotFoundError: no model"}}}}
    text = "\n".join(summary.profile(prof))
    assert ("- lean: torch 2.15.0+lean, 2 threads of 4 logical processors, CPU capability AVX512, MKL False; "
            "at::get_num_threads() : 2; omp_get_max_threads() : 2; std::thread::hardware_concurrency() : 4; "
            "ATen parallel backend: OpenMP") in text
    assert ("  - LaMa's 36 FFT pairs on (1, 192, 32, 33): 0.1076 s with 1 thread, 0.0537 s with 2 threads, 0.05 s "
            "with 4 threads") in text
    assert "- PyPI: not profiled (exit code 1: OSError)" in text
    assert "| product | lean us | PyPI us | lean / PyPI |" in text and "| [1,768]x[768,768] | 211.3 | None |  |" in text
    both = {**prof, "facts": {**prof["facts"], "pypi": {"linear_rows_us": {"[1,768]x[768,768]": 112.4}}}}
    assert "| [1,768]x[768,768] | 211.3 | 112.4 | 1.88 |" in "\n".join(summary.profile(both))
    assert "LaMa, the window, warm: lean 0.7 s (0.77 s profiled), PyPI 0.6 s (0.66 s profiled)" in text
    assert "| operator | lean self ms (calls) | PyPI self ms (calls) | lean - PyPI ms |" in text
    assert "| aten::_fft_c2r | 30.0 (18) | 8.0 (18) | +22.0 |" in text
    assert "| aten::a\\|b | 1.0 (2) | None (None) | +1.0 |" in text  # (a bar in a name kept out of the table's cells)
    assert "| every operator | 31.0 | 8.0 | +23.0 |" in text
    assert "| aten::addmm [[512], [1, 256]] | 9.0 (1) | 4.0 (1) | +5.0 |" in text
    assert "CPT, every crop, warm: not profiled (lean: FileNotFoundError: no model)" in text
    # in the comparison's section, before MKL's variations
    lines = summary.comparison({"routes": ["lean", "pypi"], "profile": prof, "variations_not_run": "no MKL"})
    assert lines.index("- not run: no MKL") > lines.index("| every operator | 31.0 | 8.0 | +23.0 |")


def test_the_summary_lists_the_checks_the_forms_the_savings_the_licences_and_the_kit_s_findings(tmp_path):
    summary = _load("store_summary", HELPERS / "summary.py")
    (tmp_path / "results.jsonl").write_text(
        json.dumps({"step": "Install", "what": "installed", "ok": True, "detail": ""}) + "\n"
        + json.dumps({"step": "Window", "what": "a window", "ok": False, "detail": "none"}) + "\n", "utf-8")
    build = {"sizes": {"total": 2_000_000}, "identity": {"name": "TASlation.Trial", "publisher": "CN=TASlation trial",
                                                         "placeholder": True},
             "forms": {"store": {"file": "TASlation-store.msix", "bytes": 1e6, "applications": ["TASlation"]},
                       "trial": {"file": "TASlation-trial.msix", "bytes": 1e6,
                                 "applications": ["TASlation", "TrialPython"]}},
             "left_out": {"a package's own tests": {"files": 10, "bytes": 3e6}}, "left_out_bytes": 3e6,
             "findings": {"executables": [], "archives": ["x.gz"], "non_ascii_names": []},
             "resources_pri": {"said": "57 variants of 3 logos"},
             "licences": {"components": 60, "texts": 120, "to_look_at": ["tqdm 4.70.1: MPL-2.0 AND MIT"]}}
    setup = {"window": {"title": "Setting up TASlation", "size": [600, 640], "work_area": [0, 0, 1024, 728],
                        "texts": ["a", "b"], "needs": {"total_bytes": 2.5e9, "ocr": ["m1"], "fonts": 14,
                                                       "model": "plamo"}},
             "stopped": {"bytes_at_cancel": 17e6, "seconds_to_stop": 1.2, "parts": {"m1.part/x.part": 1},
                         "part_bytes": 17e6, "reason": "Stopped."},
             "resumed": {"seconds": 30, "watched": {"x": 1}, "began_anew": {}, "written_again": {},
                         "kept_whole": ["m1.part/SHA256SUMS"]},
             "done": {"files": 40, "mb": 2449.6}, "pictures": {"before": "setup-window.png", "during": ""}}
    build["torch"] = {"route": "conda", "version": "2.15.0", "zstd": "zstandard 0.26.0",
                      "packages": [{"name": "mkl", "version": "2026.2.1", "build": "h_12", "download_bytes": 117.9e6,
                                    "licence": "LicenseRef-IntelSimplifiedSoftwareOct2022"}],
                      "mkl": {"kept": {"mkl_rt.2.dll": 1}, "kept_bytes": 576e6, "dlls_in_mkl": 2,
                              "missing": ["mkl_cdft_core.2.dll"]},
                      "left_out": {"Lib/site-packages/torch/lib/libprotoc.dll": {"bytes": 1, "why": "nothing imports"}},
                      "native": {"openmp_files": {"python/Lib/site-packages/torch/lib/libiomp5md.dll": {
                                     "whose": "LLVM", "forwards_to": ["libomp.dll"]}},
                                 "openmp_runtimes_held": [{"path": "C:\\x\\libomp.dll"}], "mkl_loaded": ["mkl_avx2.2.dll"],
                                 "vc_runtime": {"msvcp140.dll": {"in_package": [], "windows": "14.44.35211.0"}},
                                 "unmet_by_design": [{"file": "python/mkl_tbb_thread.3.dll", "imports": "tbb12.dll",
                                                      "why": "MKL's TBB threading layer"}],
                                 "vc_toolsets": {"newest": "14.44", "by": ["python/numpy/x.pyd"]},
                                 "python_vcruntime140": {"version": "14.44.35211.0", "conda_forge_asks": ">= 14.44.35211",
                                                         "meets": True}, "problems": []}}
    compare = {"cpu": {"name": "AMD EPYC", "vendor": "AMD", "cores": 4}, "rounds": 5, "repeats": 2,
               "results": {"equal": False, "stable": {"conda": True, "pypi": True},
                           "pages": {"sample_page.png": {"same": False, "differences": ["region 2: source_text"]}}},
               "translate": {"same_counts": True, "conda": {"read": 6, "translated": 6},
                             "pypi": {"read": 6, "translated": 6}},
               "speed": {"conda": {"import_torch_s": {"n": 5, "median": 1.2, "least": 1.1, "most": 1.4},
                                   "warm_s": {"sample_page.png": {"n": 10, "median": 1.0, "least": 0.9, "most": 1.1}}},
                         "pypi": {"import_torch_s": {"n": 5, "median": 1.5, "least": 1.4, "most": 1.6},
                                  "warm_s": {"sample_page.png": {"n": 10, "median": 1.1, "least": 1.0, "most": 1.2}}},
                         "conda_over_pypi_warm": 0.91},
               "variations": [{"name": "MKL_CBWR=COMPATIBLE", "conda": {"same_as_its_first": True,
                                                                         "all_pages_warm_s": 5.0, "mkl_loaded": []},
                               "pypi": {"error": "exit code 1"}}],
               "variations_not_run": "MKL_ENABLE_INSTRUCTIONS: not on AMD's",
               "models": {"lama": {"ok": True, "said": "window: at most 1 of 255 levels apart"},
                          "layout": {"ok": False, "said": "conda: no model: model.safetensors not there"}}}
    vclibs = {"name": "Microsoft.VCLibs.140.00.UWPDesktop", "min_version": "14.0.33728.0",
              "installed_before": [{"version": "14.0.30704.0", "signature": "Store"}],
              "sdk_manifest": "Microsoft.VCLibs.140.00.UWPDesktop, MinVersion = 14.0.33728.0",
              "visual_studio_copy": {"identity": "Microsoft.VCLibs.140.00.UWPDesktop 14.0.33728.0 x64", "sha256": "AB",
                                     "signature": "Valid", "signer": "CN=Microsoft Corporation"},
              "in_use": {"version": "14.0.33728.0", "signature": "Developer",
                         "dlls": {"msvcp140.dll": "14.40.33728.0", "vcruntime140.dll": "14.40.33728.0"}},
              "missing": ["msvcp140_atomic_wait.dll"],
              "newer_than_framework": {
                  "msvcp140.dll": {"framework": "14.40.33728.0", "package_copies": [], "linked_newer": []},
                  "vcruntime140.dll": {"framework": "14.40.33728.0",
                                       "package_copies": ["python/vcruntime140.dll 14.51.36247.0"],
                                       "linked_newer": ["python/python313.dll (14.44)",
                                                        "torch/lib/libomp.dll (14.44)"]}}}
    held = [{"name": "msvcp140.dll", "from": "framework", "version": "14.40.33728.0", "path": "C:\\x"},
            {"name": "vcruntime140.dll", "from": "package", "version": "14.51.36247.0", "path": "C:\\y"}]
    (tmp_path / "facts.json").write_text(json.dumps({"build": build, "setup_window": setup, "compare_torch": compare,
                                                     "build_pypi": {"sizes": {"total": 9e8}}, "vclibs": vclibs,
                                                     "runtime_in_package": {"held": held},
                                                     "framework_only": {"held": held, "same_as_with_system32": True,
                                                                        "moved": ["msvcp140.dll"]},
                                                     "translate_framework_only": {"bubbles": 6, "read": 6,
                                                                                  "translated": 6, "seconds": 41.5,
                                                                                  "exit_code": 0}}), "utf-8")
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
    assert "- the store form, TASlation-store.msix: 1.0 MB, applications TASlation" in text
    assert "- the trial form, TASlation-trial.msix: 1.0 MB, applications TASlation, TrialPython" in text
    assert "(the trial placeholders)" in text and "- resources.pri: 57 variants of 3 logos" in text
    assert "- a package's own tests: 10 files, 3.0 MB" in text and "3.0 MB in all" in text
    assert "- archives: x.gz" in text and "- executables" not in text and "- non_ascii_names" not in text
    assert "60 components" in text and "- tqdm 4.70.1: MPL-2.0 AND MIT" in text
    assert "### The first-run window" in text and "600 x 640 on a work area of 1024 x 728" in text
    assert "- torch 2.15.0 from conda-forge (zstd read by zstandard 0.26.0)" in text
    assert "  - mkl 2026.2.1 (h_12): LicenseRef-IntelSimplifiedSoftwareOct2022; downloaded 117.9 MB" in text
    assert "- MKL whole: 1 of its 2 DLLs, 576.0 MB; MISSING: mkl_cdft_core.2.dll" in text
    assert ("- met by nothing, by design: python/mkl_tbb_thread.3.dll imports tbb12.dll "
            "(MKL's TBB threading layer)") in text
    assert "- the newest build tools that linked a file importing the C++ runtime: 14.44 (python/numpy/x.pyd)" in text
    assert "### Microsoft's C++ runtime" in text
    assert "- the manifests: Microsoft.VCLibs.140.00.UWPDesktop >= 14.0.33728.0" in text
    assert "- on this runner before: 14.0.30704.0 (Store)" in text and "SHA-256 AB" in text
    assert "- in use: 14.0.33728.0 (Developer): msvcp140.dll 14.40.33728.0, vcruntime140.dll 14.40.33728.0" in text
    assert "- imported by the package and NOT in it: msvcp140_atomic_wait.dll" in text
    assert ("- the package's process, with System32's copies there: msvcp140.dll 14.40.33728.0 (framework); "
            "vcruntime140.dll 14.51.36247.0 (package)") in text
    assert "- the package's process, with System32's copies moved away:" in text
    assert "  - the same regions and texts as with them: True; moved: msvcp140.dll" in text
    assert "- LaMa's fill, the two layouts: agree (window: at most 1 of 255 levels apart)" in text
    assert ("- the layout model's queries, the two layouts: do NOT agree or did not run (conda: no model: "
            "model.safetensors not there)") in text and "the three readers" not in text
    assert ("- msvcp140.dll (the framework's 14.40.33728.0; the package's own: none): no file linked by newer build "
            "tools") in text
    assert ("- vcruntime140.dll (the framework's 14.40.33728.0; the package's own: python/vcruntime140.dll "
            "14.51.36247.0): 2 files linked by newer build tools: python/python313.dll (14.44), "
            "torch/lib/libomp.dll (14.44)") in text
    assert ("  - a page translated with them moved away: 6 read, 6 translated of 6 bubbles in 41.5 s "
            "(exit code 0)") in text
    assert "libiomp5md.dll (LLVM, forwards to libomp.dll)" in text and "runtimes the run held: 1" in text
    assert "msvcp140.dll (this Windows: 14.44.35211.0)" in text and "the PyPI layout beside it: total 900.0 MB" in text
    assert "### torch from conda-forge against torch from PyPI (findings)" in text
    assert "NOT the same" in text and "  - sample_page.png: region 2: source_text" in text
    assert "| import torch | 1.2 (1.1 - 1.4) | 1.5 (1.4 - 1.6) |" in text
    assert "- MKL_CBWR=COMPATIBLE: conda: same as its first True" in text and "pypi: exit code 1" in text
    assert "- not run: MKL_ENABLE_INSTRUCTIONS" in text
    assert "- Cancel at 17.0 MB: stopped in 1.2 s, 1 files of 17.0 MB kept; the window said: Stopped." in text
    assert "begun anew 0; whole files written again 0 of 1" in text and "- pictures: setup-window.png" in text
    stuck = summary.setup_window({"failure": {"at": "the download finished: not within 9 s",
                                              "the_window_said": {"reason": "Stopped.", "lines": []}}})
    assert stuck == ["- stuck: the download finished: not within 9 s; the window said: reason: Stopped."]
    assert "No report" in summary.markdown(tmp_path / "missing")  # (a run that ended before the kit)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows' package identity")
def test_the_probe_says_this_process_has_no_package_identity():
    probe = _load("store_probe", HELPERS / "probe.py")
    assert probe.package_identity() == ""  # (a test run is no packaged process)


def test_the_probe_judges_a_python_isolated_only_when_all_of_it_is_the_package_s(tmp_path):
    probe = _load("store_probe", HELPERS / "probe.py")
    root = tmp_path / "package"
    python, app = root / "python", root / "app"
    seen = {"base_prefix": str(python), "site_imported": False,
            "flags": {"isolated": 1, "ignore_environment": 1, "no_user_site": 0, "no_site": 1, "safe_path": True},
            "path": [str(python / "DLLs"), str(python / "Lib"), str(app)],
            "origins": {"torch": str(python / "Lib" / "site-packages" / "torch" / "__init__.py"),
                        "numpy": str(python / "Lib" / "site-packages" / "numpy" / "__init__.py"),
                        "taslation": str(app / "taslation" / "__init__.py"), "sitecustomize": "", "usercustomize": ""}}
    assert probe.judge(seen, root) == []
    hostile = tmp_path / "hostile"
    bad = json.loads(json.dumps(seen))
    bad["path"].insert(0, str(hostile))
    bad["origins"]["torch"] = str(hostile / "torch.py")
    bad["origins"]["sitecustomize"] = str(hostile / "sitecustomize.py")
    bad["flags"]["isolated"] = 0
    bad["site_imported"] = True
    wrong = probe.judge(bad, root)
    assert len(wrong) == 5 and any(w.startswith("flag isolated") for w in wrong)
    gone = json.loads(json.dumps(seen))
    gone["origins"]["taslation"] = ""
    assert probe.judge(gone, root) == ["taslation not found"]
    ast.parse(probe.DESCRIBE)
    ast.parse(probe.TCL_LIBRARY)


def test_the_windows_a_step_waits_for_are_counted_as_a_list():
    # (PowerShell gives $null for a script block that finds none, which has no Count under strict mode)
    text = _helpers()
    assert "= & $tk" not in text and text.count("= @(& $tk)") == 2
    assert "& $tk" not in (ROOT / ".github" / "workflows" / "store-package.yml").read_text("utf-8")


def test_the_summary_names_a_step_that_stopped_before_its_checks():
    text = (ROOT / ".github" / "workflows" / "store-package.yml").read_text("utf-8")
    assert "STEPS: ${{ toJSON(steps) }}" in text and "Steps that did not end well" in text


# ------------------------------------------------------------------------------- the first-run window, driven
class FakeSetupRun:
    """A stand-in for the setup window's download (`package_setup.SetupRun`): the first OCR model's weights come as a
    ``.part`` file in the model's ``.part`` folder, beside a whole SHA256SUMS, piece by piece with progress lines. The
    first run stops at *pause* bytes and waits for Cancel (the parts stay); a later one goes on from the part (or,
    with *anew*, starts it again) up to *whole* bytes and then puts everything reading needs in place."""

    PIECE = 50_000

    def __init__(self, models: Path, monkeypatch, runs: list, language: str, ocr_agreed: bool, plamo_agreed: bool,
                 pause: int, whole: int, anew: bool):
        self.models, self.monkeypatch, self.language = models, monkeypatch, language
        self.ocr_agreed, self.plamo_agreed = ocr_agreed, plamo_agreed
        self.first = not runs
        self.pause, self.whole, self.anew = pause, whole, anew
        self.on_progress = lambda data: None
        self.last: dict = {}
        self.cancelled = False

    def command(self) -> list[str]:
        command = ["python", "-u", "setup_models.py", "--package-setup", self.language, "--progress", "--models-dir",
                   str(self.models)]
        return command + (["--agreed"] if self.ocr_agreed else []) + (["--plamo-agreed", "window"]
                                                                       if self.plamo_agreed else [])

    def cancel(self) -> None:
        self.cancelled = True

    def run(self):
        import time

        from fake_engine import install_model

        from taslation import package_setup
        from taslation import translator_install as tinstall
        from taslation.config import OCR_MODELS

        first = OCR_MODELS[0]
        folder = self.models / (first.dirname + ".part")
        folder.mkdir(parents=True, exist_ok=True)
        if not (folder / "SHA256SUMS").is_file():
            (folder / "SHA256SUMS").write_bytes(b"sums\n")
        part = folder / "model.safetensors.part"
        with open(part, "wb" if self.anew and not self.first else "ab") as f:
            while True:
                if self.cancelled:
                    return tinstall.Outcome("cancelled")
                size = part.stat().st_size
                if size >= (self.pause if self.first else self.whole):
                    if self.first:
                        time.sleep(0.005)  # (waits for Cancel)
                        continue
                    break
                f.write(b"\0" * self.PIECE)
                f.flush()
                self.last = {"phase": "download", "done": part.stat().st_size, "total": 2_500_000_000}
                self.on_progress(dict(self.last))
                time.sleep(0.005)
        part.replace(folder / "model.safetensors")
        for model in OCR_MODELS:
            place = folder if model is first else self.models / model.dirname
            place.mkdir(parents=True, exist_ok=True)
            for name in (*model.required, *model.notices):
                if not (place / name).is_file():
                    (place / name).write_bytes(b"x")
        folder.replace(self.models / first.dirname)
        fonts = package_setup.fonts_dir(self.models)
        fonts.mkdir(parents=True, exist_ok=True)
        for name, _size in package_setup.FONT_FILES:
            (fonts / name).write_bytes(b"font")
        install_model(self.monkeypatch, self.models)
        return tinstall.Outcome("done")


def _driven(tk_root, tmp_path, monkeypatch, anew=False, agreed=True):
    """The first-run window's drive (.github/store-package/setup-window.py) run off the screen: the setup window
    withdrawn, its download a `FakeSetupRun`, the screen never read; its facts, the checks by name, the runs made."""
    import tkinter as tk

    from taslation import translator_install as tinstall
    from taslation.ui.dialogs import package_setup as dlg

    drive = _load("store_setup_window", HELPERS / "setup-window.py")
    monkeypatch.setattr(drive, "CANCEL_AFTER", 300_000)
    monkeypatch.setattr(drive, "DURING_SHARE", 0.0)
    monkeypatch.setattr(drive, "LIMITS", {"shown": 10, "before_cancel": 20, "stopped": 20, "finished": 30})
    monkeypatch.setattr(tinstall, "free_gb", lambda folder: 100.0)
    monkeypatch.setattr(dlg, "work_area", lambda widget, x=None, y=None: (0, 0, 1366, 728))
    monkeypatch.setattr(dlg, "frame_extents", lambda *_a: (8, 31))
    for name in (drive.OCR_VARIABLE, drive.PLAMO_VARIABLE):
        monkeypatch.delenv(name, raising=False)
    if agreed:
        monkeypatch.setenv(drive.OCR_VARIABLE, drive.OCR_SENTENCE)
        monkeypatch.setenv(drive.PLAMO_VARIABLE, drive.PLAMO_SENTENCE)
    settings = Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models")
    runs: list = []

    def make_run(language, ocr_agreed=False, plamo_agreed=False, page_models=False):
        runs.append(FakeSetupRun(tmp_path / "models", monkeypatch, runs, language, ocr_agreed, plamo_agreed,
                                 pause=600_000, whole=1_200_000, anew=anew))
        return runs[-1]

    class OffScreen(drive.Drive):
        def prepare(self):
            pass  # (this test process keeps its DPI awareness and its environment)

        def load_settings(self):
            return settings

        def make_root(self):
            top = tk.Toplevel(tk_root)
            top.withdraw()
            return top

        def open_window(self, settings):
            return dlg.SetupDialog(self.root, settings, drive.LANGUAGE, show=False, make_run=make_run,
                                   opener=lambda url: None)

        def on_screen(self):
            return True

        def picture(self, name):
            return name  # (never the screen's pixels in a test)

        def rect(self):
            return (100, 50, 700, 650)

        @staticmethod
        def work_area():
            return (0, 0, 1366, 728)

        def where(self, widget):
            # (made-up places inside `rect` as the window lays itself out: a withdrawn window has none of its own;
            # only whether a tick is on the page that scrolls is the window's own)
            d = self.dialog
            places = {d: (108, 81, 692, 642), d.page.canvas: (122, 130, 678, 440), d.ocr_box: (122, 470, 610, 491),
                      d.plamo_box: (122, 495, 650, 531), d.go_btn: (470, 600, 580, 625)}
            return places.get(widget) if widget is not None else None

    run = OffScreen(tmp_path / "pictures")
    try:
        run.go()
    finally:
        run.close()
    return run.facts, {c["what"]: c for c in run.facts["checks"]}, runs


def test_the_drive_ticks_downloads_cancels_goes_on_from_the_parts_and_checks_the_end(hidden_root, tmp_path,
                                                                                      monkeypatch):
    facts, checks, runs = _driven(hidden_root, tmp_path, monkeypatch)
    assert "failure" not in facts
    assert len(runs) == 2 and runs[0].ocr_agreed and runs[0].plamo_agreed  # (the button, then Try again)
    assert not runs[1].plamo_agreed  # (recorded on the first press: not asked again)
    first = facts["window"]
    assert first["title"] == "Setting up TASlation" and first["button"] == "Agree and download"
    assert first["button_state"] == "disabled" and not first["ocr_tick"] and not first["plamo_tick"]
    from taslation.translate.models import PLAMO

    assert any("CC BY-NC-SA 4.0" in t for t in first["texts"]) and first["needs"]["model"] == PLAMO.id
    stopped = facts["stopped"]
    assert stopped["outcome"][0] == "cancelled" and stopped["button"] == "Try again" and stopped["part_bytes"] > 0
    assert "manga-ocr-charspot-small.part/model.safetensors.part" in stopped["parts"]
    assert facts["resumed"]["began_anew"] == {} and facts["resumed"]["looks"] > 0
    assert "manga-ocr-charspot-small.part/SHA256SUMS" in facts["resumed"]["kept_whole"]
    must_hold = [
        "the setup window is on the screen, titled 'Setting up TASlation'", "all of it on the screen's work area",
        "it offers the three OCR models, the lettering fonts and PLaMo for English",
        "it asks for both licences, the OCR models' and PLaMo's (with their addresses)",
        "no tick is ticked and the button waits",
        "both ticks show in the window with the button, not on the page that scrolls",
        "with both ticks the button can be pressed",
        "PLaMo's agreement is recorded as given in the window, on the button",
        "the download runs setup_models.py --package-setup with both agreements",
        "the button said Cancel while it downloaded, and Cancel stopped it",
        "the window says it stopped and that what came is kept", "it stays open with Try again",
        "what came stays on the disk (.part files and folders)", "the window counts it: less is left to download",
        "Try again went on from the parts: none began anew (their sizes every 2 ms)",
        "the files that were whole at the stop were not written again (where they went)",
        "the download finished and the window closed by itself (done)",
        "nothing translating into English needs is missing any more (package_setup.needs)",
        "no .part is left in the models folder", "the lettering fonts are there",
        "PLaMo's agreement stays recorded as given in the window, for these licence texts"]
    for what in must_hold:
        assert checks[what]["ok"] is True, (what, checks[what])
    # what a stand-in cannot be: the package's data folder, the checksums of the real files
    assert checks["the program's own settings name the package's data folder for the models"]["ok"] is False
    assert checks["every OCR model's file matches its checksum"]["ok"] is False
    assert checks["PLaMo's file has its pinned size and SHA-256"]["ok"] is False
    assert facts["pictures"] == {"before": "setup-window.png", "during": "setup-window-downloading.png"}
    assert first["places"]["plamo_box"] == [122, 495, 650, 531] and first["places"]["work_area"] == [0, 0, 1366, 728]


def test_the_drive_sees_a_tick_that_does_not_show_with_the_button():
    drive = _load("store_setup_window", HELPERS / "setup-window.py")
    good = {"window": (100, 80, 700, 640), "work_area": (0, 0, 1024, 720), "page": (114, 130, 686, 430),
            "ocr_box": (114, 470, 600, 491), "plamo_box": (114, 495, 640, 531), "go_btn": (480, 600, 590, 625)}
    neither = {"ocr_box": False, "plamo_box": False}
    assert drive.out_of_sight(good, neither) == []
    # the fault a picture from the runner showed: PLaMo's tick on the page, below the part of it that shows
    fold = dict(good, plamo_box=(114, 900, 640, 936))
    assert drive.out_of_sight(fold, {"ocr_box": False, "plamo_box": True}) == [
        "plamo_box at [114, 900, 640, 936] is not all inside the window [100, 80, 700, 640] and the work area "
        "[0, 0, 1024, 720]", "plamo_box is on the page that scrolls"]
    # over the part of the page that shows (not in it), and partly beyond the window
    assert drive.out_of_sight(dict(good, ocr_box=(114, 420, 600, 441)), neither) == [
        "ocr_box at [114, 420, 600, 441] is over the page that scrolls [114, 130, 686, 430]"]
    assert drive.out_of_sight(dict(good, ocr_box=(114, 470, 720, 491)), neither)[0].startswith(
        "ocr_box at [114, 470, 720, 491] is not all inside the window")
    # a window lower than the work area: what is beyond it does not show
    low = dict(good, window=(100, 80, 700, 760), plamo_box=(114, 700, 640, 736), go_btn=(480, 730, 590, 755))
    assert [w.split(" at ")[0] for w in drive.out_of_sight(low, neither)] == ["plamo_box", "go_btn"]
    assert drive.out_of_sight(dict(good, ocr_box=None), neither) == ["ocr_box does not show"]
    assert drive.out_of_sight(dict(good, go_btn=None), neither) == ["go_btn does not show"]
    assert drive.out_of_sight(dict(good, window=None), neither) == ["the window does not show"]
    assert drive.within((1, 1, 2, 2), (0, 0, 2, 2)) and not drive.within((1, 1, 3, 2), (0, 0, 2, 2))
    assert drive.overlaps((0, 0, 2, 2), (1, 1, 3, 3)) and not drive.overlaps((0, 0, 2, 2), (2, 0, 4, 2))


def test_the_drive_fails_ticks_that_are_on_the_page_that_scrolls(hidden_root, tmp_path, monkeypatch):
    from taslation.ui.dialogs import fitting

    real = fitting.ScrolledPage.holds

    def holds(page, widget):  # (PLaMo's tick taken for part of the page, as it was before it left it)
        return real(page, widget) or (widget is not None
                                      and widget is getattr(page.winfo_toplevel(), "plamo_box", None))

    monkeypatch.setattr(fitting.ScrolledPage, "holds", holds)
    facts, checks, runs = _driven(hidden_root, tmp_path, monkeypatch, agreed=False)
    check = checks["both ticks show in the window with the button, not on the page that scrolls"]
    assert check["ok"] is False and check["detail"] == "plamo_box is on the page that scrolls", check
    assert runs == [] and facts["window"]["ocr_asked"] and facts["window"]["plamo_asked"]


def test_the_drive_names_a_part_that_began_anew(hidden_root, tmp_path, monkeypatch):
    facts, checks, _runs = _driven(hidden_root, tmp_path, monkeypatch, anew=True)
    check = checks["Try again went on from the parts: none began anew (their sizes every 2 ms)"]
    assert check["ok"] is False and "model.safetensors.part" in check["detail"]
    assert facts["resumed"]["began_anew"]


def test_without_both_sentences_the_drive_ticks_nothing_and_downloads_nothing(hidden_root, tmp_path, monkeypatch):
    facts, checks, runs = _driven(hidden_root, tmp_path, monkeypatch, agreed=False)
    assert runs == [] and "stopped" not in facts and facts["agreed"] == {"ocr": False, "plamo": False}
    assert checks["no tick is ticked and the button waits"]["ok"] is True
    assert checks["the OCR models' licence is agreed through TASLATION_AGREE_OCR_LICENCE (install.ps1's sentence)"][
        "ok"] is False
    assert not (tmp_path / "models").exists() or not any((tmp_path / "models").rglob("*.part"))


def test_the_drive_s_sentences_are_install_ps1_s_and_its_ticks_wait_for_them():
    install = (ROOT / "install.ps1").read_text("ascii")
    module = _load("store_setup_window", HELPERS / "setup-window.py")
    for name, value in (("OcrConsent", module.OCR_SENTENCE), ("PlamoConsent", module.PLAMO_SENTENCE)):
        assert re.search(rf"^\${name}Text = '([^']+)'", install, re.M).group(1) == value, name
    assert re.search(r"^\$OcrConsentVar = '([^']+)'", install, re.M).group(1) == module.OCR_VARIABLE
    assert re.search(r"^\$PlamoConsentVar = '([^']+)'", install, re.M).group(1) == module.PLAMO_VARIABLE
    drive = (HELPERS / "setup-window.py").read_text("utf-8")
    # the boxes are ticked after the two sentences are compared, and nowhere else
    assert drive.count(".invoke()") == 4  # (the two boxes in one loop, the button twice, Cancel once)
    assert drive.index("os.environ.get(OCR_VARIABLE) == OCR_SENTENCE") < drive.index("box.invoke()")
    assert "if not (agreed[\"ocr\"] and agreed[\"plamo\"]):" in drive


def test_the_drive_knows_a_part_and_where_a_whole_file_of_a_part_folder_goes():
    drive = _load("store_setup_window", HELPERS / "setup-window.py")
    assert drive.in_part("m.part/model.safetensors.part") and drive.in_part("m.part/SHA256SUMS")
    assert drive.in_part("fonts/NotoSans.ttf.part") and not drive.in_part("fonts/NotoSans.ttf")
    assert drive.final_place("m.part/SHA256SUMS") == "m/SHA256SUMS"
    assert drive.final_place("translators/plamo/x.gguf") == "translators/plamo/x.gguf"
    assert drive.plain("a\n  b ") == "a b"


@pytest.mark.skipif(sys.platform != "win32", reason=(
    "the probe starts the package's python.exe at its Python's prefix, a layout of Windows' Python alone (an "
    "installed package, MSIX, is Windows' alone; elsewhere a Python is bin/python3)"))
def test_the_probe_s_models_folder_is_written_read_by_a_python_it_starts_and_read_back(tmp_path, monkeypatch):
    probe = _load("store_probe", HELPERS / "probe.py")
    models = tmp_path / "data" / "models"
    monkeypatch.setenv("TASLATION_MODELS_DIR", str(models))  # (the child's program names the same folder)
    monkeypatch.setenv("PYTHONPATH", str(ROOT))  # (its python.exe, the base one here, finds this checkout's taslation)
    seen = probe.models_folder(models)
    assert seen["same_in_child"] and seen["read_back"], seen
    mine, theirs = Path(seen["written"]), Path(seen["child_written"])
    assert mine.parent == models == theirs.parent and mine.name.startswith("store-probe-")
    assert theirs.read_text("utf-8").startswith("written by the python.exe")
    ast.parse(probe.CHILD_MODELS.replace("NAME", "'x'"))


@pytest.mark.skipif(sys.platform != "win32", reason="Windows' process command line")
def test_the_translation_s_watch_reads_the_model_a_process_was_given(tmp_path):
    helper = _load("store_translate", HELPERS / "translate-in-package.py")
    model = tmp_path / "a folder" / "model.gguf"
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)", "-m", str(model), "--port", "1"],
                             stdin=subprocess.DEVNULL)
    try:
        arguments = helper.command_line(child.pid)
        assert arguments[-4:] == ["-m", str(model), "--port", "1"], arguments
        assert helper.model_given(arguments) == str(model)
    finally:
        child.kill()
        child.wait()
    assert helper.model_given(["llama-server.exe", "--port", "1"]) == "" and helper.command_line(0) == []


# ------------------------------------------------------------------------------------------------- the engine's ZIP
@pytestmark_workflow
def test_the_engine_step_gets_the_pin_s_zip_before_the_build_and_both_builds_take_it():
    names = [s.get("id") for s in _steps()]
    assert names.index("engine") < names.index("build")
    engine = _step("engine")
    assert engine["env"] == {"GH_TOKEN": "${{ github.token }}"}
    assert "python -u tools/msix_engine.py fetch --dest C:\\msix-engine --repo $env:GITHUB_REPOSITORY" in engine["run"]
    assert "Complete-Step $step" in engine["run"] and "if" not in engine  # (a failure stops the job: no build after)
    for step_id in ("build", "build_pypi"):
        assert "--engine-zip $engine[0].FullName" in _step(step_id)["run"], step_id
    build_run = _step("build")["run"]
    assert "the engine is llama.cpp''s Vulkan build with TASlation''s ggml-vulkan.dll" in build_run


@pytestmark_workflow
def test_the_identity_is_partner_center_s_from_the_repository_s_variables_all_four_or_none():
    build_step = _step("build")
    assert build_step["env"]["STORE_IDENTITY_NAME"] == "${{ vars.STORE_IDENTITY_NAME }}"
    for key in ("STORE_PUBLISHER", "STORE_PUBLISHER_DISPLAY_NAME", "STORE_DISPLAY_NAME"):
        assert build_step["env"][key] == "${{ vars.%s }}" % key
    run = build_step["run"]
    assert "$file = Join-Path $env:RUNNER_TEMP 'store-identity.json'" in run  # (outside the checkout)
    assert "$identity = @('--identity', $file)" in run and "@lean --engine-zip $engine[0].FullName @identity" in run
    assert '"identity=partner-center" >> $env:GITHUB_OUTPUT' in run and '"identity=placeholder" >> $env:GITHUB_OUTPUT' in run
    assert "($given.Count -eq 0)" in run  # (some of them: the step fails)


@pytest.fixture
def engine_tool(build, tests_pin):
    module = _load("msix_engine", ROOT / "tools" / "msix_engine.py")
    module.bm = build  # (the tests' pin: `tests_pin`)
    return module


class _Answer:
    def __init__(self, data: bytes):
        self.data, self.at = data, 0

    def read(self, n: int) -> bytes:
        chunk = self.data[self.at:self.at + n]
        self.at += len(chunk)
        return chunk

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_the_engine_tool_takes_the_zip_from_the_pin_s_address_when_it_is_the_pin_s(engine_tool, tests_pin, tmp_path):
    asked = []

    def opener(request, timeout):
        asked.append(request.full_url)
        return _Answer(TEST_ZIP)

    path, said = engine_tool.fetch(tmp_path / "out", "", tests_pin, opener=opener)
    entry = json.loads(filled_pin())["gpu_builds"]["vulkan"]
    assert asked == [entry["url"]] and path.name == entry["file"] and path.read_bytes() == TEST_ZIP
    assert said.startswith("the pin's address")
    with pytest.raises(engine_tool.EngineError, match="was not found"):  # another file there, and no repository
        engine_tool.fetch(tmp_path / "out2", "", tests_pin, opener=lambda r, timeout: _Answer(TEST_ZIP + b"!"))
    assert not list((tmp_path / "out2").iterdir())


def test_the_engine_tool_takes_an_artifact_only_where_its_zip_is_the_pin_s(engine_tool, tests_pin, tmp_path):
    """Before the release is published (the address answers 404): engine-vulkan.yml's successful runs, newest first,
    each artifact named as the ZIP downloaded and taken only when its ZIP is the pin's byte for byte."""
    import urllib.error

    entry = json.loads(filled_pin())["gpu_builds"]["vulkan"]
    name = entry["file"].removesuffix(".zip")
    runs = {"workflow_runs": [{"id": 3, "head_branch": "ci/vk-3", "head_sha": "c" * 40},
                              {"id": 2, "head_branch": "ci/vk-2", "head_sha": "b" * 40},
                              {"id": 1, "head_branch": "ci/vk-1", "head_sha": "a" * 40}]}
    artifacts = {3: [{"name": name, "expired": False}], 2: [{"name": "other", "expired": False}],
                 1: [{"name": name, "expired": False}]}
    zips = {3: TEST_ZIP + b"rebuilt", 1: TEST_ZIP}
    calls = []

    def gh(args):
        calls.append(args)
        if args[0] == "api" and "/workflows/engine-vulkan.yml/runs?status=success" in args[1]:
            return json.dumps(runs)
        if args[0] == "api" and "/artifacts" in args[1]:
            run = int(args[1].split("/runs/")[1].split("/")[0])
            return json.dumps({"artifacts": artifacts[run]})
        if args[:2] == ["run", "download"]:
            run, folder = int(args[2]), Path(args[args.index("--dir") + 1])
            assert args[args.index("--name") + 1] == name and args[args.index("--repo") + 1] == "o/r"
            (folder / entry["file"]).write_bytes(zips[run])
            (folder / "BUILD-INFO.txt").write_text("x", "utf-8")
            return ""
        raise AssertionError(args)

    def refused(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 404, "Not Found", {}, None)

    path, said = engine_tool.fetch(tmp_path / "out", "o/r", tests_pin, opener=refused, gh=gh)
    assert path.read_bytes() == TEST_ZIP and "run 1 (branch ci/vk-1, commit aaaaaaaa)" in said
    assert [c[2] for c in calls if c[:2] == ["run", "download"]] == ["3", "1"]  # (run 2 has no such artifact)
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == [entry["file"]]
    zips[1] = b"neither"
    with pytest.raises(engine_tool.EngineError, match="SHA-256|bytes, the pin names"):
        engine_tool.fetch(tmp_path / "out3", "o/r", tests_pin, opener=refused, gh=gh)


def test_the_engine_tool_refuses_a_pin_with_placeholders_before_any_download(engine_tool, tmp_path):
    checkout = json.loads(filled_pin())
    checkout["gpu_builds"]["vulkan"]["placeholder"] = "PLACEHOLDER: not yet"
    pin = tmp_path / "engine-pin.json"
    pin.write_text(json.dumps(checkout), "utf-8")

    def never(*a, **k):
        raise AssertionError("nothing is asked of the network")

    with pytest.raises(engine_tool.EngineError, match="PLACEHOLDERS"):
        engine_tool.fetch(tmp_path / "out", "o/r", pin, opener=never, gh=never)
    outputs = tmp_path / "github-output.txt"
    os.environ["GITHUB_OUTPUT"] = str(outputs)
    try:
        engine_tool.fetch = lambda dest, repo: (_ for _ in ()).throw(engine_tool.EngineError("PLACEHOLDERS, said"))
        assert engine_tool.main(["fetch", "--dest", str(tmp_path / "out"), "--repo", "o/r"]) == 1
    finally:
        del os.environ["GITHUB_OUTPUT"]
    assert outputs.read_text("utf-8").splitlines() == ["zip=", "route=", "said=PLACEHOLDERS, said"]


@pytestmark_workflow
def test_the_models_helpers_are_asked_in_the_package_on_the_processor():
    step = _step("helpers")
    assert step["env"] == {"TASLATION_OCR_GGML": "cpu"}  # (never a GPU, nor a look for one)
    assert "steps.models.outcome == 'success'" in step["if"] and "steps.page_models.outcome == 'success'" in step["if"]
    assert "& $AliasPath -u .github/store-package/probe.py helpers" in step["run"]
    assert "@('charspot', 'nar', 'cpt', 'layout', 'lama', 'lama''s checkpoint')" in step["run"]
    probe = (HELPERS / "probe.py").read_text("utf-8")
    assert "client.device(settings)" in probe and "client.close_all()" in probe
