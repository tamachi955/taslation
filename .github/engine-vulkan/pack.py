"""The trial build's files for the artifact of .github/workflows/engine-vulkan.yml: the DLLs to drop over a copy of
llama.cpp's official win-vulkan-x64 package of the release engine-pin.json pins, and BUILD-INFO.txt.

The official package is downloaded by the job and checked here against the pin's size and SHA-256. The patch changes
ggml/src/ggml-vulkan/ alone (tests/test_engine_vulkan.py), so of the DLLs this build made only ggml-vulkan.dll comes
from changed source; every other DLL of the official package is listed with its SHA-256 beside the build's own
(where the build made one) and is left out: its source is the official one, and the build's copy differs from it
only by the toolchain. The built ggml-vulkan.dll must stand in for the official one (the same machine, the same DLLs
imported, the same names exported; compare.py of the TU11x build), or the job fails.

    python pack.py --build <build folder> --source <llama.cpp> --official <zip> --logs <logs> --out <folder>
                   --tag <release> --commit <id> --tree <id>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE.parent / "engine-tu11x"))
import compare  # noqa: E402
import pe  # noqa: E402

PATCH = HERE / "vulkan-small-n.patch"
PATCHED = "ggml-vulkan.dll"  # the one DLL built from source the patch changes
LICENCE = "LICENSE-llama.cpp.txt"
REPOSITORY = "https://github.com/tamachi955/taslation"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def official_zip(path: Path, tag: str) -> zipfile.ZipFile:
    pin = json.loads((ROOT / "engine-pin.json").read_text("utf-8"))
    if pin["tag"] != tag:
        raise SystemExit(f"engine-pin.json pins {pin['tag']}, the build is of {tag}")
    item = pin["variants"]["vulkan"][0]
    data = path.read_bytes()
    if len(data) != item["bytes"] or sha256(data) != item["sha256"]:
        raise SystemExit(f"{path.name}: {len(data)} bytes, SHA-256 {sha256(data)}; pinned {item['bytes']}, "
                         f"{item['sha256']}")
    print(f"{item['file']}: {len(data)} bytes, SHA-256 as pinned")
    return zipfile.ZipFile(path)


def _official_dlls(zf: zipfile.ZipFile) -> dict[str, bytes]:
    """The official package's DLLs by their file name (its entries may sit in a folder)."""
    return {Path(n).name: zf.read(n) for n in zf.namelist() if n.lower().endswith(".dll")}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", type=Path, required=True)
    ap.add_argument("--source", type=Path, required=True)
    ap.add_argument("--official", type=Path, required=True)
    ap.add_argument("--logs", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--tree", required=True)
    args = ap.parse_args(argv)

    with official_zip(args.official, args.tag) as zf:
        official = _official_dlls(zf)
    if PATCHED not in official:
        raise SystemExit(f"the official package holds no {PATCHED}")
    built_dir = args.build / "bin" / "Release"
    built = {p.name: p.read_bytes() for p in sorted(built_dir.glob("*.dll"))}
    dll = built[PATCHED]

    rows, ok = compare.stands_in("this build", dll, official[PATCHED])
    patch = PATCH.read_bytes()
    sdk = json.loads((HERE / "vulkan-sdk.json").read_text("utf-8"))
    tools = [t.strip() for t in (args.logs / "tools.txt").read_text("utf-8-sig").splitlines() if t.strip()]
    image = pe.read(dll)

    files = [(PATCHED, dll), (LICENCE, (args.source / "LICENSE").read_bytes())]
    others = []
    for name in sorted(official):
        if name == PATCHED:
            continue
        mine = built.get(name)
        state = ("not built" if mine is None else
                 "built, the same bytes" if mine == official[name] else
                 f"built from unchanged source, bytes differ (build {sha256(mine)}), left out")
        others.append(f"  {name}: official {sha256(official[name])}; {state}")

    pinned = json.loads((ROOT / "engine-pin.json").read_text("utf-8"))["variants"]["vulkan"][0]
    info = [
        "TRIAL BUILD of llama.cpp's Vulkan backend with TASlation's vulkan-small-n.patch: not llama.cpp's official",
        "build, made for measuring on one GPU; drop ggml-vulkan.dll over a copy of the official package.",
        "",
        f"llama.cpp: {args.tag} commit {args.commit} (tree {args.tree})",
        f"official package: {pinned['file']}",
        f"patch: .github/engine-vulkan/vulkan-small-n.patch, SHA-256 {sha256(patch)}",
        f"workflow run: {REPOSITORY}/actions/runs/{os.environ.get('GITHUB_RUN_ID', '-')} at "
        f"{os.environ.get('GITHUB_SHA', '-')}",
        f"Vulkan SDK: {sdk['version']} (installer SHA-256 {sdk['windows']['sha256']})",
        *tools,
        "",
        f"{PATCHED}: {len(dll):,} bytes, SHA-256 {sha256(dll)}, linker {image.linker[0]}.{image.linker[1]}",
        f"official {PATCHED}: {len(official[PATCHED]):,} bytes, SHA-256 {sha256(official[PATCHED])}",
        "",
        "Standing in for the official DLL (same machine, DLLs imported, names exported): " + ("yes" if ok else "NO"),
        *rows,
        "",
        "The official package's other DLLs (not in this artifact):",
        *others,
        "",
        "Settings: TASLATION_VK_* environment variables, read once when the device is made; see",
        ".github/engine-vulkan/README.md. Without any, an NVIDIA GPU without matrix cores runs the patch's defaults",
        "and every other GPU llama.cpp's code paths.",
        "",
    ]
    args.out.mkdir(parents=True, exist_ok=True)
    for name, data in files:
        (args.out / name).write_bytes(data)
    (args.out / "BUILD-INFO.txt").write_text("\n".join(info), encoding="utf-8")
    print("\n".join(info))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
