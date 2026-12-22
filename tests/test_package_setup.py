"""An installed package's first start (TRIAL, `taslation.packaged`): where its models go, what its setup window
downloads (`taslation.package_setup`, setup_models.py --package-setup against a small server on this machine), and
the texts it says in place of install.cmd's - and, on the other side, that without the package's marker nothing of it
changes: no path, no text, no window."""
from __future__ import annotations

import dataclasses
import hashlib
import importlib
import importlib.util
import inspect
import re
import string
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest
from fake_engine import install_model

from taslation import cli, config, messages, notice, osys, package_setup, packaged, systemtexts
from taslation import translator_install as tinstall
from taslation.config import OCR_MODELS, Settings
from taslation.i18n import CATALOGS, UI_LANGUAGES
from taslation.locales.features import package_setup as package_texts
from taslation.message_texts import LANGUAGES as MESSAGE_LANGUAGES
from taslation.message_texts import catalog
from taslation.translate.models import PLAMO, QWEN, model_path

ROOT = Path(__file__).resolve().parent.parent
TEXT_LANGUAGES = [lang for lang in UI_LANGUAGES if lang != "en"]
INSTALLER_WORDS = re.compile(r"install\.cmd|update\.cmd|install\.ps1|install\.sh|setup_models|check_update|"
                             r"Check for updates", re.I)


# ---------------------------------------------------------------- the program folder, with or without the marker

@pytest.fixture
def program(tmp_path, monkeypatch):
    """The program's folder pointed at an empty one: no marker, as a checkout or an install.cmd installation has.
    Windows' package identity must not be asked there."""
    folder = tmp_path / "package" / "app"
    folder.mkdir(parents=True)
    monkeypatch.setattr(packaged, "ROOT", folder)

    def asked():
        raise AssertionError("the package identity was asked without the marker")

    monkeypatch.setattr(packaged, "current_package", asked)
    return folder


@pytest.fixture
def package(program, monkeypatch, tmp_path):
    """The same folder with the package's marker, inside the install folder of a package Windows names
    "TASlation.Trial_abc" (`packaged.current_package`, faked), %LOCALAPPDATA% a scratch folder."""
    (program / packaged.MARKER).write_text("trial\n", encoding="utf-8")
    monkeypatch.setattr(packaged, "current_package", lambda: ("TASlation.Trial_abc", program.parent))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    return program


def _no_models_env(monkeypatch):
    monkeypatch.delenv("TASLATION_MODELS_DIR", raising=False)
    monkeypatch.delenv("SELFTRANS_MODELS_DIR", raising=False)


def test_without_the_marker_the_models_folder_is_as_before(program, monkeypatch):
    _no_models_env(monkeypatch)
    assert config.default_models_dir() == config.REPO_DIR / "models"  # (a checkout: its own models folder)
    assert packaged.package_data_dir() is None


def test_in_a_package_the_models_go_to_its_own_data_folder(package, monkeypatch, tmp_path):
    _no_models_env(monkeypatch)
    data = tmp_path / "local" / "Packages" / "TASlation.Trial_abc" / "LocalCache" / "Local" / "TASlation"
    assert packaged.package_data_dir() == data
    assert config.default_models_dir() == data / "models"
    assert Settings().models_dir == data / "models"
    monkeypatch.setenv("TASLATION_MODELS_DIR", str(tmp_path / "mine"))  # (the variable still wins)
    assert config.default_models_dir() == tmp_path / "mine"


def test_an_identity_of_another_package_or_none_keeps_the_state_folder(package, monkeypatch, tmp_path):
    _no_models_env(monkeypatch)
    monkeypatch.setenv("TASLATION_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.setattr(packaged, "current_package", lambda: ("Other.App_xyz", tmp_path / "other"))
    assert packaged.package_data_dir() is None  # (started by another packaged program: its identity, not ours)
    assert config.default_models_dir() == tmp_path / "state" / "models"
    monkeypatch.setattr(packaged, "current_package", lambda: None)
    assert config.default_models_dir() == tmp_path / "state" / "models"


def test_this_process_has_no_package_identity():
    """(The real question to Windows: a test run is no package.)"""
    assert packaged.current_package() is None


def test_inside_compares_as_windows_does(tmp_path):
    assert packaged._inside(tmp_path / "a" / "b", tmp_path / "a")
    assert packaged._inside(tmp_path / "a", tmp_path / "a")
    assert not packaged._inside(tmp_path / "ab", tmp_path / "a")
    if sys.platform == "win32":
        assert packaged._inside(Path(str(tmp_path / "A" / "b").upper()), tmp_path / "a")


# ---------------------------------------------------------------- what is missing

def _settings(tmp_path, **kw) -> Settings:
    return Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models", **kw)


def _install_all(models_dir: Path, monkeypatch, translator=PLAMO) -> None:
    """The OCR models, the fonts and *translator* there as far as the program can tell (`fake_engine.install_model`)."""
    for model in OCR_MODELS:
        for name in model.required:
            path = models_dir / model.dirname / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"x")
    fonts = package_setup.fonts_dir(models_dir)
    fonts.mkdir(parents=True, exist_ok=True)
    for name, _size in package_setup.FONT_FILES:
        (fonts / name).write_bytes(b"x")
    if translator is not None:
        install_model(monkeypatch, models_dir, translator)


def test_without_the_marker_no_setup_window_and_no_look_at_the_models(program, tmp_path, monkeypatch):
    def looked(*_a, **_k):
        raise AssertionError("the models were looked at")

    monkeypatch.setattr(package_setup, "needs", looked)
    assert not package_setup.due(_settings(tmp_path), "English")


def test_a_fresh_package_needs_everything(package, tmp_path):
    settings = _settings(tmp_path)
    assert package_setup.due(settings, "English")
    needs = package_setup.needs(settings, "English")
    assert needs.ocr == OCR_MODELS and needs.fonts == tuple(name for name, _ in package_setup.FONT_FILES)
    assert needs.switch is not None and needs.switch.needed == PLAMO and needs.plamo_licence
    assert needs.total_bytes == (sum(m.mb for m in OCR_MODELS) * 1_000_000 + sum(package_setup.FONT_SIZES.values())
                                 + PLAMO.size_bytes)
    assert 2.0 < needs.download_gb < 3.0 and needs.room_gb == pytest.approx(needs.download_gb + tinstall.ROOM_SPARE_GB)
    turkish = package_setup.needs(settings, "Turkish")  # (Qwen: no licence to agree to)
    assert turkish.switch.needed == QWEN and not turkish.plamo_licence


def test_a_licence_agreed_before_is_not_asked_again(package, tmp_path):
    settings = _settings(tmp_path)
    tinstall.record_agreement(settings.state_dir, "window")
    assert not package_setup.needs(settings, "English").plamo_licence


def test_with_everything_there_nothing_is_due(package, tmp_path, monkeypatch):
    settings = _settings(tmp_path)
    _install_all(settings.models_dir, monkeypatch)
    assert not package_setup.due(settings, "English")
    assert package_setup.due(settings, "Turkish")  # (another language, another model)
    assert package_setup.needs(settings, "Turkish").switch.unneeded == PLAMO
    settings.translator_model = PLAMO.id  # (the setting names the model: the language does not choose)
    assert not package_setup.due(settings, "Turkish")


def test_what_an_earlier_try_left_counts(package, tmp_path):
    settings = _settings(tmp_path)
    models = settings.models_dir
    charspot = OCR_MODELS[0]
    (models / (charspot.dirname + ".part")).mkdir(parents=True)
    (models / (charspot.dirname + ".part") / "model.safetensors").write_bytes(b"x" * 1000)
    fonts = package_setup.fonts_dir(models)
    fonts.mkdir(parents=True)
    (fonts / "NotoSansJP[wght].ttf.part").write_bytes(b"x" * 500)
    gguf = model_path(PLAMO, models)
    gguf.parent.mkdir(parents=True)
    gguf.with_name(gguf.name + ".part").write_bytes(b"x" * 250)
    assert package_setup.needs(settings, "English").have == 1750


def test_the_fonts_are_those_setup_models_downloads():
    module = _load_setup_models()
    names = [path.name for _url, path in module.comic_downloads(Path("m")) + module.noto_downloads(Path("m"))]
    assert names == [name for name, _size in package_setup.FONT_FILES]


def test_too_little_room_is_seen_before_the_download(package, tmp_path, monkeypatch):
    monkeypatch.setattr(tinstall, "free_gb", lambda folder: 0.5)
    needs = package_setup.needs(_settings(tmp_path), "English")
    assert needs.free_gb == 0.5 and needs.too_little_room


def test_the_run_passes_an_agreement_only_when_it_was_given(tmp_path):
    def command(**kw):
        return package_setup.SetupRun("English", tmp_path / "m", tmp_path / "s", python="py", script=Path("s.py"),
                                      **kw).command()

    plain = command()
    assert plain[:6] == ["py", "-u", "s.py", "--package-setup", "English", "--progress"]
    assert "--agreed" not in plain and "--plamo-agreed" not in plain
    assert command(ocr_agreed=True)[-1] == "--agreed"
    assert command(plamo_agreed=True)[-2:] == ["--plamo-agreed", "window"]


FAKE_SCRIPT = """import sys
from pathlib import Path
models = Path(sys.argv[sys.argv.index("--models-dir") + 1])
part = models / "translators" / "x.part"
part.parent.mkdir(parents=True, exist_ok=True)
part.write_bytes(b"x")
print('@taslation {"phase": "download", "done": 1, "total": 2}', flush=True)
sys.exit(3)
"""


def test_the_setup_run_keeps_what_a_stopped_run_left(tmp_path, monkeypatch):
    """(A stand-in script that stops: the plain install removes what it left, the package's run keeps it.)"""
    script = tmp_path / "fake_setup.py"
    script.write_text(FAKE_SCRIPT, encoding="utf-8")
    removed = []
    monkeypatch.setattr(tinstall, "remove_leftovers", lambda *a, **k: removed.append(a))
    heard = []
    run = package_setup.SetupRun("English", tmp_path / "m", tmp_path / "s", python=sys.executable, script=script,
                                 on_progress=heard.append)
    assert run.run().state == "cancelled" and not removed
    assert heard == [{"phase": "download", "done": 1, "total": 2}]
    plain = tinstall.Installer("English", tmp_path / "m", tmp_path / "s", python=sys.executable, script=script)
    assert plain.run().state == "cancelled" and len(removed) == 1


# ---------------------------------------------------------------- setup_models.py --package-setup

def _load_setup_models():
    spec = importlib.util.spec_from_file_location("setup_models_package", ROOT / "setup_models.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.RETRY_WAIT_S = 0.0
    module.CHUNK = 4096
    return module


class Files(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, files: dict[str, bytes]):
        super().__init__(("127.0.0.1", 0), Handler)
        self.files = files
        self.asked: list[tuple[str, str | None]] = []
        self.drops: list[int] = []
        self.refuse: set[str] = set()

    def url(self, path: str) -> str:
        return f"http://127.0.0.1:{self.server_address[1]}/{path}"


class Handler(BaseHTTPRequestHandler):
    server: Files
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def do_GET(self):
        name = self.path.lstrip("/")
        wanted = self.headers.get("Range")
        self.server.asked.append((name, wanted))
        if name in self.server.refuse or name not in self.server.files:
            self.send_error(404)
            return
        data = self.server.files[name]
        start = int(wanted.split("=", 1)[1].split("-", 1)[0]) if wanted else 0
        self.send_response(206 if wanted else 200)
        if wanted:
            self.send_header("Content-Range", f"bytes {start}-{len(data) - 1}/{len(data)}")
        body = data[start:]
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Accept-Ranges", "bytes")
        self.end_headers()
        if self.server.drops and self.server.drops[0] < len(body):
            body = body[:self.server.drops.pop(0)]
            self.close_connection = True
        self.wfile.write(body)
        self.wfile.flush()


MODEL = bytes(range(256)) * 160  # 40,960 bytes


@pytest.fixture
def served(tmp_path, monkeypatch, capsys):
    """setup_models.py with the OCR models, two fonts and both translation models served by a small server on this
    machine (each file pinned to its checksum), its progress lines on; nothing else is reached."""
    sm = _load_setup_models()
    files: dict[str, bytes] = {}
    models = []
    for model in sm.OCR_MODELS:
        ours = {name: f"{model.dirname} {name}".encode() * 50 for name in (*model.required, *model.notices)}
        files.update({f"{model.dirname}/{name}": data for name, data in ours.items()})
        models.append(dataclasses.replace(model, sums=tuple((name, hashlib.sha256(data).hexdigest())
                                                            for name, data in ours.items()), sums_sha256=""))
    fonts = {"ComicNeue-Bold.ttf": b"comic" * 100, "NotoSansJP[wght].ttf": b"noto" * 300}
    files.update({f"fonts/{name}": data for name, data in fonts.items()})
    files["LICENSE/en"] = b"licence\n"
    files[PLAMO.file] = MODEL
    files[QWEN.file] = MODEL[::-1]
    server = Files(files)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    sm.OCR_MODELS = tuple(models)
    monkeypatch.setattr(sm, "_base", lambda model: server.url(model.dirname + "/"))
    monkeypatch.setattr(sm, "comic_downloads",
                        lambda m: [(server.url("fonts/ComicNeue-Bold.ttf"), m / "fonts" / "ComicNeue-Bold.ttf")])
    monkeypatch.setattr(sm, "noto_downloads",
                        lambda m: [(server.url("fonts/NotoSansJP[wght].ttf"), m / "fonts" / "NotoSansJP[wght].ttf")])
    pinned = {PLAMO.id: dataclasses.replace(PLAMO, size_bytes=len(MODEL), sha256=hashlib.sha256(MODEL).hexdigest()),
              QWEN.id: dataclasses.replace(QWEN, size_bytes=len(MODEL), sha256=hashlib.sha256(MODEL[::-1]).hexdigest())}
    real_needed = sm.model_needed
    monkeypatch.setattr(sm, "model_needed", lambda language, setting="auto": pinned[real_needed(language, setting).id])
    monkeypatch.setattr(tinstall, "model_url", lambda model, name=None: server.url(name or model.file))
    monkeypatch.setattr(tinstall, "PLAMO_LICENCE_FILES",
                        (("LICENSE/en", hashlib.sha256(b"licence\n").hexdigest(), "LICENSE"),))
    monkeypatch.setattr(package_setup, "FONT_SIZES", {"ComicNeue-Bold.ttf": 500, "NotoSansJP[wght].ttf": 1200})
    monkeypatch.setattr(sm, "_progress", True)
    sm.server = server
    sm.models_dir = tmp_path / "models"
    sm.state_dir = tmp_path / "state"
    sm.state_dir.mkdir()
    yield sm
    server.shutdown()
    server.server_close()


def _lines(capsys) -> list[dict]:
    out = capsys.readouterr().out
    return [data for data in (tinstall.parse_progress(line) for line in out.splitlines()) if data is not None]


def _setup(sm, language="Turkish", **kw):
    for model in sm.OCR_MODELS:  # (the run looks at the real OCR models' files: the same names)
        assert model.dirname
    return sm.setup_package(language, sm.models_dir, sm.state_dir, **kw)


def test_one_run_downloads_everything_with_one_progress(served, capsys):
    assert _setup(served, ocr_agreed=True) == 0
    for model in served.OCR_MODELS:
        assert not model.missing(served.models_dir) and not (served.models_dir / (model.dirname + ".part")).exists()
    assert (served.models_dir / "fonts" / "NotoSansJP[wght].ttf").read_bytes() == b"noto" * 300
    assert model_path(QWEN, served.models_dir).read_bytes() == MODEL[::-1]
    lines = _lines(capsys)
    downloads = [line for line in lines if line["phase"] == "download"]
    assert downloads and {line["total"] for line in downloads} == {downloads[0]["total"]}
    assert [line["done"] for line in downloads] == sorted(line["done"] for line in downloads)
    assert lines[-1]["phase"] == "done"
    served.server.asked.clear()
    assert _setup(served, ocr_agreed=True) == 0  # (a second run: nothing to do, nothing asked)
    assert served.server.asked == [] and _lines(capsys)[-1] == {"phase": "done", "done": 0, "total": 0,
                                                                "already": True}


def test_nothing_is_downloaded_before_the_ocr_licence_is_agreed(served, capsys):
    assert _setup(served) == 1
    assert served.server.asked == [] and not served.models_dir.exists()
    assert _lines(capsys)[-1]["phase"] == "error"


def test_plamo_only_with_its_licence_agreed(served, capsys):
    assert _setup(served, "English", ocr_agreed=True) == 1  # (PLaMo needed, never agreed to)
    assert served.server.asked == [] and not tinstall.has_agreed(served.state_dir)
    assert _setup(served, "English", ocr_agreed=True, plamo_agreed="window") == 0
    assert tinstall.has_agreed(served.state_dir)
    assert tinstall.load_record(served.state_dir)["agreed"][tinstall.PLAMO_LICENCE]["where"] == "window"
    assert model_path(PLAMO, served.models_dir).read_bytes() == MODEL
    assert (model_path(PLAMO, served.models_dir).parent / "LICENSE").read_bytes() == b"licence\n"


def test_a_stopped_run_keeps_what_came_and_the_next_goes_on(served, capsys, monkeypatch):
    cancel = threading.Event()
    real_ended = served._Tally.ended

    def ended(self, size):  # (the person presses Cancel once the first file is whole)
        real_ended(self, size)
        cancel.set()

    monkeypatch.setattr(served._Tally, "ended", ended)
    assert _setup(served, ocr_agreed=True, cancel=cancel) == tinstall.CANCELLED
    first = served.OCR_MODELS[0]
    kept = [path for path in (served.models_dir / (first.dirname + ".part")).iterdir() if path.suffix != ".part"]
    assert len(kept) == 1 and _lines(capsys)[-1]["phase"] == "cancelled"  # (the whole file; the next one's part)
    monkeypatch.setattr(served._Tally, "ended", real_ended)
    served.server.asked.clear()
    assert _setup(served, ocr_agreed=True) == 0
    assert (f"{first.dirname}/{kept[0].name}", None) not in served.server.asked  # (not asked for again)


def test_a_failed_run_goes_on_from_where_it_stopped(served, capsys, monkeypatch):
    monkeypatch.setattr(served, "RETRIES", 0)
    _install_ocr_and_fonts(served)
    served.server.drops = [10_000]  # (the connection breaks in the translation model)
    assert _setup(served, ocr_agreed=True) == 1
    part = model_path(QWEN, served.models_dir).with_name(QWEN.file + ".part")
    assert part.stat().st_size == 10_000
    assert _setup(served, ocr_agreed=True) == 0
    assert (QWEN.file, "bytes=10000-") in served.server.asked
    assert model_path(QWEN, served.models_dir).read_bytes() == MODEL[::-1]


def _install_ocr_and_fonts(sm):
    for model in sm.OCR_MODELS:
        for name in (*model.required, *model.notices):
            path = sm.models_dir / model.dirname / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"x")
    for _url, path in sm.comic_downloads(sm.models_dir) + sm.noto_downloads(sm.models_dir):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x")


def test_a_refused_file_ends_the_run_and_leaves_nothing_of_it(served, capsys):
    first = served.OCR_MODELS[0]
    served.server.refuse.add(f"{first.dirname}/{first.required[0]}")
    assert _setup(served, ocr_agreed=True) == tinstall.REFUSED
    assert not (served.models_dir / (first.dirname + ".part")).exists()
    assert _lines(capsys)[-1]["refused"] == 404


def test_too_little_room_downloads_nothing(served, capsys, monkeypatch):
    monkeypatch.setattr(served, "_room", lambda needed, *folders: "1.0 GB needed, 0.1 GB free")
    assert _setup(served, ocr_agreed=True) == tinstall.NO_ROOM
    assert served.server.asked == []


def test_the_command_line_reaches_the_package_run(served, monkeypatch):
    seen = []
    monkeypatch.setattr(served, "setup_package", lambda *a: seen.append(a) or 0)
    monkeypatch.setattr(served, "_watch_for_cancel", threading.Event)
    assert served.main(["--package-setup", "Turkish", "--progress", "--models-dir", str(served.models_dir),
                        "--agreed", "--plamo-agreed", "window"]) == 0
    language, models_dir, _state, ocr_agreed, plamo_agreed, _cancel, _setting, page_models = seen[0]
    assert (language, Path(models_dir), ocr_agreed, plamo_agreed) == ("Turkish", served.models_dir, True, "window")
    assert page_models is False
    assert served.main(["--package-setup", "Turkish", "--models-dir", str(served.models_dir), "--page-models"]) == 0
    assert seen[1][-1] is True


# ---------------------------------------------------------------- the layout model and LaMa
@pytest.fixture
def pages(served, monkeypatch):
    """The two page models served too, small and with no conversion."""
    models = []
    for model in served.PAGE_MODELS:
        data = f"{model.dirname}".encode() * 100
        served.server.files[f"{model.dirname}/a.bin"] = data
        models.append(dataclasses.replace(model, files=(("a.bin", hashlib.sha256(data).hexdigest()),), installed=()))
    served.PAGE_MODELS = tuple(models)
    real = served._fetch_for

    def fetch(url, dest, cancel=None, tally=None):
        if url.startswith("https://huggingface.co/"):
            url = served.server.url(f"{dest.parent.name.removesuffix('.part')}/{dest.name}")
        real(url, dest, cancel, tally)

    monkeypatch.setattr(served, "_fetch_for", fetch)
    return served


def test_the_page_models_come_last_and_only_when_asked_for(pages, capsys):
    assert _setup(pages, ocr_agreed=True) == 0
    assert all(model.missing(pages.models_dir) for model in pages.PAGE_MODELS)
    pages.server.asked.clear()
    assert _setup(pages, page_models=True) == 0  # (their licences ask no agreement)
    assert not any(model.missing(pages.models_dir) for model in pages.PAGE_MODELS)
    assert [name for name, _range in pages.server.asked] == [f"{m.dirname}/a.bin" for m in pages.PAGE_MODELS]
    lines = _lines(capsys)
    assert lines[-1]["phase"] == "done" and lines[-2]["total"] == sum(m.mb for m in pages.PAGE_MODELS) * 1_000_000


@pytest.mark.parametrize("wrong", ["refused", "changed", "broken"])
def test_a_page_model_that_does_not_come_fails_nothing(pages, capsys, monkeypatch, wrong):
    first, second = pages.PAGE_MODELS
    monkeypatch.setattr(pages, "RETRIES", 0)
    if wrong == "refused":
        pages.server.refuse.add(f"{first.dirname}/a.bin")
    elif wrong == "changed":
        pages.server.files[f"{first.dirname}/a.bin"] = b"other bytes"
    _install_ocr_and_fonts(pages)
    path = model_path(QWEN, pages.models_dir)
    if wrong == "broken":  # (the connection breaks in the first page model alone)
        assert _setup(pages) == 0
        pages.server.drops = [5]
    assert _setup(pages, page_models=True) == 0
    assert path.read_bytes() == MODEL[::-1]
    assert first.missing(pages.models_dir) and not second.missing(pages.models_dir)
    assert (pages.models_dir / (first.dirname + ".part") / "a.bin.part").exists() is (wrong == "broken")
    assert _lines(capsys)[-1]["phase"] == "done"


@pytest.fixture
def gpu(monkeypatch):
    """Whether this computer's GPU would run them (`place.room_for_page_models`), and how often it was asked."""
    from types import SimpleNamespace

    from taslation.ocr import place

    found = SimpleNamespace(runs=True, asked=0)

    def room(_settings):
        found.asked += 1
        return found.runs

    monkeypatch.setattr(place, "room_for_page_models", room)
    return found


def test_the_window_has_them_only_where_the_gpu_runs_them(package, gpu, tmp_path):
    from taslation.config import PAGE_MODELS

    settings = _settings(tmp_path)
    needs = package_setup.needs(settings, "English")
    assert needs.pages == PAGE_MODELS and needs.page_bytes == sum(m.mb for m in PAGE_MODELS) * 1_000_000
    gpu.runs = False
    without = package_setup.needs(settings, "English")
    assert without.pages == () and needs.total_bytes == without.total_bytes + needs.page_bytes


def test_missing_alone_they_bring_the_window_once_and_stay_in_the_menu(package, gpu, tmp_path, monkeypatch):
    settings = _settings(tmp_path)
    _install_all(settings.models_dir, monkeypatch)
    needs = package_setup.needs(settings, "English")
    assert needs.ready and not needs.empty and package_setup.due(settings, "English")
    package_setup.note_offered(settings.state_dir)
    assert not package_setup.due(settings, "English") and package_setup.page_models_missing(settings)
    assert package_setup.due(settings, "Turkish")  # (what it cannot start without, whatever was offered)
    gpu.runs = False
    assert not package_setup.page_models_missing(settings)
    gpu.runs, gpu.asked = True, 0
    for model in package_setup.PAGE_MODELS:
        for name in model.installed or tuple(name for name, _sha in model.files):
            path = settings.models_dir / model.dirname / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"x")
    assert not package_setup.page_models_missing(settings) and gpu.asked == 0  # (no look for a GPU without a reason)


def test_no_look_for_a_gpu_outside_a_package(program, gpu, tmp_path):
    assert not package_setup.page_models_missing(_settings(tmp_path)) and gpu.asked == 0


def test_the_run_is_told_of_them(tmp_path):
    run = package_setup.SetupRun("English", tmp_path, tmp_path, page_models=True, python="py", script=Path("s.py"))
    assert run.command()[-1] == "--page-models"


# ---------------------------------------------------------------- the texts

def _placeholders(text: str) -> list[str]:
    return sorted(field for _lit, field, _spec, _conv in string.Formatter().parse(text) if field)


def test_every_new_sentence_is_in_every_window_language():
    for key, texts in package_texts.TEXTS.items():
        assert set(texts) == set(TEXT_LANGUAGES), key
        for lang, text in texts.items():
            assert text.strip() and _placeholders(text) == _placeholders(key), (lang, key)
    assert set(systemtexts.PACKAGED.values()) <= set(package_texts.TEXTS)


def test_no_package_text_names_an_installer_or_the_update_check():
    texts = [*systemtexts.PACKAGED.values(), *messages.TEMPLATES_PACKAGED.values()]
    texts += [text for key in systemtexts.PACKAGED.values() for text in package_texts.TEXTS[key].values()]
    for lang in MESSAGE_LANGUAGES:
        texts += _module(lang).TEMPLATES_PACKAGED.values()
    for text in texts:
        assert not INSTALLER_WORDS.search(text), text
    for lang, sentences in notice.PACKAGE_NETWORK.items():
        assert not INSTALLER_WORDS.search(sentences[1]), lang


def test_without_the_marker_the_window_says_what_windows_says(program, monkeypatch):
    monkeypatch.setattr(osys, "family", lambda: osys.WINDOWS)
    for key in systemtexts.PACKAGED:
        assert systemtexts.for_system(key) == key


def test_in_a_package_the_window_says_the_package_s_text(package, monkeypatch):
    monkeypatch.setattr(osys, "family", lambda: osys.WINDOWS)
    for key, text in systemtexts.PACKAGED.items():
        assert systemtexts.for_system(key) == text
    monkeypatch.setattr(osys, "family", lambda: osys.LINUX)  # (never off Windows: no package there)
    for key in systemtexts.PACKAGED:
        assert systemtexts.for_system(key) == systemtexts.ELSEWHERE.get(key, key)


def test_the_help_paragraph_on_the_network_in_a_package(package, monkeypatch):
    from taslation.ui.dialogs import help as help_dialog

    monkeypatch.setattr(osys, "family", lambda: osys.WINDOWS)
    paragraph = next(key for key in systemtexts.PACKAGED if key.startswith("While you read,"))
    assert paragraph in inspect.getsource(help_dialog)
    shown = systemtexts.for_system(paragraph)
    assert "Check for updates" not in shown and "OCR models" in shown


def _module(lang: str):
    return importlib.import_module("taslation.message_texts." + lang.replace("-", "_"))


def test_every_message_language_has_the_package_s_templates():
    for lang in MESSAGE_LANGUAGES:
        module = _module(lang)
        assert set(module.TEMPLATES_PACKAGED) == set(messages.TEMPLATES_PACKAGED), lang
        for code, text in module.TEMPLATES_PACKAGED.items():
            assert _placeholders(text) == _placeholders(messages.TEMPLATES[code]), (lang, code)


def test_the_package_s_templates_name_the_window_s_menu_as_it_does():
    for lang in ("en", *MESSAGE_LANGUAGES):
        window = CATALOGS.get(lang, {})
        texts = messages.TEMPLATES_PACKAGED if lang == "en" else _module(lang).TEMPLATES_PACKAGED
        for code in ("translator.model_missing", "translator.other_model"):
            for key in ("File", "Download model"):
                assert (window.get(key) or key) in texts[code], (lang, code, key)


def test_message_catalogs_only_in_a_package(program, monkeypatch):
    for lang in MESSAGE_LANGUAGES:
        module = _module(lang)
        assert catalog(lang, osys.WINDOWS) == {**messages.TEMPLATES, **module.TEMPLATES}
    english = messages.Message("ocr.model_missing")
    monkeypatch.setattr(osys, "family", lambda: osys.WINDOWS)
    assert "install.cmd" in messages.render(english)
    (program / packaged.MARKER).write_text("trial\n", encoding="utf-8")
    assert "start it again" in messages.render(english) and "install.cmd" not in messages.render(english)
    for lang in MESSAGE_LANGUAGES:
        module = _module(lang)
        shown = catalog(lang, osys.WINDOWS)
        for code, text in module.TEMPLATES_PACKAGED.items():
            assert shown[code] == text
        assert shown["ollama.slow"] == module.TEMPLATES["ollama.slow"]  # (the others as on Windows)
        assert catalog(lang, osys.LINUX)["ocr.model_missing"] == module.TEMPLATES_ELSEWHERE["ocr.model_missing"]


def test_the_legal_notice_s_network_sentence(program):
    for lang, (old, new) in notice.PACKAGE_NETWORK.items():
        assert old in notice.TEXTS[lang], lang
        assert notice.text(lang) == notice.TEXTS[lang]
    (program / packaged.MARKER).write_text("trial\n", encoding="utf-8")
    for lang, (old, new) in notice.PACKAGE_NETWORK.items():
        shown = notice.text(lang)
        assert new in shown and old not in shown, lang
    assert set(notice.PACKAGE_NETWORK) == set(notice.TEXTS)


def test_doctor_s_remedies(program, monkeypatch):
    monkeypatch.setattr(osys, "family", lambda: osys.WINDOWS)
    assert "install.cmd" in cli.engine_missing("engine") and "install.cmd" in cli.model_missing_how()
    (program / packaged.MARKER).write_text("trial\n", encoding="utf-8")
    assert cli.engine_missing("engine").endswith("Settings > Apps")
    assert "File > Download model" in cli.model_missing_how()
    for text in (cli.engine_missing("engine"), cli.model_missing_how(), cli.PACKAGE_SETUP, cli.PACKAGE_REPAIR):
        assert not INSTALLER_WORDS.search(text)


def test_doctor_in_a_package_names_its_setup_window(program, monkeypatch, tmp_path, capsys):
    (program / packaged.MARKER).write_text("trial\n", encoding="utf-8")
    monkeypatch.setattr(osys, "family", lambda: osys.WINDOWS)
    monkeypatch.setattr(cli, "doctor_engine", lambda settings: True)
    settings = _settings(tmp_path)
    assert cli.cmd_doctor(SimpleNamespace(config=None), settings) == 1
    out = capsys.readouterr().out
    assert "OCR model: NOT INSTALLED" in out and cli.PACKAGE_SETUP in out
    assert "install.cmd" not in out


# ---------------------------------------------------------------- the start

def test_the_setup_window_comes_after_the_notice_and_before_the_viewer():
    from taslation.ui.app import App

    source = inspect.getsource(App.__init__)
    assert (source.index("NoticeDialog(") < source.index("first_target(") < source.index("package_setup.due(")
            < source.index("seethrough.start(self)") < source.index("self._build_ui()"))


def test_the_language_chosen_in_the_setup_window_is_kept(tmp_path, monkeypatch):
    from taslation.ui import app as app_module

    class Dialog:
        def __init__(self, master, settings, language):
            self.done, self.language = True, "Turkish"

    monkeypatch.setattr(app_module, "SetupDialog", Dialog)
    settings = _settings(tmp_path, target_language="English")
    shell = SimpleNamespace(withdraw=lambda: None, wait_window=lambda dialog: None, _target_kept="English")
    assert app_module.App._set_up_package(shell, settings)
    assert settings.target_language == "Turkish" and shell._target_kept == "Turkish"
    saved = app_module.load_ui_table(settings.state_dir, app_module.TARGET_TABLE)
    assert saved[app_module.TARGET_ENTRY] == "Turkish"
    Dialog.__init__ = lambda self, *a: setattr(self, "done", False)  # (Quit)
    assert not app_module.App._set_up_package(shell, settings)
