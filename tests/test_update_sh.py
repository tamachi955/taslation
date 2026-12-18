"""update.sh and update.py, TASlation's update on Linux and macOS (EXPERIMENTAL): update.ps1's steps and guarantees
on a made-up installed folder - a ZIP the test makes, unpacked as data and refused where an entry would land outside
its folder, be a link or unpack too large; the copy checked (install.sh, pyproject.toml naming taslation, the package)
and of the version GitHub announced; the files it replaces kept in .previous with update.ps1's note; the person's
files (taslation.toml, .venv, TASlation.app) never copied; --back putting it all back, the translation program
included; a dry run changing nothing. update.py is copied into each made-up folder and loaded from there (its ROOT is
its own folder); install.sh is never run here (a stand-in counts the run), nothing asks GitHub, nothing reaches the
network. On a POSIX system with bash, update.sh itself is run without program files and with a stand-in Python."""

from __future__ import annotations

import importlib.util
import io
import itertools
import os
import shutil
import stat
import subprocess
import sys
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

import pytest
from conftest import POSIX_BASH

ROOT = Path(__file__).resolve().parent.parent
_COUNT = itertools.count()


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    return path


def _copy_files(version: str, extra: dict[str, str] | None = None) -> dict[str, str]:
    files = {
        "install.sh": "#!/bin/bash\necho install\n",
        "pyproject.toml": f'[project]\nname = "taslation"\nversion = "{version}"\n',
        "taslation/__init__.py": f'__version__ = "{version}"\n',
        "taslation/reading.py": f"# reading of {version}\n",
        "README.md": f"TASlation {version}\n",
    }
    files.update(extra or {})
    return files


def _installed(tmp_path: Path, version: str = "2.5.6") -> Path:
    folder = tmp_path / "TASlation"
    for rel, text in _copy_files(version, {"taslation/gone_later.py": "# only in the old one\n"}).items():
        _write(folder / rel, text)
    _write(folder / "taslation.toml", 'target_language = "French"\n')
    _write(folder / ".venv" / "bin" / "python", "stand-in\n")
    _write(folder / "TASlation.app" / "Contents" / "Info.plist", "the person's bundle\n")
    _write(folder / "engine" / "engine-installed.json", '{"engine": "old"}\n')
    shutil.copy(ROOT / "update.py", folder / "update.py")
    return folder


def _zip(path: Path, files: dict[str, str], prefix: str = "taslation-2.5.7/", executable=("install.sh",)) -> Path:
    with zipfile.ZipFile(path, "w") as z:
        for rel, text in files.items():
            info = zipfile.ZipInfo(prefix + rel, date_time=(2026, 12, 9, 12, 0, 0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | (0o755 if rel in executable else 0o644)) << 16
            z.writestr(info, text)
    return path


def _new_zip(tmp_path: Path, version: str = "2.5.7") -> Path:
    files = _copy_files(version, {"taslation/added.py": "# new in the new one\n",
                                  "taslation.toml": "# the repository's own: never copied\n",
                                  "TASlation.app/Contents/Info.plist": "not the person's\n"})
    return _zip(tmp_path / f"taslation-{version}.zip", files, prefix=f"taslation-{version}/")


class Loaded:
    """update.py loaded from *folder*, with install.sh and the process list stood in for."""

    def __init__(self, folder: Path, install_code: int = 0):
        spec = importlib.util.spec_from_file_location(f"update_under_test_{next(_COUNT)}", folder / "update.py")
        self.module = importlib.util.module_from_spec(spec)
        was = sys.dont_write_bytecode
        sys.dont_write_bytecode = True  # (as update.sh runs it, -B: no __pycache__ of the test's beside the program)
        try:
            spec.loader.exec_module(self.module)
        finally:
            sys.dont_write_bytecode = was
        assert self.module.ROOT == folder.resolve()
        self.installs = 0
        self.install_code = install_code
        self.module.running = lambda root=None: []
        self.module.run_install = self._install

    def _install(self) -> int:
        self.installs += 1
        return self.install_code

    def run(self, *argv: str) -> tuple[int, str]:
        out = io.StringIO()
        with redirect_stdout(out):
            code = self.module.main(list(argv))
        return code, out.getvalue()


# ---------------------------------------------------------------- the ZIP as data
@pytest.mark.parametrize("name, said", [
    ("../outside.txt", "outside its folder"),
    ("/etc/outside.txt", "outside its folder"),
    ("taslation-2.5.7/../../x", "outside its folder"),
    ("taslation-2.5.7\\..\\x", "outside its folder"),
    ("C:/x.txt", "outside its folder"),
    ("taslation-2.5.7//x", "outside its folder"),
])
def test_an_entry_outside_the_folder_stops_before_anything_is_written(tmp_path, name, said):
    folder = _installed(tmp_path)
    mod = Loaded(folder).module
    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(bad, "w") as z:
        z.writestr("taslation-2.5.7/install.sh", "#!/bin/bash\n")
        z.writestr(zipfile.ZipInfo(name), "x")
    target = tmp_path / "unpacked"
    target.mkdir()
    with pytest.raises(mod.Stop, match=said):
        mod.unpack(bad, target)
    assert not list(target.iterdir()) and not (tmp_path / "outside.txt").exists()


def test_a_link_or_a_special_file_in_the_zip_stops_it(tmp_path):
    mod = Loaded(_installed(tmp_path)).module
    for kind in (stat.S_IFLNK, stat.S_IFIFO, stat.S_IFCHR):
        bad = tmp_path / f"link-{kind}.zip"
        with zipfile.ZipFile(bad, "w") as z:
            info = zipfile.ZipInfo("taslation-2.5.7/link")
            info.create_system = 3
            info.external_attr = (kind | 0o777) << 16
            z.writestr(info, "/etc/passwd")
        target = tmp_path / f"unpacked-{kind}"
        target.mkdir()
        with pytest.raises(mod.Stop, match="a link or a special file"):
            mod.unpack(bad, target)
        assert not list(target.iterdir())


def test_a_zip_that_unpacks_too_large_or_is_broken_stops_it(tmp_path):
    mod = Loaded(_installed(tmp_path)).module
    big = _zip(tmp_path / "big.zip", {"a.txt": "x" * 4000, "b.txt": "y" * 4000})
    target = tmp_path / "unpacked"
    target.mkdir()
    with pytest.raises(mod.Stop, match="more than a copy"):
        mod.unpack(big, target, cap=6000)
    assert not list(target.iterdir())
    broken = _write(tmp_path / "broken.zip", "PK this is no ZIP")
    with pytest.raises(mod.Stop, match="could not be unpacked"):
        mod.unpack(broken, target)


def test_unpacked_files_keep_only_the_zip_s_executable_bit(tmp_path):
    mod = Loaded(_installed(tmp_path)).module
    made = _zip(tmp_path / "ok.zip", {"install.sh": "#!/bin/bash\n", "README.md": "r\n"})
    target = tmp_path / "unpacked"
    target.mkdir()
    mod.unpack(made, target)
    assert (target / "taslation-2.5.7" / "install.sh").read_text("utf-8") == "#!/bin/bash\n"
    if os.name == "posix":
        assert (target / "taslation-2.5.7" / "install.sh").stat().st_mode & 0o777 == 0o755
        assert (target / "taslation-2.5.7" / "README.md").stat().st_mode & 0o777 == 0o644


# ---------------------------------------------------------------- the update and the way back
def test_an_update_from_a_zip_keeps_the_old_files_and_the_person_s_and_runs_install_sh(tmp_path):
    folder = _installed(tmp_path)
    loaded = Loaded(folder)
    code, said = loaded.run("--from", str(_new_zip(tmp_path)), "--yes")
    assert code == 0, said
    assert loaded.installs == 1
    assert (folder / "taslation" / "reading.py").read_text("utf-8") == "# reading of 2.5.7\n"
    assert (folder / "taslation" / "added.py").is_file() and not (folder / "taslation" / "gone_later.py").exists()
    assert (folder / "taslation.toml").read_text("utf-8") == 'target_language = "French"\n'
    assert (folder / "TASlation.app" / "Contents" / "Info.plist").read_text("utf-8") == "the person's bundle\n"
    assert (folder / ".venv" / "bin" / "python").read_text("utf-8") == "stand-in\n"
    note = (folder / ".previous" / "previous-version.txt").read_text("utf-8").splitlines()
    assert note[0].startswith("TASlation 2.5.6, files dated ") and note[0].endswith(" before the update to 2.5.7.")
    assert note[1] == "./update.sh --back puts these files back and deletes the files that update added."
    assert note[2] == "version: 2.5.6" and note[3].startswith("kept: ") and note[4] == "to: 2.5.7"
    assert note[5:] == ["added: taslation/added.py"]
    kept = folder / ".previous" / "files"
    assert (kept / "taslation" / "reading.py").read_text("utf-8") == "# reading of 2.5.6\n"
    assert (kept / "taslation" / "gone_later.py").is_file() and not (kept / "taslation.toml").exists()
    assert not list(tmp_path.glob("**/*.update-new"))

    # the way back: the old files, the added one deleted, the translation program .previous/engine kept
    _write(folder / ".previous" / "engine" / "engine-installed.json", '{"engine": "kept"}\n')
    _write(folder / "engine" / "engine-installed.json", '{"engine": "new"}\n')
    code, said = Loaded(folder).run("--back", "--yes")
    assert code == 0, said
    assert (folder / "taslation" / "reading.py").read_text("utf-8") == "# reading of 2.5.6\n"
    assert (folder / "taslation" / "gone_later.py").is_file() and not (folder / "taslation" / "added.py").exists()
    assert (folder / "pyproject.toml").read_text("utf-8") == _copy_files("2.5.6")["pyproject.toml"]
    assert (folder / "engine" / "engine-installed.json").read_text("utf-8") == '{"engine": "kept"}\n'
    assert not (folder / ".previous").exists() and not (folder / ".engine-old").exists()
    assert (folder / "taslation.toml").read_text("utf-8") == 'target_language = "French"\n'
    assert "TASlation is back at 2.5.6." in said


def test_a_failed_install_sh_says_the_way_back(tmp_path):
    folder = _installed(tmp_path)
    loaded = Loaded(folder, install_code=7)
    code, said = loaded.run("--from", str(_new_zip(tmp_path)), "--yes")
    assert code == 7 and loaded.installs == 1
    assert "./update.sh --back" in said and "To go back to TASlation 2.5.6" in said


def test_a_dry_run_changes_nothing(tmp_path):
    folder = _installed(tmp_path)
    before = {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()}
    loaded = Loaded(folder)
    code, said = loaded.run("--from", str(_new_zip(tmp_path)), "--dry-run")
    assert code == 0 and "Dry run finished; nothing was changed." in said and loaded.installs == 0
    assert "dry run, would: copy taslation/added.py" in said and "dry run, would: delete taslation/gone_later.py" in said
    assert {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()} == before
    code, said = loaded.run("--download", "--dry-run")
    assert code == 0 and "check_update.py check" in said and "nothing was changed" in said


def test_update_py_run_as_a_program_leaves_nothing_beside_it(tmp_path):
    """(as update.sh runs it, but without its -B: Python caches the modules a program imports, never the program
    itself - update.py imports the standard library alone) A dry run in a process of its own changes nothing in the
    folder, a __pycache__ included."""
    folder = _installed(tmp_path)
    before = {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()}
    env = {k: v for k, v in os.environ.items() if k != "PYTHONDONTWRITEBYTECODE"}
    done = subprocess.run([sys.executable, "-I", str(folder / "update.py"), "--from", str(_new_zip(tmp_path)),
                           "--dry-run"], capture_output=True, text=True, timeout=120, env=env, cwd=str(folder),
                          stdin=subprocess.DEVNULL)
    assert done.returncode == 0 and "Dry run finished; nothing was changed." in done.stdout, done.stdout + done.stderr
    assert {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()} == before


@pytest.mark.parametrize("files, said", [
    ({"README.md": "x\n"}, "holds no TASlation"),
    ({**_copy_files("2.5.7"), "pyproject.toml": '[project]\nname = "other"\nversion = "2.5.7"\n'},
     "holds no TASlation"),
])
def test_a_zip_without_a_whole_copy_changes_nothing(tmp_path, files, said):
    folder = _installed(tmp_path)
    loaded = Loaded(folder)
    code, out = loaded.run("--from", str(_zip(tmp_path / "x.zip", files)), "--yes")
    assert code == 1 and said in out and out.rstrip().endswith("Nothing was changed.") and loaded.installs == 0
    assert (folder / "taslation" / "reading.py").read_text("utf-8") == "# reading of 2.5.6\n"
    assert not (folder / ".previous").exists()


def test_the_version_github_announced_must_be_the_zip_s(tmp_path):
    """From GitHub (check_update.py stood in for): a ZIP whose version is not the announced one changes nothing."""
    folder = _installed(tmp_path)
    loaded = Loaded(folder)
    mod = loaded.module
    mod.venv_python_runs = lambda: True
    _write(folder / "check_update.py", "# stand-in\n")
    mod.download = lambda version, where: shutil.copy(_new_zip(tmp_path, "2.5.8"), where / f"taslation-{version}.zip")
    mod.download = (lambda f: (lambda version, where: Path(f(version, where))))(mod.download)
    code, said = loaded.run("--download", "--version", "2.5.9", "--yes")
    assert code == 1 and "holds version 2.5.8, not 2.5.9 as GitHub said" in said and loaded.installs == 0
    assert (folder / "taslation" / "reading.py").read_text("utf-8") == "# reading of 2.5.6\n"


def test_a_clone_a_running_taslation_and_mixed_options_are_refused(tmp_path):
    folder = _installed(tmp_path)
    (folder / ".git").mkdir()
    loaded = Loaded(folder)
    code, said = loaded.run("--download", "--yes")
    assert code == 1 and "git clone" in said
    code, said = loaded.run("--back", "--yes")
    assert code == 1 and "git clone" in said
    shutil.rmtree(folder / ".git")
    loaded.module.running = lambda root=None: [(4242, "python3")]
    code, said = loaded.run("--from", str(_new_zip(tmp_path)), "--yes")
    assert code == 1 and "TASlation is running from this folder: python3 (pid 4242)" in said
    assert loaded.installs == 0
    loaded.module.running = lambda root=None: []
    assert loaded.run("--from", "x.zip", "--back")[0] == 1
    assert "--version goes with --download" in loaded.run("--version", "2.5.7")[1]
    assert "X.Y.Z" in loaded.run("--download", "--version", "2.5")[1]
    code, said = loaded.run("--back", "--yes")
    assert code == 1 and "nothing to go back to" in said


def test_the_window_s_options_wait_and_start_again_and_the_update_s_variables_are_not_passed_on(tmp_path,
                                                                                               monkeypatch):
    folder = _installed(tmp_path)
    loaded = Loaded(folder)
    started = []
    loaded.module.start_again = lambda how, dry_run: started.append(how) or True
    monkeypatch.setattr(loaded.module, "alive", lambda pid: False)
    code, said = loaded.run("--from", str(_new_zip(tmp_path)), "--yes", "--wait-for", "999999", "--confirmed",
                            "--restart", "desktop")
    assert code == 0 and started == ["desktop"], said
    assert loaded.module.parser().parse_args(["--restart"]).restart == ""
    assert set(loaded.module.RESTART_WAYS) == {"desktop", "app", "terminal"}
    assert loaded.module.UPDATE_VARIABLES == ("TASLATION_UPDATING", "TASLATION_UPDATE_PAUSE")


def test_the_kept_names_are_update_ps1_s_and_the_bundle():
    """update.py never copies over what update.ps1 never copies over, nor TASlation.app (made by install.sh here)."""
    text = (ROOT / "update.ps1").read_text("utf-8-sig")
    start = text.index("$KeptNames")
    listed = text[start:text.index(")", start)]
    spec = importlib.util.spec_from_file_location("update_names", ROOT / "update.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for name in mod.KEPT_NAMES:
        assert name == "TASlation.app" or f"'{name}'" in listed or f'"{name}"' in listed, name
    assert "TASlation.app" in mod.KEPT_NAMES


def test_update_py_runs_only_the_standard_library_and_check_update_py():
    """Run with -I by the program files' Python before the new version's packages are installed: the standard library
    alone; the network only through check_update.py (no urllib, no socket of its own)."""
    import ast

    tree = ast.parse((ROOT / "update.py").read_text("utf-8"))
    imported = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import)
                for alias in node.names}
    imported |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
                 and node.module and node.level == 0}
    assert imported <= set(sys.stdlib_module_names) | {"__future__"}
    assert not imported & {"urllib", "http", "socket", "ssl", "requests"}


# ---------------------------------------------------------------- update.sh
@POSIX_BASH
def test_update_sh_without_program_files_says_install_sh_in_two_lines(tmp_path):
    folder = tmp_path / "TASlation folder"
    folder.mkdir()
    shutil.copy(ROOT / "update.sh", folder / "update.sh")
    done = subprocess.run(["bash", str(folder / "update.sh"), "--dry-run"], capture_output=True, text=True,
                          timeout=60, env={"PATH": os.environ.get("PATH", "/usr/bin:/bin")})
    assert done.returncode == 1 and done.stdout == ""
    lines = done.stderr.splitlines()
    assert len(lines) == 2 and "install.sh" in lines[1]


@POSIX_BASH
@pytest.mark.parametrize("arm64", [False, True])
def test_update_sh_stops_on_an_intel_mac_before_anything_else(tmp_path, arm64):
    """On a Mac with an Intel processor (``hw.optional.arm64`` not 1: stand-ins of ``uname`` and ``sysctl``) update.sh
    says in one line that Intel Macs are no longer supported and stops, update.py never run, nothing downloaded; on
    Apple silicon (also in a terminal under Rosetta 2, where the hardware still says 1) it goes on."""
    folder = tmp_path / "TASlation folder"
    (folder / ".venv" / "bin").mkdir(parents=True)
    shutil.copy(ROOT / "update.sh", folder / "update.sh")
    _write(folder / "update.py", "# stand-in\n")
    python = _write(folder / ".venv" / "bin" / "python",
                    '#!/bin/sh\nif [ "$1" = -c ]; then exit 0; fi\necho update.py ran\n')
    python.chmod(0o755)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    _write(bin_dir / "uname", '#!/bin/sh\ncase "$1" in -m) echo x86_64 ;; *) echo Darwin ;; esac\n').chmod(0o755)
    _write(bin_dir / "sysctl", "#!/bin/sh\n" + ("echo 1" if arm64 else "exit 1") + "\n").chmod(0o755)
    done = subprocess.run(["bash", str(folder / "update.sh"), "--yes"], capture_output=True, text=True, timeout=60,
                          env={"PATH": f"{bin_dir}:{os.environ.get('PATH', '/usr/bin:/bin')}"})
    if arm64:
        assert done.returncode == 0 and done.stdout.strip() == "update.py ran", done.stderr
    else:
        assert done.returncode == 1 and done.stdout == ""
        assert done.stderr.splitlines() == ["Intel Macs are no longer supported: TASlation runs on Macs with Apple "
                                            "silicon only."]


@POSIX_BASH
def test_update_sh_runs_update_py_isolated_with_its_arguments(tmp_path):
    folder = tmp_path / "TASlation folder"
    (folder / ".venv" / "bin").mkdir(parents=True)
    shutil.copy(ROOT / "update.sh", folder / "update.sh")
    _write(folder / "update.py", "# stand-in\n")
    python = _write(folder / ".venv" / "bin" / "python",
                    '#!/bin/sh\nif [ "$1" = -c ]; then exit 0; fi\nprintf "[%s]" "$@"\necho\n')
    python.chmod(0o755)
    done = subprocess.run(["bash", str(folder / "update.sh"), "--from", "a b.zip", "--yes"], capture_output=True,
                          text=True, timeout=60, env={"PATH": os.environ.get("PATH", "/usr/bin:/bin")})
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip().endswith(f"[-I][-B][{folder.resolve()}/update.py][--from][a b.zip][--yes]")
    done = subprocess.run(["bash", str(folder / "update.sh")], capture_output=True, text=True, timeout=60,
                          env={"PATH": os.environ.get("PATH", "/usr/bin:/bin")})
    assert done.returncode == 0 and done.stdout.strip().endswith(f"[-I][-B][{folder.resolve()}/update.py]")
