"""What a Windows DLL's headers say, read with the standard library alone (.github/workflows/engine-tu11x.yml): its
machine, time stamp, linker version, sections (name, where they lie in the file, their bytes), the DLLs it imports and
the names it exports. Enough to compare two builds of ggml-cuda.dll and one build with llama.cpp's official one; no
checks of a signature or anything else."""

from __future__ import annotations

import hashlib
import struct
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Section:
    name: str
    rva: int  # where it is loaded, from the image's base
    virtual_size: int
    offset: int  # where its bytes lie in the file
    size: int  # ... and how many


@dataclass
class Image:
    machine: int
    timestamp: int
    linker: tuple[int, int]
    sections: list[Section] = field(default_factory=list)
    imports: list[str] = field(default_factory=list)
    exports: list[str] = field(default_factory=list)


def _rva_to_offset(sections: list[Section], rva: int) -> int:
    for s in sections:
        if s.rva <= rva < s.rva + max(s.virtual_size, s.size):
            return s.offset + rva - s.rva
    raise ValueError(f"RVA {rva:#x} lies in no section")


def _cstring(data: bytes, offset: int) -> str:
    end = data.index(b"\0", offset)
    return data[offset:end].decode("ascii", "replace")


def read(data: bytes) -> Image:
    """The headers of the PE image *data* (a 64-bit one: PE32+)."""
    if data[:2] != b"MZ":
        raise ValueError("no MZ header")
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        raise ValueError("no PE header")
    machine, count, timestamp, _, _, optional_size, _ = struct.unpack_from("<HHIIIHH", data, pe + 4)
    opt = pe + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    if magic != 0x20B:
        raise ValueError(f"not a 64-bit image (optional header {magic:#x})")
    linker = (data[opt + 2], data[opt + 3])
    directories = opt + 112  # (PE32+: the data directories follow 112 bytes of the optional header)
    export_rva, export_size = struct.unpack_from("<II", data, directories)
    import_rva, import_size = struct.unpack_from("<II", data, directories + 8)
    image = Image(machine, timestamp, linker)
    table = opt + optional_size
    for i in range(count):
        raw = data[table + 40 * i: table + 40 * (i + 1)]
        name = raw[:8].rstrip(b"\0").decode("ascii", "replace")
        virtual_size, rva, size, offset = struct.unpack_from("<IIII", raw, 8)
        image.sections.append(Section(name, rva, virtual_size, offset, size))
    if import_rva:
        at = _rva_to_offset(image.sections, import_rva)
        while True:
            entry = struct.unpack_from("<IIIII", data, at)
            if not any(entry):
                break
            image.imports.append(_cstring(data, _rva_to_offset(image.sections, entry[3])))
            at += 20
    if export_rva:
        at = _rva_to_offset(image.sections, export_rva)
        # (the export directory: NumberOfNames at 24, AddressOfNames at 32)
        names_count = struct.unpack_from("<I", data, at + 24)[0]
        names_rva = struct.unpack_from("<I", data, at + 32)[0]
        names_at = _rva_to_offset(image.sections, names_rva) if names_count else 0
        for i in range(names_count):
            rva = struct.unpack_from("<I", data, names_at + 4 * i)[0]
            image.exports.append(_cstring(data, _rva_to_offset(image.sections, rva)))
    return image


def read_file(path: Path | str) -> tuple[Image, bytes]:
    data = Path(path).read_bytes()
    return read(data), data


def section_digest(data: bytes, section: Section) -> str:
    return hashlib.sha256(data[section.offset:section.offset + section.size]).hexdigest()
