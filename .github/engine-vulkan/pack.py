"""The file TASlation's installer downloads for every Windows computer with a GPU (engine-pin.json's gpu_builds.vulkan,
.github/workflows/engine-vulkan.yml): a ZIP of ggml-vulkan.dll as build.ps1 built it with vulkan-small-n.patch,
llama.cpp's licence text (MIT) and TASLATION-BUILD.txt, the notice that says that this DLL is a modified build, made
by TASlation, what was changed and from what it was built; installers put it over llama.cpp's official win-vulkan-x64
package of the release engine-pin.json pins. Written the same way each time (the entries in one order, one time
stamp, one compression: the TU11x build's write_zip), so that two builds of the same bytes give the same ZIP. Beside it
BUILD-INFO.txt, the build's record for the artifact: the ZIP's size and SHA-256 and the DLL's (engine-pin.json's
bytes, sha256 and dll_sha256), the notice's facts and the official package's other DLLs.

The official package is downloaded by the job and checked here against the pin's size and SHA-256. The patch changes
ggml/src/ggml-vulkan/ alone (tests/test_engine_vulkan.py), so of the DLLs this build made only ggml-vulkan.dll comes
from changed source; every other DLL of the official package is listed with its SHA-256 beside the build's own
(where the build made one) and is left out: its source is the official one, and the build's copy differs from it
only by the toolchain. The built ggml-vulkan.dll must stand in for the official one (the same machine, the same DLLs
imported, the same names exported; compare.py of the TU11x build), or the job fails and writes no ZIP.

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


def _tu11x_pack():
    """The TU11x build's pack.py (its write_zip: one order, one time stamp, one compression), under a name of its own:
    this file is a pack.py too."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("tu11x_pack", HERE.parent / "engine-tu11x" / "pack.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


write_zip = _tu11x_pack().write_zip

PATCH = HERE / "vulkan-small-n.patch"
PATCHED = "ggml-vulkan.dll"  # the one DLL built from source the patch changes
LICENCE = "LICENSE-llama.cpp.txt"
NOTICE = "TASLATION-BUILD.txt"
REPOSITORY = "https://github.com/tamachi955/taslation"


def zip_name(tag: str) -> str:
    """The file's name: TASlation's, llama.cpp's release, the patch's name."""
    return f"taslation-ggml-vulkan-{tag}-small-n.zip"


def notice(tag: str, commit: str, tree: str, patch: bytes, tools: list[str], sdk: dict, dll: bytes) -> str:
    image = pe.read(dll)
    return "\n".join([
        "ggml-vulkan.dll in this folder is a MODIFIED BUILD of llama.cpp's Vulkan backend, made by TASlation",
        f"({REPOSITORY}). It is not llama.cpp's official build, and llama.cpp's authors did not make or check it.",
        "",
        "TASlation's installer puts it in the place of the official ggml-vulkan.dll of the llama.cpp release it",
        "installs, on every Windows computer with a GPU; every other file of the translation program is llama.cpp's",
        "official one.",
        "",
        "What is changed (vulkan-small-n.patch): on an NVIDIA GPU without matrix cores (no cooperative matrix",
        "extension: GeForce GTX 16xx and older), and on no other, prompts of a few new tokens and the generation of",
        "one token after another are scheduled more like llama.cpp's CUDA backend does it (small-n integer matrix",
        "products, a port of its one-column matrix-vector product, narrow tiles, split-k and stream-k, command",
        "buffers of a repeated graph submitted again), and the pipelines these need are compiled ahead while the model",
        "loads. Every other GPU runs llama.cpp's code paths unchanged. TASLATION_VK_* environment variables change",
        "these choices (TASLATION_VK_SMALL_N=0 turns all of them off); TASlation sets none.",
        "",
        f"Source: llama.cpp {tag}, https://github.com/ggml-org/llama.cpp commit {commit} (tree {tree}),",
        f"with vulkan-small-n.patch, SHA-256 {sha256(patch)} ({REPOSITORY}/blob/{os.environ.get('GITHUB_SHA', '-')}/"
        ".github/engine-vulkan/vulkan-small-n.patch).",
        f"Built by: {REPOSITORY}/actions/runs/{os.environ.get('GITHUB_RUN_ID', '-')} (.github/workflows/engine-vulkan.yml"
        f" at {os.environ.get('GITHUB_SHA', '-')}), {os.environ.get('ImageOS', '')} {os.environ.get('ImageVersion', '')}"
        .rstrip() + ".",
        *tools,
        f"Vulkan SDK {sdk['version']} (its headers and loader library).",
        f"ggml-vulkan.dll: {len(dll):,} bytes, SHA-256 {sha256(dll)}, linker {image.linker[0]}.{image.linker[1]}.",
        "",
        "Licence: MIT. LICENSE-llama.cpp.txt is llama.cpp's licence text, unchanged; TASlation's changes are MIT as",
        "well (TASlation's own LICENSE). As llama.cpp's own build of this file does, ggml-vulkan.dll holds Shaderc and",
        "SPIRV-Tools (Apache-2.0), which compile the shaders at run time.",
        "",
    ])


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

    licence = (args.source / "LICENSE").read_bytes()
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
    text = notice(args.tag, args.commit, args.tree, patch, [t + "." for t in tools], sdk, dll)
    args.out.mkdir(parents=True, exist_ok=True)
    name = zip_name(args.tag)
    archive = args.out / name
    if ok:  # (a DLL that does not stand in for the official one is never packed for installers)
        write_zip(archive, [(PATCHED, dll), (LICENCE, licence), (NOTICE, text.encode("utf-8"))])
    data = archive.read_bytes() if ok else b""
    info = [
        f"file: {name}" if ok else f"file: none ({PATCHED} does not stand in for the official one)",
        f"bytes: {len(data)}", f"sha256: {sha256(data) if ok else '-'}", f"dll_bytes: {len(dll)}",
        f"dll_sha256: {sha256(dll)}", f"llama.cpp: {args.tag} {args.commit} (tree {args.tree})",
        f"patch_sha256: {sha256(patch)}",
        "",
        f"official package: {pinned['file']}",
        f"official {PATCHED}: {len(official[PATCHED]):,} bytes, SHA-256 {sha256(official[PATCHED])}",
        f"Vulkan SDK: {sdk['version']} (installer SHA-256 {sdk['windows']['sha256']})",
        "",
        "Standing in for the official DLL (same machine, DLLs imported, names exported): " + ("yes" if ok else "NO"),
        *rows,
        "",
        "The official package's other DLLs (not in the ZIP):",
        *others,
        "",
        "Settings: TASLATION_VK_* environment variables, read once when the device is made; see",
        ".github/engine-vulkan/README.md. Without any, an NVIDIA GPU without matrix cores runs the patch's defaults",
        "and every other GPU llama.cpp's code paths.",
        "",
        "The notice in the ZIP:",
        "",
        text,
    ]
    (args.out / "BUILD-INFO.txt").write_text("\n".join(info), encoding="utf-8")
    print("\n".join(info[:7]))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
