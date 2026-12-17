"""The file TASlation's installer downloads for a Turing GPU without tensor cores (.github/workflows/engine-tu11x.yml):
a ZIP of ggml-cuda.dll as build.ps1 built it, llama.cpp's licence text (MIT) and TASLATION-BUILD.txt, the notice that
says that this DLL is a modified build, made by TASlation, what was changed and from what it was built. Written the
same way each time (the entries in one order, one time stamp, one compression), so that two builds of the same bytes
give the same ZIP. Beside it BUILD-INFO.txt, the build's record for the artifact: the notice's facts and the SHA-256
of every file.

    python pack.py --work C:\\tu11x --out <folder> --tag <release> --commit <id> --tree <id>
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
sys.path.insert(0, str(HERE))
import pe  # noqa: E402

DLL = "ggml-cuda.dll"
LICENCE = "LICENSE-llama.cpp.txt"
NOTICE = "TASLATION-BUILD.txt"
REPOSITORY = "https://github.com/tamachi955/taslation"
ZIP_TIME = (2026, 1, 1, 0, 0, 0)  # every entry's time stamp: none of the build's own


def zip_name(tag: str) -> str:
    """The file's name: TASlation's, llama.cpp's release, the GPUs it is for."""
    return f"taslation-ggml-cuda-{tag}-tu11x.zip"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def notice(tag: str, commit: str, tree: str, patch: bytes, tools: list[str], cuda: dict, dll: bytes) -> str:
    image = pe.read(dll)
    parts = ", ".join(f"{c['name']} {c['version']}" for c in cuda["components"])
    return "\n".join([
        "ggml-cuda.dll in this folder is a MODIFIED BUILD of llama.cpp's CUDA backend, made by TASlation",
        f"({REPOSITORY}). It is not llama.cpp's official build, and llama.cpp's authors did not make or check it.",
        "",
        "TASlation's installer puts it in the place of the official ggml-cuda.dll of the llama.cpp release it",
        "installs, on a Windows computer whose NVIDIA GPUs are all Turing GPUs without tensor cores (GeForce GTX 16xx,",
        "MX450, MX550, T400, T600, T1000); every other file of the translation program is llama.cpp's official one.",
        "",
        "What is changed (tu11x.patch): on a GPU with compute capability 7.5 and at most 24 multiprocessors, and on no",
        "other, the quantized matrix multiplication runs with the dp4a kernels of Pascal in place of int8 tensor-core",
        "instructions, the matrix-vector kernel serves at most 6 columns (llama.cpp: 8), and FlashAttention runs its",
        "FP16 tile kernel in place of the tensor-core one. No environment variable, no setting; every other GPU runs",
        "llama.cpp's code unchanged.",
        "",
        f"Source: llama.cpp {tag}, https://github.com/ggml-org/llama.cpp commit {commit} (tree {tree}),",
        f"with tu11x.patch, SHA-256 {sha256(patch)} ({REPOSITORY}/blob/{os.environ.get('GITHUB_SHA', '-')}/.github/"
        "engine-tu11x/tu11x.patch).",
        f"Built by: {REPOSITORY}/actions/runs/{os.environ.get('GITHUB_RUN_ID', '-')} (.github/workflows/engine-tu11x.yml"
        f" at {os.environ.get('GITHUB_SHA', '-')}), {os.environ.get('ImageOS', '')} {os.environ.get('ImageVersion', '')}"
        .rstrip() + ".",
        *tools,
        f"CUDA {cuda['toolkit']} from NVIDIA's redist: {parts}.",
        "Machine code for compute capability 7.5 (sm_75) and its PTX (compute_75), which the driver compiles for a",
        "later GPU.",
        f"ggml-cuda.dll: {len(dll):,} bytes, SHA-256 {sha256(dll)}, linker {image.linker[0]}.{image.linker[1]}.",
        "",
        "Licence: MIT. LICENSE-llama.cpp.txt is llama.cpp's licence text, unchanged; TASlation's changes are MIT as",
        "well (TASlation's own LICENSE). As llama.cpp's own build of this file does, ggml-cuda.dll holds NVIDIA's",
        "CUDA runtime linked in statically (cudart_static.lib, distributable in an application under NVIDIA's CUDA",
        "licence, its Attachment A; NVIDIA's terms apply to that part, not MIT) and uses the cuBLAS libraries of",
        "llama.cpp's official package beside it.",
        "",
    ])


def write_zip(path: Path, entries: list[tuple[str, bytes]]) -> None:
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in entries:
            info = zipfile.ZipInfo(name, ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            info.create_system = 0  # (made on Windows: the same field whichever Python writes it)
            zf.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--tree", required=True)
    args = ap.parse_args(argv)
    dll = (args.work / "build" / "bin" / "Release" / DLL).read_bytes()
    licence = (args.work / "llama.cpp" / "LICENSE").read_bytes()
    patch = (HERE / "tu11x.patch").read_bytes()
    cuda = json.loads((HERE / "cuda-windows-x86_64.json").read_text("utf-8"))
    tools = (args.work / "logs" / "tools.txt").read_text("utf-8-sig").splitlines()
    text = notice(args.tag, args.commit, args.tree, patch, [t.strip() + "." for t in tools if t.strip()], cuda, dll)
    args.out.mkdir(parents=True, exist_ok=True)
    name = zip_name(args.tag)
    archive = args.out / name
    write_zip(archive, [(DLL, dll), (LICENCE, licence), (NOTICE, text.encode("utf-8"))])
    data = archive.read_bytes()
    info = [f"file: {name}", f"bytes: {len(data)}", f"sha256: {sha256(data)}", f"dll_bytes: {len(dll)}",
            f"dll_sha256: {sha256(dll)}", f"llama.cpp: {args.tag} {args.commit} (tree {args.tree})",
            f"patch_sha256: {sha256(patch)}", "", "The notice in the ZIP:", "", text]
    (args.out / "BUILD-INFO.txt").write_text("\n".join(info), encoding="utf-8")
    print("\n".join(info[:7]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
