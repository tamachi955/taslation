"""The dialog when the translation program could not use the graphics card for a matter of the graphics driver
(`ui.dialogs.gpu_driver`, `llama_server.driver_fault`) and how the window shows it (`JobsMixin._translator_status`,
`_model_status`, `_tell_driver`, `_show_gpu_driver`): which reasons open it (the CUDA runtime's words for a driver
older than the build; never out of memory, a server that ended without a CUDA error line, or the backend not there at
all), once a session, in place of the status line's sentence, never when the GPU works, waiting for the viewer
chooser and the book's name as the start's dialog on the GPU's memory does; its words in every language, its default
button. Engines and drivers are stand-ins (tests/fake_engine.py): nothing is started, and this computer's driver is
never read (conftest's `no_real_driver_version`)."""

from __future__ import annotations

import queue
import threading
import time
import tkinter as tk
from types import SimpleNamespace

import pytest
from fake_engine import FakeEngine, install_model, use_engine

from taslation import devices, llama_server
from taslation.config import Settings
from taslation.i18n import FEATURE_LANGUAGES, CATALOGS, set_language
from taslation.messages import Message
from taslation.translate.models import make_translator
from taslation.ui import jobs
from taslation.ui.dialogs import gpu_driver

pytestmark = pytest.mark.usefixtures("gpu_dialog_allowed")
REAL_DRIVER_VERSION = devices.nvml_driver_version  # (taken at import: conftest's stand-in replaces it in each test)

PTX = "CUDA error: the provided PTX was compiled with an unsupported toolchain."  # (measured 2026-12-02)
INSUFFICIENT = ("no usable GPU found (ggml_cuda_init: failed to initialize CUDA: CUDA driver version is insufficient "
                "for CUDA runtime version)")
NOT_THE_DRIVER = ("CUDA error: out of memory", "it ended during its start on the GPU (exit code 3221226505)",
                  llama_server.GPU_MISSING_TEXT, "the engine could not use the GPU", "", None)


# ------------------------------------------------------------------ which reasons
@pytest.mark.parametrize("reason", [PTX, INSUFFICIENT, "CUDA error: API call is not supported in the installed CUDA "
                                    "driver", "CUDA error: system has unsupported display driver / cuda driver "
                                    "combination", "cuda error: THE PROVIDED PTX WAS COMPILED WITH AN UNSUPPORTED "
                                    "TOOLCHAIN."])
def test_the_runtime_s_words_for_a_driver_older_than_the_build_are_the_driver_s_matter(reason):
    assert llama_server.driver_fault(reason)


@pytest.mark.parametrize("reason", NOT_THE_DRIVER)
def test_every_other_reason_is_not(reason):
    assert not llama_server.driver_fault(reason)


def test_a_server_that_found_no_gpu_keeps_why_cuda_did_not_start_when_its_log_says(tmp_path):
    log = tmp_path / "engine.log"
    assert llama_server.gpu_missing_reason(None) == llama_server.GPU_MISSING_TEXT
    assert llama_server.gpu_missing_reason(tmp_path / "nothing.log") == llama_server.GPU_MISSING_TEXT
    log.write_bytes(b"load_backend: loaded CPU backend\r\nwarning: no usable GPU found, --gpu-layers option will be "
                    b"ignored\r\n")  # (the backend not there at all: the installer's matter)
    assert llama_server.gpu_missing_reason(log) == llama_server.GPU_MISSING_TEXT
    log.write_bytes(b"0.00.012.001 E ggml_cuda_init: failed to initialize CUDA: CUDA driver version is insufficient "
                    b"for CUDA runtime version\r\n"
                    b"warning: no usable GPU found, --gpu-layers option will be ignored\r\n")
    assert llama_server.gpu_missing_reason(log) == INSUFFICIENT and llama_server.driver_fault(INSUFFICIENT)
    log.write_bytes(b"ggml_cuda_init: failed to initialize CUDA: no CUDA-capable device is detected\r\n")
    reason = llama_server.gpu_missing_reason(log)
    assert reason.startswith("no usable GPU found (ggml_cuda_init:") and not llama_server.driver_fault(reason)


# ------------------------------------------------------------------ the dialog
@pytest.fixture
def answers():
    return []


def _dialog(root, answers, reason=PTX, version="610.88"):
    return gpu_driver.GpuDriverDialog(root, reason, version, answers.append)


EN = ("The graphics card could not be used for translation with the graphics driver installed.\n"
      "Installed graphics driver: version 610.88.\n\n"
      "Update the NVIDIA graphics driver, with the NVIDIA app or from NVIDIA's driver download page, then start "
      "TASlation again.\n\n"
      "Until then, translation runs on the processor, which is slower.")


def test_the_dialog_says_what_happened_the_driver_s_version_what_to_do_and_the_reason(hidden_root, answers):
    d = _dialog(hidden_root, answers)
    assert d.message_text == EN and d.details_text == f"Details: {PTX}"
    assert [b.cget("text") for b in d.buttons] == ["Continue on the processor", "Quit"]
    assert d.title() == "TASlation" and str(d.processor_btn.cget("default")) == "active"
    assert not hasattr(d, "remember")  # (no "do not show again": once a session while the fault lasts)
    for word in ("Ollama", "CUDA", "http", "www."):  # (CUDA only in the engine's reason line)
        assert word not in d.message_text
    d.choose("processor")


def test_without_a_version_the_dialog_says_none(hidden_root, answers):
    d = _dialog(hidden_root, answers, version="")
    assert "version" not in d.message_text and d.message_text.startswith(gpu_driver.TEXT + "\n\nUpdate the NVIDIA")
    d.choose("processor")


def test_the_reason_is_small_and_grey(hidden_root, answers):
    d = _dialog(hidden_root, answers)
    label = next(w for w in d.winfo_children()[0].winfo_children()
                 if w.winfo_class() == "TLabel" and str(w.cget("text")).startswith("Details:"))
    from taslation.ui import theme

    assert str(label.cget("foreground")) == str(theme.colour("note")) and str(label.cget("font")) == d.small.name
    import tkinter.font as tkfont

    normal = int(tkfont.nametofont("TkDefaultFont").actual("size"))
    assert abs(int(d.small.actual("size"))) < abs(normal) or abs(normal) <= 6
    d.choose("processor")


def test_continue_return_escape_and_closing_it_are_continue_and_quit_is_quit(hidden_root, answers):
    d = _dialog(hidden_root, answers)
    d._on_return()  # (no other button has the focus: Continue on the processor)
    d = _dialog(hidden_root, answers)
    assert d.bind("<Escape>") and d.bind("<Return>")
    d._on_escape()
    d = _dialog(hidden_root, answers)
    d.tk.call(d.protocol("WM_DELETE_WINDOW"))  # (the title bar's close)
    d = _dialog(hidden_root, answers)
    d.quit_btn.invoke()
    assert not d.winfo_exists()
    d.choose("processor")  # (answered: nothing more is told)
    d = _dialog(hidden_root, answers)
    d.focus_get = lambda: d.quit_btn  # (the person moved the focus with Tab)
    d._on_return()
    d = _dialog(hidden_root, answers)
    d.destroy()  # (the window closed under it)
    assert answers == ["processor", "processor", "processor", "quit", "quit", "gone"]


JA = ("インストールされているグラフィックドライバーでは、翻訳にグラフィックボードを使えませんでした。\n"
      "インストールされているグラフィックドライバーのバージョン: 610.88\n\n"
      "NVIDIA アプリ、または NVIDIA のドライバーダウンロードページから NVIDIA のグラフィックドライバーを更新し、"
      "TASlation を起動し直してください。\n\n"
      "それまでは翻訳を CPU で行うため、時間がかかります。")


def test_the_dialog_in_japanese(hidden_root, answers):
    set_language("ja")
    d = _dialog(hidden_root, answers)
    assert d.message_text == JA and d.details_text == f"詳細: {PTX}"
    assert [b.cget("text") for b in d.buttons] == ["CPU で続ける", "終了"]
    d.choose("processor")


def test_its_words_are_in_every_language_and_name_no_program_s_inner_word():
    keys = (gpu_driver.TEXT, gpu_driver.VERSION, devices.DRIVER_ADVICE, gpu_driver.MEANWHILE, gpu_driver.DETAILS,
            gpu_driver.CONTINUE, gpu_driver.QUIT)
    assert len(FEATURE_LANGUAGES) == 16
    for code in FEATURE_LANGUAGES:
        for key in keys:
            text = CATALOGS[code][key]
            assert text and (text != key or key == "Details: {reason}" and code in ("de", "nl")), (code, key)
            assert "Ollama" not in text and "CUDA" not in text and "http" not in text, (code, key)
    assert "グラフィックドライバー" in CATALOGS["ja"][gpu_driver.TEXT]


def test_here_the_dialog_is_the_real_one():
    assert gpu_driver.GpuDriverDialog.__init__.__name__ == "__init__"  # (elsewhere conftest's refusal)


# ------------------------------------------------------------------ the window: what the request's thread posts
def test_the_request_s_thread_adds_the_reason_and_the_driver_s_version_for_the_driver_s_matter_alone(monkeypatch):
    posted: list = []
    w = SimpleNamespace(_post=lambda kind, **data: posted.append((kind, data)))
    read = []
    monkeypatch.setattr(devices, "nvml_driver_version", lambda: read.append(1) or "610.88")
    unusable = Message("ollama.gpu_unusable")
    jobs.JobsMixin._translator_status(w, unusable)  # (the GPU works: nothing is marked)
    llama_server.mark_gpu_unusable("CUDA error: out of memory")
    jobs.JobsMixin._translator_status(w, unusable)
    assert [d for _k, d in posted] == [{"message": unusable, "behind": False}] * 2 and not read
    llama_server.forget_gpu_unusable()
    llama_server.mark_gpu_unusable(PTX)
    jobs.JobsMixin._translator_status(w, unusable)
    assert posted[-1] == ("model_status", {"message": unusable, "behind": False, "driver": (PTX, "610.88")})
    loading = Message("ollama.loading", model="m")
    jobs.JobsMixin._translator_status(w, loading)  # (any other message: as before, the driver not read)
    assert posted[-1] == ("model_status", {"message": loading, "behind": False}) and read == [1]


def test_a_driver_whose_version_cannot_be_read_is_said_without_one(monkeypatch):
    def broken():
        raise OSError("no NVML")

    monkeypatch.setattr(devices, "nvml_driver_version", broken)
    llama_server.mark_gpu_unusable(PTX)
    assert jobs.driver_fault_found() == (PTX, "")


def test_the_driver_s_version_comes_from_nvidia_s_driver_library_once(monkeypatch):
    """`devices.nvml_driver_version`: NVML's nvmlSystemGetDriverVersion (no program started), held once read."""
    asked = []

    class Nvml:
        def nvmlSystemGetDriverVersion(self, buffer, size):
            asked.append(size)
            buffer.value = b"621.47"
            return 0

    monkeypatch.setattr(devices, "_nvml_first", lambda ask: bool(ask(Nvml(), None)))
    REAL_DRIVER_VERSION.cache_clear()
    try:
        assert REAL_DRIVER_VERSION() == "621.47" == REAL_DRIVER_VERSION()  # (asked once: held for the session)
        assert asked == [devices.NVML_VERSION_CHARS]
        monkeypatch.setattr(devices, "_nvml_first", lambda ask: False)  # (no NVIDIA GPU)
        REAL_DRIVER_VERSION.cache_clear()
        assert REAL_DRIVER_VERSION() == ""
    finally:
        REAL_DRIVER_VERSION.cache_clear()  # (nothing of the stand-in's kept for a later test)


# ------------------------------------------------------------------ the window: what the Tk thread does
class Win(tk.Toplevel):
    """The parts of the App the telling uses: the viewer chooser due while *chooser* says so (`see_menu.chooser_due`,
    patched), the book's name asked while ``_start_dialog`` is set; the status line and the banner kept."""

    _model_status = jobs.JobsMixin._model_status
    _tell_driver = jobs.JobsMixin._tell_driver
    _show_gpu_driver = jobs.JobsMixin._show_gpu_driver
    _show_gpu_short = jobs.JobsMixin._show_gpu_short
    _gpu_waits = jobs.JobsMixin._gpu_waits
    _gpu_box_up = jobs.JobsMixin._gpu_box_up
    _release_model = jobs.JobsMixin._release_model
    _init_flow_state = jobs.JobsMixin._init_flow_state

    def __init__(self, master):
        super().__init__(master)
        self.withdraw()
        self._init_flow_state()
        self.selected, self.chooser, self.closed = None, False, []
        self.pipeline, self._progress = None, ""
        self.said: list = []
        self.handled: list = []

    def status(self, message):
        self.said.append(message)

    def _handle_event(self, kind, data):
        self.handled.append((kind, data))

    def _on_close(self):
        self.closed.append(1)


def _pumped(w, until, seconds=3.0) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        w.update()
        if until():
            return True
        time.sleep(0.01)
    return bool(until())


@pytest.fixture
def win(hidden_root, monkeypatch):
    from taslation.ui import see_menu

    monkeypatch.setattr(jobs, "GPU_HOLD_MS", 10)
    monkeypatch.setattr(see_menu, "chooser_due", lambda app: app.selected is None and app.chooser)
    w = Win(hidden_root)
    yield w
    w.destroy()


UNUSABLE = Message("ollama.gpu_unusable")


def test_the_driver_s_matter_opens_the_dialog_in_place_of_the_status_line_and_once_a_session(win):
    win._model_status(UNUSABLE, False, (PTX, "610.88"))
    d = win._driver_dialog
    assert isinstance(d, gpu_driver.GpuDriverDialog) and d.reason == PTX and d.version == "610.88"
    assert win.said == [] and win.handled == [("compute", {"where": "cpu"})]  # (the banner's line as before)
    assert win._gpu_box_up()  # (the book's name waits for it: never two together)
    d.choose("processor")
    assert win._driver_dialog is None and not win.closed and not win._gpu_box_up()
    win._model_status(UNUSABLE, False, (PTX, "610.88"))  # (said again in the session: nothing more)
    assert win._driver_dialog is None and win.said == []


def test_another_reason_is_the_status_line_s_sentence_as_before(win):
    win._model_status(UNUSABLE)
    win._model_status(UNUSABLE, True)  # (a request of the backlog's)
    assert win.said == [UNUSABLE, UNUSABLE] and win._driver_dialog is None and not win._driver_told
    assert win.handled == [("compute", {"where": "cpu"})] * 2


def test_quit_closes_the_window(win):
    win._model_status(UNUSABLE, False, (PTX, ""))
    win._driver_dialog.choose("quit")
    win.update()
    assert win.closed == [1] and win._driver_dialog is None


def test_the_dialog_waits_for_the_chooser_the_book_s_name_and_the_start_s_dialog_and_then_comes_alone(win):
    win.chooser = True  # (the viewer chooser on the screen: the engine started behind it)
    win._model_status(UNUSABLE, False, (PTX, "610.88"))
    assert win._driver_dialog is None and win._driver_held == (PTX, "610.88") and win.said == []
    assert not _pumped(win, lambda: win._driver_dialog is not None, 0.2)
    win.selected = SimpleNamespace(hwnd=1, title="made-up viewer")  # chosen; the book's name asked at once
    win._start_dialog = jobs.Recognising()
    assert not _pumped(win, lambda: win._driver_dialog is not None, 0.2)
    win._start_dialog = None
    win._gpu_dialog = SimpleNamespace(winfo_exists=lambda: True)  # (the start's dialog on the memory up)
    assert not _pumped(win, lambda: win._driver_dialog is not None, 0.2)
    win._gpu_dialog = None
    assert _pumped(win, lambda: win._driver_dialog is not None)
    assert win._driver_held is None
    win._driver_dialog.choose("processor")


def test_the_window_closed_while_it_waits_drops_it(win):
    win.chooser = True
    win._model_status(UNUSABLE, False, (PTX, ""))
    win._release_model()  # (Quit in the chooser: `App._on_close`)
    win.chooser = False
    assert not _pumped(win, lambda: win._driver_dialog is not None, 0.2) and win._driver_held is None


# ------------------------------------------------------------------ from the engine's start to the window
def _settings(tmp_path) -> Settings:
    program = tmp_path / "engine"
    program.mkdir(parents=True, exist_ok=True)
    (program / llama_server.EXE_NAME).write_bytes(b"MZ")
    return Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models", engine_path=str(program),
                    translator_device="gpu")


def _told(tmp_path, monkeypatch, gpu_fails):
    """A translator's start on the GPU (the stand-in engine: *gpu_fails*, the reason a start on the GPU fails with),
    its messages through the window's `_translator_status` as the start of a session sends them: the events posted."""
    monkeypatch.setattr(llama_server, "small_gpu", lambda: True)
    monkeypatch.setattr(devices, "nvml_driver_version", lambda: "610.88")
    s = _settings(tmp_path)
    install_model(monkeypatch, s.models_dir)
    engine = use_engine(monkeypatch, FakeEngine(SimpleNamespace(url="http://127.0.0.1:52012", port=52012),
                                                gpu_fails=gpu_fails))
    events: queue.Queue = queue.Queue()
    w = SimpleNamespace(_post=lambda kind, **data: events.put((kind, data)))
    translator = make_translator(s)
    translator.on_status = lambda message: jobs.JobsMixin._translator_status(w, message)
    translator.ensure_loaded(quiet=True)  # (the window's load at the start)
    translator.release()
    translator.ensure_loaded(quiet=True)  # (a later start in the session: nothing more is said)
    out = []
    while not events.empty():
        out.append(events.get_nowait())
    return engine, out


def test_a_start_whose_gpu_works_tells_nothing(tmp_path, monkeypatch):
    engine, events = _told(tmp_path, monkeypatch, None)
    assert engine.launches[0].gpu and events == []


def test_a_start_the_driver_is_too_old_for_tells_the_window_once_with_the_driver(tmp_path, monkeypatch):
    engine, events = _told(tmp_path, monkeypatch, PTX)
    assert engine.asked[0].gpu and not engine.launches[0].gpu  # (asked for the GPU, served on the processor)
    assert [(k, d["message"].code, d.get("driver")) for k, d in events] == [
        ("model_status", "ollama.gpu_unusable", (PTX, "610.88"))]


@pytest.mark.parametrize("reason", ["CUDA error: out of memory", llama_server.GPU_MISSING_TEXT])
def test_a_start_that_failed_on_the_gpu_for_another_reason_tells_the_status_line_s_sentence(tmp_path, monkeypatch,
                                                                                          reason):
    _engine, events = _told(tmp_path, monkeypatch, reason)
    assert [(k, d["message"].code, d.get("driver")) for k, d in events] == [
        ("model_status", "ollama.gpu_unusable", None)]


def test_no_thread_but_the_request_s_reads_the_driver(tmp_path, monkeypatch):
    threads = []
    monkeypatch.setattr(devices, "nvml_driver_version", lambda: threads.append(threading.current_thread()) or "1")
    llama_server.mark_gpu_unusable(PTX)
    done = threading.Thread(target=jobs.driver_fault_found)
    done.start()
    done.join(5)
    assert threads == [done]
