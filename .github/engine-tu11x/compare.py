"""The two builds of one run of .github/workflows/engine-tu11x.yml against each other, and against llama.cpp's
official ggml-cuda.dll of the release engine-pin.json pins (its CUDA package, named in official-cuda.json beside this
file since 2.13.0, downloaded and checked against its size and SHA-256 by the job):

* the same bytes? The ZIPs, the DLLs, and where the DLLs differ: each section's size and SHA-256 and how many of its
  bytes differ, the header's time stamp and linker version;
* a DLL that can stand in for the official one? The same machine, the same DLLs imported, the same names exported.

Markdown to stdout (the job adds it to the run's summary). Exit code 1 only when a build cannot stand in for the
official DLL; two builds that differ are reported, not failed: that is the question the comparison answers.

    python compare.py <artifact a> <artifact b> <official zip>
"""

from __future__ import annotations

import hashlib
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pe  # noqa: E402

DLL = "ggml-cuda.dll"


def _zip(folder: Path) -> Path:
    found = sorted(folder.glob("taslation-ggml-cuda-*-tu11x.zip"))
    if len(found) != 1:
        raise SystemExit(f"{folder}: {len(found)} ZIPs, 1 expected")
    return found[0]


def _dll_of(archive: Path) -> bytes:
    with zipfile.ZipFile(archive) as zf:
        return zf.read(DLL)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _differing(a: bytes, b: bytes) -> int:
    n = min(len(a), len(b))
    return sum(1 for i in range(n) if a[i] != b[i]) + abs(len(a) - len(b))


def sections_table(a: bytes, b: bytes) -> list[str]:
    ia, ib = pe.read(a), pe.read(b)
    rows = ["| | a | b |", "|---|---|---|",
            f"| time stamp | {ia.timestamp:#010x} | {ib.timestamp:#010x} |",
            f"| linker | {ia.linker[0]}.{ia.linker[1]} | {ib.linker[0]}.{ib.linker[1]} |", "",
            "| section | bytes a | bytes b | SHA-256 a | SHA-256 b | bytes that differ |", "|---|---:|---:|---|---|---:|"]
    names = [s.name for s in ia.sections] + [s.name for s in ib.sections if s.name not in {t.name for t in ia.sections}]
    for name in names:
        sa = next((s for s in ia.sections if s.name == name), None)
        sb = next((s for s in ib.sections if s.name == name), None)
        da = a[sa.offset:sa.offset + sa.size] if sa else b""
        db = b[sb.offset:sb.offset + sb.size] if sb else b""
        same = da == db
        rows.append(f"| `{name}` | {len(da):,} | {len(db):,} | {_sha(da)[:16]} | {_sha(db)[:16]} | "
                    f"{0 if same else _differing(da, db):,} |")
    return rows


def stands_in(name: str, built: bytes, official: bytes) -> tuple[list[str], bool]:
    ib, io = pe.read(built), pe.read(official)
    rows = [f"| | {name} | official |", "|---|---|---|",
            f"| bytes | {len(built):,} | {len(official):,} |",
            f"| machine | {ib.machine:#x} | {io.machine:#x} |",
            f"| linker | {ib.linker[0]}.{ib.linker[1]} | {io.linker[0]}.{io.linker[1]} |",
            f"| DLLs imported | {', '.join(ib.imports)} | {', '.join(io.imports)} |",
            f"| names exported | {', '.join(ib.exports)} | {', '.join(io.exports)} |"]
    ok = (ib.machine == io.machine and sorted(i.lower() for i in ib.imports) == sorted(i.lower() for i in io.imports)
          and ib.exports == io.exports)
    return rows, ok


def main(argv: list[str]) -> int:
    a_dir, b_dir, official_zip = (Path(p) for p in argv[:3])
    za, zb = _zip(a_dir), _zip(b_dir)
    a, b = _dll_of(za), _dll_of(zb)
    with zipfile.ZipFile(official_zip) as zf:
        official = zf.read(DLL)
    out = ["### Two builds of the same inputs", ""]
    za_sha, zb_sha = _sha(za.read_bytes()), _sha(zb.read_bytes())
    out.append(f"* ZIP: a {za_sha}, b {zb_sha}: **{'the same bytes' if za_sha == zb_sha else 'different'}**")
    out.append(f"* {DLL}: a {_sha(a)}, b {_sha(b)}: **{'the same bytes' if a == b else 'different'}**")
    if a != b:
        out += ["", *sections_table(a, b)]
    if za_sha != zb_sha and a == b:
        out.append("* the ZIPs differ in their notice alone (it names each build's runner image)")
    out += ["", "### Standing in for llama.cpp's official ggml-cuda.dll", ""]
    rows, ok = stands_in("this build (a)", a, official)
    out += rows
    out += ["", "Same machine, the same DLLs imported and the same names exported: " + ("yes" if ok else "**NO**")]
    print("\n".join(out))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
