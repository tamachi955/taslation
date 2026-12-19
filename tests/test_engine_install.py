"""The translation program's install (setup_models.py --engine, `install_engine`): the release the pin file names
(engine-pin.json, the one place its tag, variants, files, sizes and SHA-256 are written), each file checked before
anything is unpacked, unpacked into a folder of its own, the programs TASlation never runs left out, a stamp of the
release and variant written, and put in place as ``<app>\\engine`` only when complete; update.ps1's way back (the
engine replaced kept in ``.previous\\engine``); nothing half done after a failure or a stop. A fake release on a fake
server: nothing is downloaded."""

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import os
import re
import subprocess
import threading
import urllib.error
import zipfile
from pathlib import Path

import pytest

from taslation import llama_server
from taslation import translator_install as ti

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("setup_models_engine", ROOT / "setup_models.py")
setup_models = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(setup_models)

BASE = "https://example.invalid/releases/download/b1/"


class _Answer(io.BytesIO):
    status = 200

    def __init__(self, data: bytes):
        super().__init__(data)
        self.headers = {"Content-Length": str(len(data))}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def _zip(path: Path, files: dict[str, bytes]) -> bytes:
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return path.read_bytes()


# what a release's archives hold (the real ones: about 25 programs, the DLLs, the licence files)
CPU_FILES = {"llama-server.exe": b"MZ server", "llama-cli.exe": b"MZ cli", "rpc-server.exe": b"MZ rpc",
             "llama.dll": b"dll", "ggml.dll": b"dll", "ggml-cpu-haswell.dll": b"dll", "LICENSE-LLVM-OpenMP": b"lic"}
CUDA_FILES = {**{k: v for k, v in CPU_FILES.items() if k != "ggml-cpu-haswell.dll"}, "ggml-cuda.dll": b"cuda"}
CUDART_FILES = {"cudart64_13.dll": b"rt", "cublas64_13.dll": b"blas"}
VULKAN_FILES = {**{k: v for k, v in CPU_FILES.items() if k != "ggml-cpu-haswell.dll"}, "ggml-cpu-x64.dll": b"dll",
                "ggml-vulkan.dll": b"vulkan"}


@pytest.fixture
def release(tmp_path, monkeypatch):
    """A fake release: its archives on a fake server, a pin file naming them in an app folder of its own."""
    store = tmp_path / "release"
    store.mkdir()
    archives = {"llama-b1-bin-win-cpu-x64.zip": _zip(store / "cpu.zip", CPU_FILES),
                "llama-b1-bin-win-cuda-x64.zip": _zip(store / "cuda.zip", CUDA_FILES),
                "cudart-llama-bin-win-cuda-x64.zip": _zip(store / "cudart.zip", CUDART_FILES),
                "llama-b1-bin-win-vulkan-x64.zip": _zip(store / "vulkan.zip", VULKAN_FILES)}

    def item(name):
        return {"file": name, "bytes": len(archives[name]), "sha256": hashlib.sha256(archives[name]).hexdigest()}

    pin = {"tag": "b1", "base_url": BASE,
           "variants": {"cpu": [item("llama-b1-bin-win-cpu-x64.zip")],
                        "cuda": [item("llama-b1-bin-win-cuda-x64.zip"), item("cudart-llama-bin-win-cuda-x64.zip")],
                        "vulkan": [item("llama-b1-bin-win-vulkan-x64.zip")]}}
    app = tmp_path / "app"
    app.mkdir()
    (app / setup_models.ENGINE_PIN).write_text(json.dumps(pin), "utf-8")
    asked: list[str] = []
    served = {BASE + name: data for name, data in archives.items()}

    def urlopen(request, timeout=None):
        url = getattr(request, "full_url", request)
        asked.append(url)
        if url not in served:
            raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)
        return _Answer(served[url])

    monkeypatch.setattr(setup_models.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(setup_models, "RETRY_WAIT_S", 0.0)
    monkeypatch.setattr(ti, "free_gb", lambda path: 999.0)

    class Release:
        pass

    r = Release()
    r.app, r.pin, r.asked, r.served, r.archives = app, pin, asked, served, archives
    r.engine = app / llama_server.ENGINE_FOLDER

    def write_pin():
        (app / setup_models.ENGINE_PIN).write_text(json.dumps(r.pin), "utf-8")

    r.write_pin = write_pin
    return r


def _names(folder: Path) -> list[str]:
    return sorted(p.name for p in folder.iterdir())


# ---- the pin file


def test_the_pin_file_of_the_checkout_is_read_and_names_every_variant():
    pin = setup_models.read_engine_pin(ROOT / "engine-pin.json")
    assert set(setup_models.ENGINE_VARIANTS) == {"cpu", "cuda", "vulkan"}
    # Windows' builds since 2.13.0: the Vulkan build for every GPU, else the CPU build (no CUDA build: Linux keeps its)
    assert set(pin["variants"]) == set(pin["disk_bytes"]) == {"cpu", "vulkan"}
    assert "cuda" in pin["systems"]["linux-x64"]["variants"]
    assert pin["base_url"] == f"https://github.com/ggml-org/llama.cpp/releases/download/{pin['tag']}/"
    for files in pin["variants"].values():
        for item in files:
            assert item["file"].endswith(".zip") and item["bytes"] > 1_000_000
            assert re.fullmatch(r"[0-9a-f]{64}", item["sha256"])
            assert pin["tag"] in item["file"]
    # the Vulkan build is one archive of the same release (its DLLs, the CPU backends among them, and the server)
    assert [i["file"] for i in pin["variants"]["vulkan"]] == [f"llama-{pin['tag']}-bin-win-vulkan-x64.zip"]


def test_the_pin_file_is_ascii_with_lf_line_ends():
    data = (ROOT / "engine-pin.json").read_bytes()
    assert data.isascii() and b"\r" not in data and data.endswith(b"\n")


# TASlation's build of one file of the release (.github/workflows/engine-vulkan.yml and its folder, installed since
# 2.13.0; tests/test_engine_vulkan.py) names the release as it was built from it: moving the pin means building it
# again; so does the CUDA build for Turing GPUs (.github/workflows/engine-tu11x.yml and its folder, installed no
# more, with the official CUDA package it is compared against), which tests/test_engine_build.py holds to
# (test_the_build_moves_with_the_engine_pin)
BUILT_FROM_THE_RELEASE = (".github/engine-tu11x/", ".github/workflows/engine-tu11x.yml", ".github/engine-vulkan/",
                          ".github/workflows/engine-vulkan.yml")


def test_the_release_and_the_cuda_version_are_written_nowhere_else():
    """Swapping the release is an edit of engine-pin.json alone - and TASlation's build made again from the new
    release (`BUILT_FROM_THE_RELEASE`) -: no other tracked file names the tag or the CUDA version of the archives
    (tests compare against the file, docs say "the release engine-pin.json names")."""
    pin = setup_models.read_engine_pin(ROOT / "engine-pin.json")
    cuda = re.search(r"cuda-(\d+\.\d+)", pin["systems"]["linux-x64"]["variants"]["cuda"][0]["file"]).group(1)
    named = re.compile(rf"cuda[ _-]?v?{re.escape(cuda)}", re.IGNORECASE)
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    found = []
    for name in tracked:
        path = ROOT / name
        if name == "engine-pin.json" or name.startswith(BUILT_FROM_THE_RELEASE):
            continue
        if path.suffix.lower() not in (".py", ".ps1", ".cmd", ".json", ".yml", ".md", ".toml", ".txt"):
            continue
        try:
            text = path.read_text("utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if pin["tag"] in text or named.search(text):
            found.append(name)
    assert found == []


@pytest.mark.parametrize("change", [
    {"tag": ""}, {"base_url": "http://example.invalid/"}, {"base_url": "https://example.invalid"},
    {"variants": {}}, {"variants": {"cpu": []}},
    {"variants": {"cpu": [{"file": "a/b.zip", "bytes": 1, "sha256": "0" * 64}]}},
    {"variants": {"cpu": [{"file": "b.zip", "bytes": 0, "sha256": "0" * 64}]}},
    {"variants": {"cpu": [{"file": "b.zip", "bytes": 1, "sha256": "0"}]}},
    {"disk_bytes": [67000000]}, {"disk_bytes": {"cpu": 0}}, {"disk_bytes": {"cpu": "67000000"}},
    {"disk_bytes": {"cpu": True}}, {"disk_bytes": {"arm": 67000000}},
])
def test_a_pin_file_that_is_not_whole_is_refused(release, change, capsys):
    release.pin.update(change)
    release.write_pin()
    assert setup_models.install_engine("cpu", release.app) == 1
    assert "pin file cannot be read" in capsys.readouterr().out and release.asked == []


# ---- the install


def test_the_cpu_variant_is_downloaded_checked_unpacked_pruned_and_stamped(release, capsys):
    assert setup_models.install_engine("cpu", release.app) == 0
    assert release.asked == [BASE + "llama-b1-bin-win-cpu-x64.zip"]
    assert _names(release.engine) == sorted(["llama-server.exe", "llama.dll", "ggml.dll", "ggml-cpu-haswell.dll",
                                             "LICENSE-LLVM-OpenMP", setup_models.ENGINE_STAMP])
    stamp = setup_models.engine_stamp(release.engine)
    assert (stamp["tag"], stamp["variant"], stamp["files"]) == ("b1", "cpu", ["llama-b1-bin-win-cpu-x64.zip"])
    assert llama_server.find_engine(release.app) == release.engine / "llama-server.exe"
    # nothing of the work is left beside it
    assert _names(release.app) == sorted([setup_models.ENGINE_PIN, llama_server.ENGINE_FOLDER])
    out = capsys.readouterr().out
    assert "Left out 2 programs TASlation never runs: llama-cli.exe, rpc-server.exe" in out
    assert "The translation program (llama.cpp b1, cpu) is installed." in out


def test_the_cuda_variant_brings_both_archives_together(release):
    assert setup_models.install_engine("cuda", release.app) == 0
    assert release.asked == [BASE + "llama-b1-bin-win-cuda-x64.zip", BASE + "cudart-llama-bin-win-cuda-x64.zip"]
    assert {"ggml-cuda.dll", "cudart64_13.dll", "cublas64_13.dll", "llama-server.exe"} <= set(_names(release.engine))
    assert llama_server.find_backend(release.engine / "llama-server.exe") == release.engine / "ggml-cuda.dll"
    assert setup_models.engine_stamp(release.engine)["variant"] == "cuda"


def test_the_vulkan_variant_comes_with_its_backend(release, capsys):
    assert setup_models.install_engine("vulkan", release.app) == 0
    assert release.asked == [BASE + "llama-b1-bin-win-vulkan-x64.zip"]
    assert {"ggml-vulkan.dll", "ggml-cpu-x64.dll", "llama-server.exe"} <= set(_names(release.engine))
    assert setup_models.engine_backend(release.engine, "vulkan") == release.engine / "ggml-vulkan.dll"
    assert setup_models.engine_stamp(release.engine)["variant"] == "vulkan"
    assert "The translation program (llama.cpp b1, vulkan) is installed." in capsys.readouterr().out


@pytest.mark.parametrize("there, wanted, kept", [
    ("cuda", "cpu", True), ("vulkan", "cpu", True), ("cuda", "vulkan", False), ("vulkan", "cuda", False),
    ("cpu", "vulkan", False),
])
def test_a_gpu_build_serves_where_the_cpu_build_is_wanted_and_never_for_the_other_gpu(release, capsys, there, wanted,
                                                                                       kept):
    assert setup_models.install_engine(there, release.app) == 0
    release.asked.clear()
    capsys.readouterr()
    assert setup_models.install_engine(wanted, release.app) == 0
    assert (release.asked == []) == kept
    assert setup_models.engine_stamp(release.engine)["variant"] == (there if kept else wanted)
    if kept:
        assert (f"The translation program (llama.cpp b1, {there}) is already installed; it runs on the processor too."
                in capsys.readouterr().out)


@pytest.mark.parametrize("wanted", ["vulkan", "cpu"])
def test_an_engine_of_a_build_the_pin_no_longer_names_is_replaced_and_deleted(release, capsys, wanted):
    """Windows' CUDA build, which the pin names no more since 2.13.0: an engine of it serves nowhere - not even where
    the CPU build is wanted - and is replaced; without a way back asked for (install.ps1 asks none for it, also in
    update.ps1's run) its files are deleted, nothing of it left beside the new engine."""
    assert setup_models.install_engine("cuda", release.app) == 0
    release.pin["variants"].pop("cuda")
    release.write_pin()
    release.asked.clear()
    assert setup_models.install_engine(wanted, release.app) == 0
    assert release.asked == [BASE + f"llama-b1-bin-win-{wanted}-x64.zip"]
    assert setup_models.engine_stamp(release.engine)["variant"] == wanted
    assert not {"ggml-cuda.dll", "cudart64_13.dll", "cublas64_13.dll"} & set(_names(release.engine))
    assert _names(release.app) == sorted([setup_models.ENGINE_PIN, llama_server.ENGINE_FOLDER])
    assert not setup_models.engine_serves("cuda", "cpu", release.pin["variants"])
    assert setup_models.engine_serves("vulkan", "cpu", release.pin["variants"])


def test_the_window_reads_the_stamp_and_the_pin_the_installer_wrote(release):
    """The System page's readers (`llama_server.installed_release`, `pinned_release`, `backend_cuda`: the app never
    imports setup_models.py) read the files as the installer writes them, by the same names."""
    assert (llama_server.STAMP_FILE, llama_server.PIN_FILE) == (setup_models.ENGINE_STAMP, setup_models.ENGINE_PIN)
    assert setup_models.install_engine("cuda", release.app) == 0
    exe = llama_server.find_engine(release.app)
    assert llama_server.installed_release(exe, release.app) == ("b1", "cuda")
    assert llama_server.pinned_release(release.app) == "b1"
    assert llama_server.backend_cuda(llama_server.find_backend(exe)) == "13"  # (cudart64_13.dll, cublas64_13.dll)


def test_the_pinned_release_in_its_variant_is_left_as_it_is(release, capsys):
    assert setup_models.install_engine("cpu", release.app) == 0
    release.asked.clear()
    assert setup_models.install_engine("cpu", release.app) == 0
    assert release.asked == [] and "is already installed" in capsys.readouterr().out


@pytest.mark.parametrize("how", ["variant", "tag", "no stamp"])
def test_another_variant_or_release_replaces_the_engine_and_deletes_the_old(release, how):
    assert setup_models.install_engine("cpu", release.app) == 0
    if how == "tag":
        release.pin["tag"] = "b2"
        release.write_pin()
    elif how == "no stamp":
        (release.engine / setup_models.ENGINE_STAMP).unlink()
    assert setup_models.install_engine("cuda" if how == "variant" else "cpu", release.app) == 0
    assert ("ggml-cuda.dll" in _names(release.engine)) == (how == "variant")
    assert not (release.app / setup_models.ENGINE_OLD).exists()


def test_update_keeps_the_engine_it_replaces_for_its_way_back(release):
    """update.ps1's run (``--engine-keep <app>\\.previous\\engine``): the engine there moves there, whole."""
    assert setup_models.install_engine("cpu", release.app) == 0
    keep = release.app / ".previous" / "engine"
    assert setup_models.install_engine("cuda", release.app, keep_previous=keep) == 0
    assert setup_models.engine_stamp(keep)["variant"] == "cpu" and (keep / "llama-server.exe").is_file()
    assert setup_models.engine_stamp(release.engine)["variant"] == "cuda"


def test_a_way_back_already_kept_is_not_overwritten(release):
    """(update.ps1 keeps the engine of the version it updates from; a second install in the same update must not put
    a newer one in its place)"""
    assert setup_models.install_engine("cpu", release.app) == 0
    keep = release.app / ".previous" / "engine"
    keep.mkdir(parents=True)
    (keep / "marker").write_text("the version before", "utf-8")
    assert setup_models.install_engine("cuda", release.app, keep_previous=keep) == 0
    assert _names(keep) == ["marker"] and not (release.app / setup_models.ENGINE_OLD).exists()


def test_the_command_line_installs_only_the_engine(release, monkeypatch):
    monkeypatch.setattr(setup_models, "download_ocr", lambda *a: pytest.fail("OCR models fetched"))
    monkeypatch.setattr(setup_models, "install_translator", lambda *a, **k: pytest.fail("a translation model fetched"))
    keep = release.app / ".previous" / "engine"
    assert setup_models.main(["--engine", "cpu", "--brief", "--keep-partial", "--app-dir", str(release.app)]) == 0
    assert setup_models.main(["--engine", "cuda", "--app-dir", str(release.app), "--engine-keep", str(keep)]) == 0
    assert setup_models.engine_stamp(keep)["variant"] == "cpu"


def test_install_ps1_s_run_in_japanese_says_its_lines_in_japanese(release, monkeypatch, capsys):
    """install.ps1 passes --texts and --language in a language other than English: the lines of the engine's install
    come in it; without them, in English as before."""
    monkeypatch.setattr(setup_models, "_texts", {})  # (put back after the test: main sets it for each run)
    texts = ["--texts", str(ROOT / "installer-texts.json"), "--language", "ja"]
    brief = ["--engine", "cpu", "--brief", "--keep-partial", "--app-dir", str(release.app)]
    assert setup_models.main(brief + texts) == 0
    assert capsys.readouterr().out.splitlines() == [
        "llama-b1-bin-win-cpu-x64.zip（0 MB）を llama.cpp のリリース b1 からダウンロードしています...",
        "翻訳プログラム（llama.cpp b1、cpu）をインストールしました。"]
    assert setup_models.main(brief + texts) == 0
    assert capsys.readouterr().out.splitlines() == ["翻訳プログラム（llama.cpp b1、cpu）はインストール済みです。"]
    assert setup_models.main(brief) == 0
    assert capsys.readouterr().out.splitlines() == ["The translation program (llama.cpp b1, cpu) is already installed."]
    release.pin["variants"].pop("cuda")
    release.write_pin()
    assert setup_models.main(["--engine", "cuda", "--brief", "--app-dir", str(release.app)]) == 1
    english = "The translation program was not installed: engine-pin.json has no variant 'cuda'."
    assert capsys.readouterr().out.splitlines() == [english]
    assert setup_models.main(["--engine", "cuda", "--brief", "--app-dir", str(release.app)] + texts) == 1
    japanese = "翻訳プログラムをインストールできませんでした。engine-pin.json に種類 'cuda' がありません。"
    assert capsys.readouterr().out.splitlines() == [japanese]


def test_an_unknown_variant_is_refused(release, capsys):
    assert setup_models.install_engine("metal", release.app) == 1
    assert "has no variant 'metal'" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        setup_models.main(["--engine", "metal", "--app-dir", str(release.app)])
    # (and the command line takes the three builds)
    assert setup_models.main(["--engine", "vulkan", "--app-dir", str(release.app)]) == 0


# ---- nothing half done


def test_an_archive_that_fails_its_checksum_unpacks_nothing(release, capsys):
    release.pin["variants"]["cpu"][0]["sha256"] = "0" * 64
    release.write_pin()
    assert setup_models.install_engine("cpu", release.app) == 1
    assert "failed its checksum" in capsys.readouterr().out
    assert _names(release.app) == [setup_models.ENGINE_PIN]


def test_a_cuda_archive_that_fails_leaves_the_engine_there_as_it_was(release):
    assert setup_models.install_engine("cpu", release.app) == 0
    release.pin["variants"]["cuda"][1]["bytes"] += 1
    release.write_pin()
    assert setup_models.install_engine("cuda", release.app) == 1
    assert setup_models.engine_stamp(release.engine)["variant"] == "cpu"
    assert not (release.app / setup_models.ENGINE_NEW).exists()


def test_install_ps1_s_attempts_keep_what_came_and_the_next_one_goes_on(release, monkeypatch, capsys):
    monkeypatch.setattr(setup_models, "RETRIES", 0)
    name = "cudart-llama-bin-win-cuda-x64.zip"
    data = release.served.pop(BASE + name)
    assert setup_models.install_engine("cuda", release.app, keep_partial=True) == ti.REFUSED  # (a 404 is a refusal)
    assert not (release.app / setup_models.ENGINE_DOWNLOADS).exists()  # a refused file comes on no next try
    release.served[BASE + name] = data
    real = setup_models.urllib.request.urlopen

    def drops(request, timeout=None):
        if request.full_url == BASE + name:
            raise ConnectionResetError("the connection broke off")
        return real(request, timeout)

    monkeypatch.setattr(setup_models.urllib.request, "urlopen", drops)
    assert setup_models.install_engine("cuda", release.app, keep_partial=True) == 1
    assert "What was downloaded is kept" in capsys.readouterr().out
    downloads = release.app / setup_models.ENGINE_DOWNLOADS
    assert _names(downloads) == ["llama-b1-bin-win-cuda-x64.zip"]  # the first archive, whole
    monkeypatch.setattr(setup_models.urllib.request, "urlopen", real)
    release.asked.clear()
    assert setup_models.install_engine("cuda", release.app, keep_partial=True) == 0
    assert release.asked == [BASE + name]  # the one whole already was not asked for again
    assert not downloads.exists()


def test_without_keep_partial_a_failure_leaves_no_downloads(release, monkeypatch):
    monkeypatch.setattr(setup_models, "RETRIES", 0)
    release.served[BASE + "cudart-llama-bin-win-cuda-x64.zip"] = b"short"
    assert setup_models.install_engine("cuda", release.app) == 1
    assert _names(release.app) == [setup_models.ENGINE_PIN]


def test_a_stop_leaves_nothing(release):
    cancel = threading.Event()
    cancel.set()
    assert setup_models.install_engine("cpu", release.app, keep_partial=True, cancel=cancel) == ti.CANCELLED
    assert _names(release.app) == [setup_models.ENGINE_PIN]


def test_too_little_disk_downloads_nothing(release, monkeypatch, capsys):
    monkeypatch.setattr(ti, "free_gb", lambda path: 0.0)
    assert setup_models.install_engine("cpu", release.app) == ti.NO_ROOM
    assert release.asked == [] and "Too little disk space" in capsys.readouterr().out


@pytest.mark.parametrize("free, installed", [(2.05, False), (2.15, True)])
def test_the_room_asked_for_is_the_downloads_and_what_the_build_takes_unpacked(release, monkeypatch, capsys, free,
                                                                                 installed):
    # the pin's disk_bytes (2 GB here) beside the downloads (a few hundred bytes), and 0.1 GB to spare
    release.pin["disk_bytes"] = {"cpu": 2_000_000_000}
    release.write_pin()
    monkeypatch.setattr(ti, "free_gb", lambda path: free)
    assert setup_models.install_engine("cpu", release.app) == (0 if installed else ti.NO_ROOM)
    if not installed:
        assert f"{free:.1f} GB free on" in capsys.readouterr().out and release.asked == []


def test_what_a_build_takes_on_disk_is_the_pin_s_figure_else_its_downloads_times_the_factor(release):
    downloads = sum(item["bytes"] for item in release.pin["variants"]["cuda"])
    assert setup_models.engine_disk_bytes(release.pin, "cuda") == round(downloads * setup_models.ENGINE_UNPACKED_FACTOR)
    release.pin["disk_bytes"] = {"cuda": 835_000_000}
    assert setup_models.engine_disk_bytes(release.pin, "cuda") == 835_000_000
    assert setup_models.engine_disk_bytes(release.pin, "cpu") == round(
        release.pin["variants"]["cpu"][0]["bytes"] * setup_models.ENGINE_UNPACKED_FACTOR)


def test_the_checkout_s_pin_says_what_each_build_takes_on_disk():
    """Measured on 2026-12-02 with the pinned release (CUDA's 796 MB after the pruning for 660 MB of downloads, the
    Vulkan build's 110 MB before it for 40 MB, the CPU build's 64 MB for 25 MB) and rounded up; measured again with
    each release (the pin's _about says so)."""
    pin = setup_models.read_engine_pin(ROOT / "engine-pin.json")
    assert set(pin["disk_bytes"]) == set(pin["variants"]) and "disk_bytes" in pin["_about"]
    for variant, size in pin["disk_bytes"].items():
        downloads = sum(item["bytes"] for item in pin["variants"][variant])
        # (each unpacks to more than its zips, and to less than the factor that stands in for a missing figure)
        assert downloads < size < downloads * setup_models.ENGINE_UNPACKED_FACTOR, variant


@pytest.mark.parametrize("bad", ["../outside.dll", "/abs.dll", "C:/drive.dll", "sub/../../up.dll"])
def test_an_archive_with_a_name_outside_its_folder_is_not_unpacked(release, tmp_path, bad):
    store = tmp_path / "bad"
    store.mkdir()
    data = _zip(store / "bad.zip", {**CPU_FILES, bad: b"x"})
    release.served[BASE + "llama-b1-bin-win-cpu-x64.zip"] = data
    release.pin["variants"]["cpu"][0].update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    release.write_pin()
    assert setup_models.install_engine("cpu", release.app) == 1
    assert not (tmp_path / "outside.dll").exists() and not (release.app / "up.dll").exists()
    assert _names(release.app) == [setup_models.ENGINE_PIN]


def test_a_release_without_the_server_or_the_gpu_backend_is_not_put_in_place(release, tmp_path, capsys):
    store = tmp_path / "other"
    store.mkdir()
    for variant, files, missing in (("cpu", {"llama-cli.exe": b"MZ"}, "llama-server.exe"),
                                    ("cuda", {"llama-server.exe": b"MZ"}, "ggml-cuda.dll"),
                                    ("vulkan", {"llama-server.exe": b"MZ", "ggml-cuda.dll": b"x"}, "ggml-vulkan.dll")):
        data = _zip(store / f"{variant}.zip", files)
        item = release.pin["variants"][variant][0]
        release.served[BASE + item["file"]] = data
        item.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        release.write_pin()
        assert setup_models.install_engine(variant, release.app) == 1
        assert missing in capsys.readouterr().out and not release.engine.exists()


def test_an_engine_in_use_is_said_and_left_in_place(release, monkeypatch, capsys):
    """(Windows moves no folder a running program was started from: the move is refused here as it would be there)"""
    assert setup_models.install_engine("cpu", release.app) == 0
    real = setup_models.os.replace

    def busy(src, dst):
        if Path(src) == release.engine:
            raise PermissionError(13, "Access is denied")
        return real(src, dst)

    monkeypatch.setattr(setup_models.os, "replace", busy)
    assert setup_models.install_engine("cuda", release.app, keep_partial=True) == 1
    out = capsys.readouterr().out
    assert "is in use" in out and "close TASlation" in out
    assert setup_models.engine_stamp(release.engine)["variant"] == "cpu"
    assert not (release.app / setup_models.ENGINE_DOWNLOADS).exists()  # (no next try would help: not kept)


def test_on_macos_the_release_s_files_lose_the_quarantine_mark_before_they_are_put_in_place(release, monkeypatch,
                                                                                            capsys):
    """(macOS, `setup_models.unquarantine`) The files unpacked from the checked archives - those left after the
    pruning, in the folder they are unpacked into - lose macOS's quarantine mark where they carry it, before the engine
    is put in place, and the run names them; libSystem's functions stand in (tests/test_osys.py asks the real ones on
    macOS)."""
    taken = []

    class Lib:
        def getxattr(self, path, name, value, size, position, options):
            unpacked = os.path.basename(os.path.dirname(path)) == setup_models.ENGINE_NEW.encode()
            return 57 if unpacked and name == b"com.apple.quarantine" and path not in taken else -1

        def removexattr(self, path, name, options):
            taken.append(path)
            return 0

    monkeypatch.setattr(setup_models, "ON_MACOS", True)
    monkeypatch.setattr(setup_models, "_xattr_lib", Lib)
    assert setup_models.install_engine("cpu", release.app) == 0
    assert sorted(os.path.basename(p).decode() for p in taken) == sorted(
        ["llama-server.exe", "llama.dll", "ggml.dll", "ggml-cpu-haswell.dll", "LICENSE-LLVM-OpenMP"])
    assert "The quarantine mark taken off 5 of the release's files: " in capsys.readouterr().out
    assert _names(release.engine) == sorted(["llama-server.exe", "llama.dll", "ggml.dll", "ggml-cpu-haswell.dll",
                                             "LICENSE-LLVM-OpenMP", setup_models.ENGINE_STAMP])


def test_prune_keeps_the_server_the_libraries_and_the_licences(tmp_path):
    for name in ("llama-server.exe", "LLAMA-BENCH.EXE", "ggml.dll", "LICENSE-curl", "sub/llama-cli.exe"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_bytes(b"x")
    assert sorted(setup_models.prune_engine(tmp_path)) == ["LLAMA-BENCH.EXE", "llama-cli.exe"]
    assert _names(tmp_path) == ["LICENSE-curl", "ggml.dll", "llama-server.exe", "sub"]


# ---- --check


def test_check_says_what_the_engine_folder_holds_against_the_pin(release, capsys):
    setup_models.check_engine(release.app)
    assert "Translation program: not installed" in capsys.readouterr().out
    assert setup_models.install_engine("cpu", release.app) == 0
    capsys.readouterr()
    setup_models.check_engine(release.app)
    assert capsys.readouterr().out.strip() == "Translation program: llama.cpp b1 (cpu)"
    release.pin["tag"] = "b2"
    release.write_pin()
    setup_models.check_engine(release.app)
    assert "this version of TASlation names b2" in capsys.readouterr().out


def test_check_says_when_a_gpu_build_lacks_its_backend_or_is_unknown(release, capsys):
    assert setup_models.install_engine("vulkan", release.app) == 0
    capsys.readouterr()
    setup_models.check_engine(release.app)
    assert capsys.readouterr().out.strip() == "Translation program: llama.cpp b1 (vulkan)"
    (release.engine / "ggml-vulkan.dll").unlink()
    setup_models.check_engine(release.app)
    assert (capsys.readouterr().out.strip()
            == "Translation program: llama.cpp b1 (vulkan); its ggml-vulkan.dll is missing")
    stamp = setup_models.engine_stamp(release.engine)
    (release.engine / setup_models.ENGINE_STAMP).write_text(json.dumps({**stamp, "variant": "metal"}), "utf-8")
    setup_models.check_engine(release.app)
    assert "(metal); a build this version of TASlation does not know" in capsys.readouterr().out
