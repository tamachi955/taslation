"""What the DLLs in a folder need of Microsoft's C++ runtime (the Microsoft Visual C++ v14 Redistributable), as their
PE headers say it: for each DLL and .pyd, the version of the linker that made it (the toolset it was built with:
14.42 for Visual Studio 2022 17.12) and the runtime's DLLs it imports, at load or delayed. The C++ runtime check
(.github/workflows/vc-runtime-check.yml) runs it on PyTorch's torch\\lib as pip installed it on the runner, the one
place the project sees the CPU build Windows people get; install.ps1's $VcRuntimeMin follows what it says. Reads the
files only; prints one JSON object.

    python runtime-imports.py FOLDER
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

# the runtime's DLLs by the beginning of their names (msvcp140.dll, msvcp140_atomic_wait.dll, vcruntime140_1.dll, ...)
RUNTIME = ("msvcp140", "vcruntime140", "concrt140", "vccorlib140", "vcomp140")


def read_pe(data: bytes) -> tuple[str, list[str], list[str]]:
    """The linker's version ("14.42"), the DLLs imported at load and those imported delayed, of a PE file's bytes;
    ValueError for bytes that are no PE file."""
    if data[:2] != b"MZ" or len(data) < 0x40:
        raise ValueError("no MZ header")
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        raise ValueError("no PE signature")
    coff = pe + 4
    sections, optional_size = struct.unpack_from("<H", data, coff + 2)[0], struct.unpack_from("<H", data, coff + 16)[0]
    opt = coff + 20
    magic = struct.unpack_from("<H", data, opt)[0]
    linker = f"{data[opt + 2]}.{data[opt + 3]}"
    directories = opt + (112 if magic == 0x20B else 96)
    table = []
    at = opt + optional_size
    for _ in range(sections):
        virtual_size, address, raw_size, raw = struct.unpack_from("<IIII", data, at + 8)
        table.append((address, max(virtual_size, raw_size), raw))
        at += 40

    def offset(rva: int) -> int | None:
        for address, size, raw in table:
            if address <= rva < address + size:
                return rva - address + raw
        return None

    def name_at(rva: int) -> str | None:
        where = offset(rva)
        if where is None:
            return None
        return data[where:data.index(b"\0", where)].decode("ascii", "replace")

    def names(directory: int, entry_size: int, name_field: int) -> list[str]:
        rva = struct.unpack_from("<I", data, directories + directory * 8)[0]
        found: list[str] = []
        where = offset(rva) if rva else None
        while where is not None and where + entry_size <= len(data):
            name_rva = struct.unpack_from("<I", data, where + name_field)[0]
            if name_rva == 0:
                break
            name = name_at(name_rva)
            if name is None:
                break
            found.append(name)
            where += entry_size
        return found

    return linker, names(1, 20, 12), names(13, 32, 4)


def report(folder: Path) -> dict:
    files = {}
    for path in sorted(p for p in folder.iterdir() if p.suffix.lower() in (".dll", ".pyd") and p.is_file()):
        try:
            linker, imported, delayed = read_pe(path.read_bytes())
        except (ValueError, struct.error) as e:
            files[path.name] = {"error": str(e)}
            continue
        runtime = sorted({n.lower() for n in imported if n.lower().startswith(RUNTIME)})
        runtime += sorted({f"{n.lower()} (delayed)" for n in delayed if n.lower().startswith(RUNTIME)})
        files[path.name] = {"linker": linker, "runtime": runtime}
    users = [f for f in files.values() if f.get("runtime")]
    newest = max((tuple(int(x) for x in f["linker"].split(".")) for f in users), default=None)
    return {"folder": str(folder), "files": files,
            "runtime_dlls": sorted({n.split(" ")[0] for f in users for n in f["runtime"]}),
            "newest_linker_of_runtime_users": ".".join(map(str, newest)) if newest else None}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python runtime-imports.py FOLDER")
    print(json.dumps(report(Path(sys.argv[1])), indent=1))
