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
    # (a name of a person nowhere: the placeholder names only)
    assert not re.search(r"tamachi|@|O=|L=|S=|C=", text)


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


def _layout(build, folder: Path) -> Path:
    for rel in ("app/engine/llama-server.exe", "app/engine/ggml-vulkan.dll", "app/taslation/__main__.py",
                "app/setup_models.py", "app/engine-pin.json", "app/docs/PACKAGE_LICENSES.txt", "python/pythonw.exe",
                "python/python.exe", "python/python313.dll", "python/DLLs/_tkinter.pyd",
                "python/Lib/site-packages/distutils-precedence.pth", *(f"Assets/{name}" for name in build.LOGOS)):
        (folder / rel).parent.mkdir(parents=True, exist_ok=True)
        (folder / rel).write_bytes(b"x")
    (folder / "app" / packaged.MARKER).write_text(build.MARKER_TEXT, "utf-8")
    (folder / "python" / build.pth_name(folder / "python")).write_text("\n".join(build.PTH_LINES) + "\n", "utf-8")
    (folder / "AppxManifest.xml").write_text(build.manifest("1.2.3"), "utf-8")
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
    parts = sum(v for k, v in sizes.items() if k not in ("total", "of which torch"))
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
    for component, (stated, _name, url) in build.FALLBACK_LICENCES.items():
        assert url.startswith("https://raw.githubusercontent.com/") and url.endswith("/LICENSE")
        assert build.fallback_text(component, stated[0])[0] == url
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
    text, facts = build.package_licences(layout, "b12894")
    assert facts["components"] == 1 + 5 + 1  # (Python, the five, llama.cpp)
    for line in ("- Python ", "- numpy 2.5.5: BSD-3-Clause AND 0BSD", "- tokenizers 0.23.3: Apache Software License",
                 "- manga 1.0: Apache License", "- llama.cpp (the translation program, app\\engine) b12894: MIT"):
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
def test_it_keeps_the_check_folder_and_never_the_packages():
    uploads = [s for s in _steps() if s.get("uses", "").startswith("actions/upload-artifact@")]
    assert len(uploads) == 1 and uploads[0]["if"] == "always()"
    assert uploads[0]["with"]["path"] == "${{ runner.temp }}/store-package/"
    text = WORKFLOW.read_text("utf-8")
    assert "download-artifact" not in text
    assert "$CheckDir = Join-Path $env:RUNNER_TEMP 'store-package'" in _helpers()
    assert "$BuildDir = Join-Path $env:RUNNER_TEMP 'store-build'" in _helpers()  # (the packages: another folder)
    for step in _steps():
        run = step.get("run", "")
        # nothing of the packages is copied into the check folder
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
    first_download = run.index("$setup --agreed")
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
def test_each_fact_has_a_step_of_its_own_and_the_kit_runs_on_the_store_form():
    ids = [s.get("id") for s in _steps() if s.get("id")]
    assert ids == ["build", "sign", "install", "probe", "isolation", "models", "translate", "gui", "standin", "hooks",
                   "remove_trial", "install_store", "store_gui", "appcert", "remove"]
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
    assert '"MODELS_INSIDE=$($seen[\'models_dir\'])" >> $env:GITHUB_ENV' in _step("probe")["run"]
    assert "models_dir_outside_package" in _step("probe")["run"]
    assert "$models = Resolve-PackagePath $env:MODELS_INSIDE" in _step("models")["run"]
    assert "'--models', $env:MODELS_INSIDE" in _step("standin")["run"]
    assert "function Resolve-PackagePath" in _helpers() and "LocalCache\\Local" in _helpers()
    probe = (HELPERS / "probe.py").read_text("utf-8")
    assert 'and inside and facts["models_dir_outside_package"]' in probe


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
    assert named == {"helpers.ps1", "probe.py", "translate-in-package.py", "summary.py"}
    for name in named:
        assert (HELPERS / name).is_file(), name
    for path in (WORKFLOW, TOOL, *(p for p in HELPERS.iterdir() if p.is_file()),
                 *(p for p in (ROOT / "tools" / "msix-licences").iterdir() if p.is_file())):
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
    (tmp_path / "facts.json").write_text(json.dumps({"build": build}), "utf-8")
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
