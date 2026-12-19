"""The trial MSIX package's translation (.github/workflows/store-package.yml): `taslation translate` run by the
package's own Python in the package (its alias), on a synthetic test page from tests/fixtures, counted as the install
check counts it (.github/install-check/translate-page.py's `translate`: counts only, no text of the page), while the
processes of the package's folder are looked at every second for where they run and which package identity each has
(the Python the alias starts, the translation program TASlation starts from app\\engine).

    python translate-in-package.py PAGE.png --alias ALIAS --package-dir DIR --cwd SCRATCH --out COUNTS.json
        --seen SEEN.json

Run by the runner's Python, not the package's. The exit code is translate-page.py's: 0 when the page was translated
as it asks, else 1. SEEN.json: the processes seen, each with its program (as a path in the package's folder), its
parent's program, its package identity ("" none) and, for the translation program, the model file it was given (its
-m, from its command line: where llama-server read the model from).
"""

from __future__ import annotations

import argparse
import ctypes
import importlib.util
import json
import sys
import threading
from ctypes import wintypes
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("translate_page", HERE.parent / "install-check" / "translate-page.py")
translate_page = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(translate_page)

TH32CS_SNAPPROCESS = 0x2
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]


def _kernel32():
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
    k.OpenProcess.restype = wintypes.HANDLE
    k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    k.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                             ctypes.POINTER(wintypes.DWORD)]
    k.GetPackageFullName.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_uint32), wintypes.LPWSTR]
    k.GetPackageFullName.restype = ctypes.c_long
    return k


def processes(k) -> dict[int, int]:
    """Every process's number -> its parent's."""
    snap = k.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    found: dict[int, int] = {}
    if not snap or snap == wintypes.HANDLE(-1).value:
        return found
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        more = k.Process32FirstW(snap, ctypes.byref(entry))
        while more:
            found[int(entry.th32ProcessID)] = int(entry.th32ParentProcessID)
            more = k.Process32NextW(snap, ctypes.byref(entry))
    finally:
        k.CloseHandle(snap)
    return found


class UNICODE_STRING(ctypes.Structure):
    _fields_ = [("Length", wintypes.USHORT), ("MaximumLength", wintypes.USHORT), ("Buffer", ctypes.c_void_p)]


def command_line(pid: int) -> list[str]:
    """A process's command line as its arguments (NtQueryInformationProcess's ProcessCommandLineInformation, split as
    Windows splits it: CommandLineToArgvW); [] when it cannot be read."""
    k = _kernel32()
    ntdll = ctypes.WinDLL("ntdll")
    ntdll.NtQueryInformationProcess.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.ULONG,
                                                ctypes.POINTER(wintypes.ULONG)]
    ntdll.NtQueryInformationProcess.restype = ctypes.c_long
    shell32 = ctypes.WinDLL("shell32")
    shell32.CommandLineToArgvW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_int)]
    shell32.CommandLineToArgvW.restype = ctypes.POINTER(wintypes.LPWSTR)
    handle = k.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return []
    try:
        size = wintypes.ULONG(0)
        ntdll.NtQueryInformationProcess(handle, 60, None, 0, ctypes.byref(size))  # ProcessCommandLineInformation
        if not size.value:
            return []
        buffer = ctypes.create_string_buffer(size.value)
        if ntdll.NtQueryInformationProcess(handle, 60, buffer, size, ctypes.byref(size)) != 0:
            return []
        text = UNICODE_STRING.from_buffer(buffer)
        line = ctypes.wstring_at(text.Buffer, text.Length // 2) if text.Buffer else ""
    finally:
        k.CloseHandle(handle)
    if not line:
        return []
    count = ctypes.c_int(0)
    argv = shell32.CommandLineToArgvW(line, ctypes.byref(count))
    if not argv:
        return []
    try:
        return [argv[i] for i in range(count.value)]
    finally:
        ctypes.WinDLL("kernel32").LocalFree(ctypes.cast(argv, ctypes.c_void_p))


def model_given(arguments: list[str]) -> str:
    """The file after -m (llama-server's model) in *arguments*, "" when there is none."""
    for i, argument in enumerate(arguments[:-1]):
        if argument in ("-m", "--model"):
            return arguments[i + 1]
    return ""


def program_and_package(k, pid: int) -> tuple[str, str | None]:
    """A process's program (its full path; "" not readable) and package identity ("" none, None not readable)."""
    handle = k.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return "", None
    try:
        size = wintypes.DWORD(1024)
        buffer = ctypes.create_unicode_buffer(size.value)
        program = buffer.value if k.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)) else ""
        length = ctypes.c_uint32(0)
        rc = k.GetPackageFullName(handle, ctypes.byref(length), None)
        if rc == 15700:  # APPMODEL_ERROR_NO_PACKAGE
            return program, ""
        if rc != 122:  # ERROR_INSUFFICIENT_BUFFER
            return program, None
        name = ctypes.create_unicode_buffer(length.value)
        return program, (name.value if k.GetPackageFullName(handle, ctypes.byref(length), name) == 0 else None)
    finally:
        k.CloseHandle(handle)


class Watcher(threading.Thread):
    """Every second: the processes whose program is in the package's folder, each kept once (by its number)."""

    def __init__(self, package_dir: Path) -> None:
        super().__init__(daemon=True)
        self.prefix = str(package_dir).rstrip("\\").lower() + "\\"
        self.seen: dict[int, dict] = {}
        self.done = threading.Event()

    def relative(self, program: str) -> str:
        return program[len(self.prefix):] if program.lower().startswith(self.prefix) else ""

    def look(self) -> None:
        k = _kernel32()
        tree = processes(k)
        for pid, parent in tree.items():
            if pid in self.seen:
                continue
            program, package = program_and_package(k, pid)
            rel = self.relative(program)
            if not rel:
                continue
            parent_program, _ = program_and_package(k, parent)
            self.seen[pid] = {"program": rel, "parent": self.relative(parent_program) or Path(parent_program).name,
                              "package": package}
            if rel.lower().endswith("llama-server.exe"):
                self.seen[pid]["model"] = model_given(command_line(pid))

    def run(self) -> None:
        while not self.done.wait(1.0):
            try:
                self.look()
            except OSError:
                pass


def main() -> int:
    ap = argparse.ArgumentParser(description="taslation translate in the trial package, counts only")
    ap.add_argument("page", type=Path)
    ap.add_argument("--alias", type=Path, required=True, help="the package's alias of its Python")
    ap.add_argument("--package-dir", type=Path, required=True, help="the installed package's folder")
    ap.add_argument("--cwd", type=Path, required=True, help="where the command runs (not the checkout)")
    ap.add_argument("--out", type=Path, required=True, help="where the counts go (JSON)")
    ap.add_argument("--seen", type=Path, required=True, help="where the processes seen go (JSON)")
    args = ap.parse_args()
    page = args.page.resolve()
    args.cwd.mkdir(parents=True, exist_ok=True)
    watcher = Watcher(args.package_dir)
    watcher.start()
    command = [str(args.alias), "-m", "taslation", "translate", str(page), "--json"]
    try:
        code = translate_page.translate(page, command, args.cwd, args.out)
    finally:
        watcher.done.set()
        watcher.join(timeout=5)
    seen = sorted(watcher.seen.values(), key=lambda p: (p["program"], p["parent"]))
    args.seen.write_text(json.dumps(seen, indent=1), "utf-8")
    for p in seen:
        print(f"  seen: {p['program']} (from {p['parent'] or '?'}), package identity: "
              f"{'none' if p['package'] == '' else 'not readable' if p['package'] is None else p['package']}"
              + (f", its model {p['model'] or 'not readable'}" if "model" in p else ""))
    return code


if __name__ == "__main__":
    sys.exit(main())
