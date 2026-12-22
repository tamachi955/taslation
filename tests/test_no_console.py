"""No program TASlation starts puts a console window on the screen.

A console program started without CREATE_NO_WINDOW from the window's pythonw.exe, which has no console, gets a console
window of its own - on Windows 11 Windows Terminal's, in front of the viewer, where the reader's keys then go. So:

* every call in the package that starts a program (`starts`: subprocess's Popen, run, call, check_call, check_output,
  getoutput and getstatusoutput, also through an alias or a parameter whose default is one of them; os.startfile,
  os.system, os.popen, os.spawn*, os.exec*, os.posix_spawn*; asyncio's create_subprocess_*, pty.spawn, webbrowser's;
  a Windows function by name: ShellExecute*, CreateProcess*, WinExec) passes creationflags with CREATE_NO_WINDOW and its
  standard handles redirected (stdin, stdout and stderr), or is one of `MEANT_TO_SHOW`, each named with its reason - and
  an entry there that names a call no longer in the package fails too;
* nothing in the package asks Python's platform module what `platform.uname` answers (system, release, version,
  machine, node, processor, platform, win32_ver; architecture runs the ``file`` program elsewhere than on Windows):
  where Windows' WMI does not answer, Python runs ``cmd /c ver`` for it without creation flags. The one place that asks
  is `errorlog.settle_platform`, at the start, with CREATE_NO_WINDOW put in (in `MEANT_TO_SHOW` for its reason); the
  tests below show the standard library's path with WMI made to fail, and that the log's lines start nothing.
"""

from __future__ import annotations

import ast
import platform
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pytest

import taslation
from taslation import errorlog

PACKAGE = Path(taslation.__file__).resolve().parent
SUBPROCESS_STARTS = frozenset({"Popen", "run", "call", "check_call", "check_output", "getoutput", "getstatusoutput"})
NO_FLAGS_POSSIBLE = frozenset({"subprocess.getoutput", "subprocess.getstatusoutput"})  # (a shell, no creationflags)
OS_STARTS = frozenset({"startfile", "system", "popen"})
OS_START_PREFIXES = ("spawn", "exec", "posix_spawn")
# Python's platform module: what asks platform.uname (``cmd /c ver`` where WMI does not answer), and architecture (the
# ``file`` program elsewhere than on Windows)
PLATFORM_STARTS = frozenset({"uname", "system", "release", "version", "machine", "node", "processor", "platform",
                             "win32_ver", "architecture"})
OTHER_STARTS = frozenset({"asyncio.create_subprocess_exec", "asyncio.create_subprocess_shell", "pty.spawn",
                          "webbrowser.open", "webbrowser.open_new", "webbrowser.open_new_tab"})
WINDOWS_STARTS = frozenset({"ShellExecuteW", "ShellExecuteA", "ShellExecuteExW", "ShellExecuteExA", "CreateProcessW",
                            "CreateProcessA", "CreateProcessAsUserW", "WinExec"})
HANDLES = ("stdin", "stdout", "stderr")
FLAGS = "creationflags with CREATE_NO_WINDOW"
CANNOT = "no creation flags can be given to it"

# The calls that may show a window, each at the person's own act or made safe otherwise: (the file under taslation/,
# the function around the call, the call) -> why
MEANT_TO_SHOW = {
    ("ui/dialogs/settings.py", "open_in_editor", "os.startfile"):
        "the settings file opened in the program Windows has for it, at the person's click (Open settings file)",
    ("ui/dialogs/settings.py", "open_in_editor", "subprocess.Popen"):
        "Notepad, a window program with no console, where Windows has no program for .toml (open or xdg-open "
        "elsewhere than on Windows), at the same click",
    ("ui/dialogs/caches.py", "CachesDialog._open_folder", "os.startfile"):
        "the cache folder opened in Explorer, at the person's click (Open folder)",
    ("ui/measure.py", "open_folder", "os.startfile"):
        "the folder of the developer measuring's sessions opened in Explorer, at the person's click",
    ("ui/dialogs/package_setup.py", "open_address", "os.startfile"):
        "a licence's address handed to the person's browser, the program Windows has for it, at the person's click "
        "(Open, in an installed package's setup window)",
    ("ui/updates.py", "launch_update", "subprocess.Popen"):
        "update.cmd in a console window of its own on purpose (CREATE_NEW_CONSOLE), after the person's Update now: it "
        "shows the update's progress and outlives the window",
    ("ui/updates.py", "launch_in_terminal", "subprocess.Popen"):
        "Linux and macOS alone: a terminal window that runs update.sh on purpose, after the person's Update now, as "
        "update.cmd's console on Windows (never run on Windows: `updates.in_a_terminal`)",
    ("errorlog.py", "settle_platform", "platform.uname"):
        "asked once at the start with subprocess.Popen adding CREATE_NO_WINDOW (`no_window_popen`): the standard "
        "library's cmd /c ver has no window then, and every later caller - torch's import among them - gets the kept "
        "answer",
}
# starts the walk must find, each with nothing missing (the walk is not blind)
KNOWN_QUIET = frozenset({("llama_server.py", "_spawn", "subprocess.Popen"),
                         ("ocr/ggml/client.py", "Helper.__init__", "subprocess.Popen"),
                         ("osys/winprocs.py", "ask_to_stop", "subprocess.run"),
                         ("translator_install.py", "Installer.run", "subprocess.Popen"),
                         ("ui/updates.py", "Check._run", "subprocess.Popen")})


@dataclass
class Start:
    """A call that starts a program: where (*file* under taslation/, *line*, *where* the function around it,
    "Class.method"), what (*call*: "subprocess.Popen", "os.startfile", "platform.uname", ...) and what it lacks for no
    console window to come of it (*missing*; empty: nothing)."""

    file: str
    line: int
    where: str
    call: str
    missing: list[str] = field(default_factory=list)

    @property
    def key(self) -> tuple[str, str, str]:
        return self.file, self.where, self.call

    def __str__(self) -> str:
        return f"taslation/{self.file}:{self.line} {self.where}: {self.call} lacks {', '.join(self.missing)}"


def starts_a_program(called: str) -> bool:
    """Whether the dotted name *called* ("subprocess.run") starts a program, or may (Python's platform module)."""
    module, _dot, name = called.rpartition(".")
    if module == "subprocess":
        return name in SUBPROCESS_STARTS
    if module == "os":
        return name in OS_STARTS or name.startswith(OS_START_PREFIXES)
    if module == "platform":
        return name in PLATFORM_STARTS
    return called in OTHER_STARTS


def _aliases(tree: ast.AST) -> dict[str, str]:
    """The names a file's imports give (anywhere in it): ``import subprocess as sp`` -> {"sp": "subprocess"},
    ``from subprocess import Popen`` -> {"Popen": "subprocess.Popen"}."""
    names: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]  # (``import os.path`` binds os)
                names[alias.asname or top] = alias.name if alias.asname else top
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            for alias in node.names:
                names[alias.asname or alias.name] = f"{node.module}.{alias.name}"
    return names


def _assigned(function: ast.AST, name: str) -> list[ast.expr]:
    """What *function* assigns to the plain name *name*."""
    values: list[ast.expr] = []
    for node in ast.walk(function):
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            values.append(node.value)
        elif (isinstance(node, (ast.AnnAssign, ast.AugAssign)) and isinstance(node.target, ast.Name)
              and node.target.id == name and node.value is not None):
            values.append(node.value)
    return values


def _dict_items(function: ast.AST, name: str) -> list[tuple[str, ast.expr]]:
    """The keys *function* gives the dictionary *name* (``options["creationflags"] = ...``, ``options = {...}``,
    ``options = dict(...)``), each with its value: what ``**options`` passes."""
    items: list[tuple[str, ast.expr]] = []
    for node in ast.walk(function):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if (isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name)
                        and target.value.id == name and isinstance(target.slice, ast.Constant)
                        and isinstance(target.slice.value, str)):
                    items.append((target.slice.value, node.value))
    for value in _assigned(function, name):
        if isinstance(value, ast.Dict):
            items += [(k.value, v) for k, v in zip(value.keys, value.values)
                      if isinstance(k, ast.Constant) and isinstance(k.value, str)]
        elif isinstance(value, ast.Call) and isinstance(value.func, ast.Name) and value.func.id == "dict":
            items += [(kw.arg, kw.value) for kw in value.keywords if kw.arg is not None]
    return items


class _Walker(ast.NodeVisitor):
    """Every start of a program in one file (`starts`)."""

    def __init__(self, file: str, tree: ast.Module):
        self.file = file
        self.names = _aliases(tree)
        self.helpers = {n.name: n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        self.scope: list[str] = []
        self.functions: list[ast.AST] = []
        self.injected: list[dict[str, str]] = []  # parameters whose default starts a program (``popen=Popen``)
        self.found: list[Start] = []

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.scope.append(node.name)
        self.generic_visit(node)
        self.scope.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        params = [a.arg for a in node.args.posonlyargs + node.args.args]
        defaults = dict(zip(params[len(params) - len(node.args.defaults):], node.args.defaults))
        defaults.update({a.arg: d for a, d in zip(node.args.kwonlyargs, node.args.kw_defaults) if d is not None})
        injected = {name: called for name, default in defaults.items()
                    if starts_a_program(called := self.resolve(default))}
        self.scope.append(node.name)
        self.functions.append(node)
        self.injected.append(injected)
        self.generic_visit(node)
        self.injected.pop()
        self.functions.pop()
        self.scope.pop()

    visit_AsyncFunctionDef = visit_FunctionDef

    def resolve(self, node: ast.AST) -> str:
        """The dotted name *node* stands for, the file's imports and the parameters around it taken in; "" none."""
        parts: list[str] = []
        while isinstance(node, ast.Attribute):
            parts.append(node.attr)
            node = node.value
        if not isinstance(node, ast.Name):
            return ""
        if not parts:
            for injected in reversed(self.injected):
                if node.id in injected:
                    return injected[node.id]
        return ".".join([self.names.get(node.id, node.id), *reversed(parts)])

    def visit_Call(self, node: ast.Call) -> None:
        called = self.resolve(node.func)
        api = getattr(node.func, "attr", None) or getattr(node.func, "id", "")
        if starts_a_program(called) or api in WINDOWS_STARTS:
            call = called if starts_a_program(called) else api
            self.found.append(Start(self.file, node.lineno, ".".join(self.scope) or "<module>", call,
                                    self.missing(node, call)))
        self.generic_visit(node)

    def missing(self, node: ast.Call, call: str) -> list[str]:
        if not call.startswith("subprocess.") or call in NO_FLAGS_POSSIBLE:
            return [CANNOT]
        function = self.functions[-1] if self.functions else None
        given: dict[str, list[ast.expr]] = {}
        for kw in node.keywords:
            if kw.arg is not None:
                given.setdefault(kw.arg, []).append(kw.value)
            elif isinstance(kw.value, ast.Name) and function is not None:  # (**options, filled in the function)
                for key, value in _dict_items(function, kw.value.id):
                    given.setdefault(key, []).append(value)
        lacks = []
        if not any(self.no_window(value, function) for value in given.get("creationflags", [])):
            lacks.append(FLAGS)
        redirected = {k for k, values in given.items() if any(not _is_constant(v, None) for v in values)}
        if any(not _is_constant(v, False) for v in given.get("capture_output", [])):
            redirected |= {"stdout", "stderr"}
        if call == "subprocess.check_output":
            redirected.add("stdout")
        lacks += [f"{handle} redirected" for handle in HANDLES if handle not in redirected]
        return lacks

    def no_window(self, expr: ast.AST, function: ast.AST | None, depth: int = 0) -> bool:
        """Whether *expr* holds CREATE_NO_WINDOW: by name, through ``getattr(subprocess, "CREATE_NO_WINDOW", 0)``, a
        helper of the file that returns it (``_flags()``) or a name the function assigns it to."""
        if depth > 3:
            return False
        for node in ast.walk(expr):
            if ((isinstance(node, ast.Attribute) and node.attr == "CREATE_NO_WINDOW")
                    or (isinstance(node, ast.Name) and node.id == "CREATE_NO_WINDOW")
                    or _is_constant(node, "CREATE_NO_WINDOW")):
                return True
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in self.helpers
                    and self.no_window(self.helpers[node.func.id], None, depth + 1)):
                return True
            if (isinstance(node, ast.Name) and function is not None
                    and any(self.no_window(v, function, depth + 1) for v in _assigned(function, node.id))):
                return True
        return False


def _is_constant(node: ast.AST, value: object) -> bool:
    return isinstance(node, ast.Constant) and node.value == value and type(node.value) is type(value)


def starts(source: str, file: str) -> list[Start]:
    """Every call in *source* (the file *file* under taslation/) that starts a program, with what it lacks."""
    tree = ast.parse(source)
    walker = _Walker(file, tree)
    walker.visit(tree)
    return walker.found


def package_starts() -> list[Start]:
    found: list[Start] = []
    for path in sorted(PACKAGE.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        found += starts(path.read_text("utf-8"), path.relative_to(PACKAGE).as_posix())
    return found


# ------------------------------------------------------------------------------------------------ the package
def test_every_start_of_a_program_has_no_console_window_or_is_meant_to_show():
    wrong = [str(s) for s in package_starts() if s.missing and s.key not in MEANT_TO_SHOW]
    assert not wrong, "\n".join(wrong)


def test_every_entry_meant_to_show_names_a_call_still_there():
    found = {s.key for s in package_starts()}
    assert not set(MEANT_TO_SHOW) - found, sorted(set(MEANT_TO_SHOW) - found)
    assert all(reason.strip() for reason in MEANT_TO_SHOW.values())


def test_the_walk_finds_the_package_s_own_quiet_starts():
    quiet = {s.key for s in package_starts() if not s.missing}
    assert KNOWN_QUIET <= quiet, sorted(KNOWN_QUIET - quiet)


# ------------------------------------------------------------------------------------------------ the walk itself
SAMPLE = '''
import os
import platform
import subprocess as sp
from subprocess import Popen as P


def _quiet():
    return getattr(sp, "CREATE_NO_WINDOW", 0)


def good(log):
    options = {}
    options["creationflags"] = _quiet()
    return sp.Popen(["x"], stdin=sp.DEVNULL, stdout=log, stderr=sp.STDOUT, **options)


def good_run():
    flags = sp.CREATE_NO_WINDOW | sp.BELOW_NORMAL_PRIORITY_CLASS
    return sp.run(["x"], stdin=sp.DEVNULL, capture_output=True, creationflags=flags)


def no_flags():
    return P(["x"], stdin=sp.DEVNULL, stdout=sp.PIPE, stderr=sp.PIPE)


def no_handles():
    return sp.check_call(["x"], stdout=None, creationflags=sp.CREATE_NO_WINDOW)


def injected(popen=sp.Popen):
    popen("x", creationflags=sp.CREATE_NEW_CONSOLE)


class Box:
    def open(self, path):
        os.startfile(path)


def system():
    return platform.system() + platform.python_version()


def by_name(shell32):
    shell32.ShellExecuteW(None, "open", "x", None, None, 1)


def not_a_start(runner):
    return runner.run() or os.path.exists("x")
'''


def test_the_walk_tells_quiet_starts_from_the_others():
    found = {(s.where, s.call): s.missing for s in starts(SAMPLE, "sample.py")}
    handles = [f"{h} redirected" for h in HANDLES]
    assert found == {
        ("good", "subprocess.Popen"): [],
        ("good_run", "subprocess.run"): [],
        ("no_flags", "subprocess.Popen"): [FLAGS],
        ("no_handles", "subprocess.check_call"): handles,
        ("injected", "subprocess.Popen"): [FLAGS, *handles],
        ("Box.open", "os.startfile"): [CANNOT],
        ("system", "platform.system"): [CANNOT],
        ("by_name", "ShellExecuteW"): [CANNOT],
    }


# ------------------------------------------------------------------------------------------------ the standard library
STDLIB_PATH = pytest.mark.skipif(
    sys.platform != "win32" or not all(hasattr(platform, n) for n in ("_uname_cache", "_wmi", "_syscmd_ver")),
    reason="Python's platform module on Windows as 3.12 and later have it (WMI first, then cmd /c ver)")


@pytest.fixture
def no_wmi(monkeypatch):
    """Python's platform module as where Windows' WMI does not answer, its answer not asked yet, and subprocess.Popen
    in place recording each start's creation flags and refusing it (nothing is run): the flags, a list."""
    flags: list[int] = []

    class Refused:
        def __init__(self, *args, **kwargs):
            flags.append(int(kwargs.get("creationflags", 0)))
            raise OSError("not started in this test")

    monkeypatch.setattr(platform, "_wmi", None)
    monkeypatch.setattr(platform, "_uname_cache", None)
    monkeypatch.setattr(subprocess, "Popen", Refused)
    return flags


@STDLIB_PATH
def test_where_wmi_does_not_answer_python_starts_cmd_without_flags(no_wmi):
    platform.machine()  # (as torch's import asks it)
    assert no_wmi, "no start: Python's fallback has changed, and settle_platform may no longer be needed"
    assert all(flags == 0 for flags in no_wmi)  # (cmd /c ver and its other tries: no CREATE_NO_WINDOW)


@STDLIB_PATH
def test_settled_at_the_start_its_start_has_no_window_and_later_asks_start_nothing(no_wmi):
    errorlog.settle_platform()
    assert no_wmi and all(flags & subprocess.CREATE_NO_WINDOW for flags in no_wmi)
    assert subprocess.Popen.__name__ == "Refused"  # (put back after the one call)
    before = len(no_wmi)
    platform.machine(), platform.system(), platform.release(), platform.version(), platform.node()
    assert len(no_wmi) == before


@STDLIB_PATH
def test_the_log_s_lines_on_the_system_start_nothing(no_wmi, monkeypatch, tmp_path):
    monkeypatch.setattr(errorlog, "torch_line", lambda: "torch: not loaded")
    monkeypatch.setattr(errorlog, "_roots", [])
    monkeypatch.setattr(errorlog, "_names", [])
    lines = errorlog.environment()
    errorlog.set_roots(tmp_path, tmp_path)
    assert no_wmi == []
    assert sum(line.startswith(("Windows ", "Python ")) for line in lines) == 2


@pytest.mark.skipif(sys.platform != "win32", reason="Windows")
def test_the_lines_say_what_python_says_where_wmi_answers():
    if not getattr(platform, "_wmi", None):
        pytest.skip("WMI does not answer on this computer")
    said = f"{platform.system()} {platform.release()} ({platform.version()}, {platform.machine()})"
    assert errorlog.os_line() == said
    assert errorlog.python_text() == (f"{platform.python_version()} ({platform.architecture()[0]}, "
                                      f"{platform.python_implementation()})")
    assert errorlog.computer_name() == platform.node()
