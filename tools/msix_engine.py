"""DEVELOPER TOOL: the ZIP of TASlation's ggml-vulkan.dll for the Store package (tools/build_msix.py --engine-zip), as
engine-pin.json's gpu_builds.vulkan names it, for .github/workflows/store-package.yml:

    python tools/msix_engine.py fetch --dest DIR [--repo OWNER/NAME]

The pin's address is that of an asset of TASlation's release of the version (attached by hand when it is published),
so a package built before it is published cannot download it from there. This takes the ZIP from the first of:

1. the pin's address (a published release's asset needs no token);
2. the artifact of a successful run of .github/workflows/engine-vulkan.yml in the repository (the artifact is named as
   the ZIP without .zip: pack.py's), newest first: each downloaded with GitHub's CLI (`gh`, GH_TOKEN with actions: read)
   and taken only where its ZIP is the pin's byte for byte.

Whatever the route, the ZIP is checked against the pin's size and SHA-256 (`build_msix.zip_problem`) and nothing else is
taken; tools/build_msix.py checks it again, and setup_models.py checks it and its DLL (dll_sha256) once more as it puts
it into the engine. A pin that still holds placeholders for the build stops it at once, plainly
(`build_msix.package_build`): no package is ever built with an unchecked DLL. Exit code 0 with DIR\\<the ZIP's name>;
1 otherwise, with why. Writes ``zip``, ``route`` and ``said`` to GITHUB_OUTPUT when that is set."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = "engine-vulkan.yml"
RUNS_LOOKED_AT = 30  # the newest successful runs of WORKFLOW whose artifacts are looked at
DOWNLOADS_TRIED = 8  # artifacts downloaded at the most before giving up


def _build_msix():
    if "build_msix" not in sys.modules:
        path = Path(__file__).resolve().with_name("build_msix.py")
        spec = importlib.util.spec_from_file_location("build_msix", path)
        module = importlib.util.module_from_spec(spec)
        sys.modules["build_msix"] = module
        spec.loader.exec_module(module)
    return sys.modules["build_msix"]


bm = _build_msix()


class EngineError(Exception):
    """The ZIP could not be had: why."""


def pinned(pin_path: Path | None = None) -> dict:
    """The pin's build of the package's engine (`build_msix.package_build`); EngineError, said plainly, otherwise."""
    try:
        data = json.loads(Path(pin_path or ROOT / bm.PIN_FILE).read_text("utf-8"))
        return bm.package_build(data)
    except (OSError, ValueError, bm.BuildError) as e:
        raise EngineError(str(e)) from e


def artifact_name(build: dict) -> str:
    """The name of engine-vulkan.yml's artifact that holds the build's ZIP: the ZIP's name without .zip."""
    return build["file"].removesuffix(".zip")


def from_url(build: dict, dest: Path, opener: Callable | None = None) -> tuple[Path | None, str]:
    """The ZIP downloaded from the pin's address into *dest*, checked; (None, why) where it is not there or not it."""
    opener = opener or urllib.request.urlopen
    target = dest / build["file"]
    part = target.with_name(target.name + ".part")
    try:
        with opener(urllib.request.Request(build["url"], headers={"User-Agent": "taslation-msix-build"}),
                    timeout=300) as r, open(part, "wb") as f:
            got = 0
            for chunk in iter(lambda: r.read(1 << 20), b""):
                got += len(chunk)
                if got > build["bytes"]:
                    break
                f.write(chunk)
    except (OSError, ValueError) as e:  # (urllib's HTTPError and URLError among them)
        part.unlink(missing_ok=True)
        return None, f"{build['url']}: not downloaded ({e})"
    wrong = bm.zip_problem(part, build)
    if wrong:
        part.unlink(missing_ok=True)
        return None, f"{build['url']}: {wrong}"
    target.unlink(missing_ok=True)
    part.rename(target)
    return target, f"the pin's address, {build['url']}"


def _gh(args: list[str]) -> str:
    r = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise EngineError(f"gh {' '.join(args[:3])}: {(r.stderr or r.stdout).strip()[-300:]}")
    return r.stdout


def from_artifacts(build: dict, dest: Path, repo: str, gh: Callable[[list[str]], str] = _gh) -> tuple[Path | None, str]:
    """The ZIP taken from the artifact of a successful engine-vulkan.yml run of *repo*, newest first, the first whose
    ZIP is the pin's byte for byte (`build_msix.zip_problem`); (None, why) where none is."""
    name = artifact_name(build)
    runs = json.loads(gh(["api", f"repos/{repo}/actions/workflows/{WORKFLOW}/runs?status=success"
                                  f"&per_page={RUNS_LOOKED_AT}"])).get("workflow_runs") or []
    tried: list[str] = []
    for run in runs:
        if len(tried) >= DOWNLOADS_TRIED:
            break
        artifacts = json.loads(gh(["api", f"repos/{repo}/actions/runs/{run['id']}/artifacts?per_page=100"]))
        if not any(a.get("name") == name and not a.get("expired") for a in artifacts.get("artifacts") or []):
            continue
        with tempfile.TemporaryDirectory(dir=dest) as scratch:
            try:
                gh(["run", "download", str(run["id"]), "--repo", repo, "--name", name, "--dir", scratch])
            except EngineError as e:
                tried.append(f"run {run['id']}: {e}")
                continue
            found = Path(scratch) / build["file"]
            wrong = bm.zip_problem(found, build)
            if wrong:
                tried.append(f"run {run['id']} ({run.get('head_branch')}, {str(run.get('head_sha'))[:8]}): {wrong}")
                continue
            target = dest / build["file"]
            target.unlink(missing_ok=True)
            shutil.move(str(found), target)
        return target, (f"the artifact {name} of {WORKFLOW}'s run {run['id']} (branch {run.get('head_branch')}, commit "
                        f"{str(run.get('head_sha'))[:8]})")
    return None, (f"no successful run of {WORKFLOW} among the newest {len(runs)} has the artifact {name} with the "
                  "pin's ZIP" + (": " + "; ".join(tried) if tried else ""))


def fetch(dest: Path, repo: str, pin_path: Path | None = None, opener: Callable | None = None,
          gh: Callable[[list[str]], str] = _gh) -> tuple[Path, str]:
    """The pin's ZIP in *dest* (made) and the route it came by; EngineError with every route's why otherwise."""
    build = pinned(pin_path)
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    got, said = from_url(build, dest, opener)
    if got is not None:
        return got, said
    whys = [said]
    if repo:
        try:
            got, said = from_artifacts(build, dest, repo, gh)
        except (EngineError, OSError, ValueError, KeyError) as e:
            got, said = None, f"the artifacts of {WORKFLOW}: {e}"
        if got is not None:
            return got, said
        whys.append(said)
    raise EngineError(f"the ZIP {build['file']} (SHA-256 {build['sha256']}) was not found: " + "; ".join(whys))


def _output(**values: str) -> None:
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            for key, value in values.items():
                f.write(f"{key}={value}\n")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="The ZIP of TASlation's ggml-vulkan.dll for the Store package")
    sub = ap.add_subparsers(dest="command", required=True)
    f = sub.add_parser("fetch", help="the pin's ZIP from its address or from an artifact of engine-vulkan.yml")
    f.add_argument("--dest", type=Path, required=True)
    f.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", ""),
                   help="OWNER/NAME whose engine-vulkan.yml runs are looked at (default: GITHUB_REPOSITORY)")
    args = ap.parse_args(argv)
    try:
        path, said = fetch(args.dest, args.repo)
    except EngineError as e:
        print(f"::error title=The engine's ZIP::{str(e).splitlines()[0]}")
        print(f"Not found: {e}", file=sys.stderr)
        _output(zip="", route="", said=str(e).splitlines()[0])
        return 1
    print(f"{path}: {said}; its size and SHA-256 are the pin's")
    _output(zip=str(path), route="url" if said.startswith("the pin's address") else "artifact", said=said)
    return 0


if __name__ == "__main__":
    sys.exit(main())
