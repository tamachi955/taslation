"""Doctor's look at the translation engine (`taslation.cli.doctor_engine`): its program, the model the target language
needs and the ones installed, and - both there - the engine started for the model as a command that translates would,
and where it runs (the GPU or the processor, and why the GPU could not be used); a server started for the check is
stopped again before the last line. On a stand-in engine (tests/fake_engine.py) and a stand-in program file: nothing is
started, and this computer's install is never looked at."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from fake_engine import FakeEngine, install_model, use_engine

from taslation import cli, llama_server, osys
from taslation.config import Settings
from taslation.messages import english_templates
from taslation.translate.models import PLAMO, QWEN

PORT = 52011  # (the stand-in engine's port: never Ollama's usual one)
REASON = "CUDA error: the provided PTX was compiled with an unsupported toolchain"
# Windows' line (Linux and macOS say "your computer", "your Mac": `messages.TEMPLATES_WORDS`, `taslation.systemtexts`)
NO_ANSWER = ("The translation program did not start. Restart your PC, then open TASlation again. Pages already "
             "translated can still be read.")


def _settings(tmp_path, device: str = "cpu", engine: bool = True, model: str = "auto") -> Settings:
    """Settings whose translation program is a file of its own under *tmp_path* (``engine_path``) when *engine*, else
    a folder without one; the GPU asked for or not (``translator_device``: no look at this computer's card)."""
    program = tmp_path / "engine"
    program.mkdir(parents=True, exist_ok=True)
    if engine:
        (program / llama_server.EXE_NAME).write_bytes(b"MZ")
    return Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models", engine_path=str(program),
                    translator_device=device, translator_model=model)


def _engine(monkeypatch, **kwargs) -> FakeEngine:
    """The stand-in engine every translator of the test gets, its "server" at a loopback address nothing listens on
    (a start asks nothing of it), and a GPU of 6 GB or less as far as the KV cache's type goes."""
    monkeypatch.setattr(llama_server, "small_gpu", lambda: True)
    return use_engine(monkeypatch, FakeEngine(SimpleNamespace(url=f"http://127.0.0.1:{PORT}", port=PORT), **kwargs))


def _doctor(settings, capsys) -> tuple[bool, list[str], str]:
    ok = cli.doctor_engine(settings)
    captured = capsys.readouterr()
    return ok, captured.out.splitlines(), captured.err


def _model_line(model: str, state: str, which: str = 'for English (translator_model "auto")') -> str:
    return cli.MODEL_LINE.format(model=model, which=which, state=state)


def test_the_program_missing_is_said_and_nothing_is_started(tmp_path, monkeypatch, capsys):
    s = _settings(tmp_path, engine=False)
    install_model(monkeypatch, s.models_dir, PLAMO)
    engine = _engine(monkeypatch)
    ok, lines, _err = _doctor(s, capsys)
    assert not ok and lines == [
        cli.engine_missing(s.engine_path),  # (where it was looked for: the setting's folder)
        _model_line(PLAMO.id, "installed"),
        f"  installed: {PLAMO.id}"]
    assert lines[0] == (f"Translation program: MISSING ({llama_server.EXE_NAME} under {tmp_path / 'engine'}) -> run "
                        f"{cli.installer()} again")
    app = tmp_path / "app"  # (no setting: the program folder's engine folder, here one without the program)
    monkeypatch.setattr("taslation.config.REPO_DIR", app)
    s.engine_path = ""
    ok, lines, _err = _doctor(s, capsys)
    assert not ok and lines[0] == cli.engine_missing(app / llama_server.ENGINE_FOLDER)
    assert engine.asked == [] and engine.starts == 0


def test_the_missing_parts_are_said_with_the_system_s_program_and_installer():
    """Doctor's lines on what is missing name the system's program and installer: on Windows as before the port
    (install.ps1's final check reads MISSING and NOT INSTALLED in them), on Linux and macOS ``llama-server`` and
    install.sh - a person on a Mac is never sent to install.cmd."""
    from taslation import osys

    assert cli.engine_missing("C:/T/engine", osys.WINDOWS) == ("Translation program: MISSING (llama-server.exe under "
                                                               "C:/T/engine) -> run install.cmd again")
    assert cli.model_missing_how(osys.WINDOWS) == "NOT INSTALLED -> run install.cmd again"
    for system in (osys.MACOS, osys.LINUX):
        assert cli.engine_missing("/t/engine", system) == ("Translation program: MISSING (llama-server under "
                                                           "/t/engine) -> run install.sh again")
        assert cli.model_missing_how(system) == "NOT INSTALLED -> run install.sh again"
        assert cli.installer(system) == "install.sh"
    assert cli.installer() == ("install.cmd" if osys.family() == osys.WINDOWS else "install.sh")


def test_the_model_missing_is_said_and_nothing_is_started(tmp_path, monkeypatch, capsys):
    s = _settings(tmp_path)
    engine = _engine(monkeypatch)
    ok, lines, _err = _doctor(s, capsys)
    exe = Path(s.engine_path) / llama_server.EXE_NAME
    assert not ok and lines == [f"Translation program: {exe}", _model_line(PLAMO.id, cli.model_missing_how())]
    assert lines[1] == ("  translation model 'taslation-plamo3-translate-2b' for English (translator_model \"auto\"): "
                        f"NOT INSTALLED -> run {cli.installer()} again")
    assert engine.asked == []
    configured = _settings(tmp_path / "b", model=QWEN.id)
    install_model(monkeypatch, configured.models_dir, PLAMO)  # (PLaMo cannot stand in for the model the setting names)
    ok, lines, _err = _doctor(configured, capsys)
    assert not ok and lines[1:] == [_model_line(QWEN.id, cli.model_missing_how(), "configured"),
                                    f"  installed: {PLAMO.id}"]
    assert engine.asked == []


@pytest.mark.parametrize("device, where", [("gpu", "the GPU"), ("cpu", "the processor")])
def test_both_there_the_engine_answers_on_the_gpu_or_the_processor(tmp_path, monkeypatch, capsys, device, where):
    s = _settings(tmp_path, device=device)
    install_model(monkeypatch, s.models_dir, PLAMO)
    engine = _engine(monkeypatch)
    ok, lines, _err = _doctor(s, capsys)
    assert ok and lines[:3] == [f"Translation program: {Path(s.engine_path) / llama_server.EXE_NAME}",
                                _model_line(PLAMO.id, "installed"), f"  installed: {PLAMO.id}"]
    assert lines[3].startswith(f"  answers: {PLAMO.id!r} on {where}, started in ") and lines[3].endswith(" s")
    assert lines[4:] == [cli.DOCTOR_STARTED]
    assert cli.DOCTOR_STARTED == ("  (it was not running: it was started for this check, and is stopped again when "
                                  "the check ends)")
    assert engine.starts == 1 and engine.launches[0].gpu is (device == "gpu")
    assert engine.launches[0].model_id == PLAMO.id and engine.launches[0].kv_cache == ("q8_0" if device == "gpu"
                                                                                        else "f16")


def test_a_gpu_the_engine_could_not_use_is_said_with_its_reason(tmp_path, monkeypatch, capsys):
    """A driver too old for the CUDA build (`llama_server.driver_fault`): the reason, then the advice the window's
    dialog gives, in English (install.ps1 reads the first of the two lines alone)."""
    s = _settings(tmp_path, device="gpu")
    install_model(monkeypatch, s.models_dir, PLAMO)
    engine = _engine(monkeypatch, gpu_fails=REASON)
    ok, lines, err = _doctor(s, capsys)
    assert ok and lines[3].startswith(f"  answers: {PLAMO.id!r} on the processor, started in ")
    assert lines[4:] == [cli.DOCTOR_STARTED, f"  the GPU could not be used: {REASON}", cli.DOCTOR_DRIVER]
    assert cli.DOCTOR_DRIVER == ("  -> update the NVIDIA graphics driver (with the NVIDIA app or from NVIDIA's driver "
                                 "download page), then start TASlation again")
    assert engine.asked[0].gpu and not engine.launches[0].gpu and llama_server.gpu_unusable() == REASON
    assert "could not use the graphics card" in err  # (the translator's own note, ollama.gpu_unusable, on stderr)


@pytest.mark.parametrize("reason", ["CUDA error: out of memory", "it ended during its start on the GPU (exit code 1)",
                                    llama_server.GPU_MISSING_TEXT])
def test_a_gpu_that_could_not_be_used_for_another_reason_gets_no_driver_advice(tmp_path, monkeypatch, capsys, reason):
    s = _settings(tmp_path, device="gpu")
    install_model(monkeypatch, s.models_dir, PLAMO)
    _engine(monkeypatch, gpu_fails=reason)
    ok, lines, _err = _doctor(s, capsys)
    assert ok and lines[4:] == [cli.DOCTOR_STARTED, f"  the GPU could not be used: {reason}"]
    assert cli.DOCTOR_DRIVER not in lines


def test_a_model_standing_in_is_started_and_the_check_says_the_one_missing(tmp_path, monkeypatch, capsys):
    s = _settings(tmp_path)
    install_model(monkeypatch, s.models_dir, QWEN)  # (Qwen stands in for a language PLaMo writes)
    engine = _engine(monkeypatch)
    ok, lines, _err = _doctor(s, capsys)
    assert not ok and lines[1:4] == [_model_line(PLAMO.id, cli.model_missing_how()), f"  translating with {QWEN.id!r} "
                                     "for now", f"  installed: {QWEN.id}"]
    assert lines[4].startswith(f"  answers: {QWEN.id!r} on the processor, started in ")
    assert engine.launches[0].model_id == QWEN.id and engine.launches[0].chat


def test_a_server_another_taslation_runs_is_joined_and_left_to_it(tmp_path, monkeypatch, capsys):
    from taslation.translate.models import launch_for

    s = _settings(tmp_path)
    install_model(monkeypatch, s.models_dir, PLAMO)
    engine = _engine(monkeypatch)
    engine.serve(launch_for(s, PLAMO))  # (served before the check: another TASlation's server, joined)
    ok, lines, _err = _doctor(s, capsys)
    assert ok and lines[3:] == [f"  answers: {PLAMO.id!r} on the processor (started by another TASlation)"]
    assert engine.starts == 1


def test_an_engine_that_did_not_start_is_said(tmp_path, monkeypatch, capsys):
    s = _settings(tmp_path)
    install_model(monkeypatch, s.models_dir, PLAMO)
    _engine(monkeypatch, fail_with=llama_server.CODE_EXITED)
    ok, lines, _err = _doctor(s, capsys)
    said = english_templates()["health.ollama_no_answer"]  # (the system's own words: Windows' is NO_ANSWER)
    assert not ok and lines[3:] == [f"  it did not start: {said}"]
    assert english_templates(osys.WINDOWS)["health.ollama_no_answer"] == NO_ANSWER


def _finish_the_stand_in(monkeypatch, engine: FakeEngine) -> None:
    """`llama_server.finish_all` as it is for the engines of a process, for the stand-in (which is no `Engine` of the
    module's): its stop line when it served."""
    monkeypatch.setattr(llama_server, "finish_all", lambda: [line for line in (engine.finish(),) if line])


def test_doctor_stops_the_server_it_started_before_its_last_line(tmp_path, monkeypatch, capsys):
    s = _settings(tmp_path, device="gpu")
    install_model(monkeypatch, s.models_dir, PLAMO)
    engine = _engine(monkeypatch)
    _finish_the_stand_in(monkeypatch, engine)
    cli.cmd_doctor(SimpleNamespace(config=None), s)
    lines = capsys.readouterr().out.splitlines()
    answers = next(i for i, line in enumerate(lines) if line.startswith("  answers: "))
    assert lines[answers].startswith(f"  answers: {PLAMO.id!r} on the GPU, started in ")
    assert lines[answers + 1] == cli.DOCTOR_STARTED
    assert lines[-2:] == [llama_server.STOPPED, "Result: something is missing (see above)"]  # (no OCR model here)
    assert llama_server.STOPPED == "The translation program TASlation started was stopped."
    assert engine.stops == 1 and engine.served is None


def test_doctor_without_the_program_is_something_missing_and_stops_nothing(tmp_path, monkeypatch, capsys):
    s = _settings(tmp_path, engine=False)
    install_model(monkeypatch, s.models_dir, PLAMO)
    engine = _engine(monkeypatch)
    _finish_the_stand_in(monkeypatch, engine)
    assert cli.cmd_doctor(SimpleNamespace(config=None), s) == 1
    lines = capsys.readouterr().out.splitlines()
    assert cli.engine_missing(s.engine_path) in lines
    assert lines[-1] == "Result: something is missing (see above)" and llama_server.STOPPED not in lines
    assert engine.asked == [] and engine.stops == 0


def test_doctor_on_an_intel_mac_says_it_is_no_longer_supported(tmp_path, monkeypatch, capsys):
    s = _settings(tmp_path)
    monkeypatch.setattr(cli, "doctor_engine", lambda settings: True)
    monkeypatch.setattr(osys, "intel_mac", lambda: True)
    assert cli.cmd_doctor(SimpleNamespace(config=None), s) == 1
    lines = capsys.readouterr().out.splitlines()
    assert lines[1] == ("This computer: NOT SUPPORTED - Intel Macs are no longer supported: TASlation runs on Macs "
                        "with Apple silicon only.")
    assert lines[-1] == "Result: something is missing (see above)"
    monkeypatch.setattr(osys, "intel_mac", lambda: False)
    cli.cmd_doctor(SimpleNamespace(config=None), s)
    assert not [line for line in capsys.readouterr().out.splitlines() if "no longer supported" in line]


def test_a_doctor_look_that_fails_is_said_and_the_rest_goes_on(tmp_path, monkeypatch, capsys):
    s = _settings(tmp_path)

    def broken(settings):
        raise RuntimeError("the look failed")

    monkeypatch.setattr(cli, "doctor_engine", broken)
    assert cli.cmd_doctor(SimpleNamespace(config=None), s) == 1
    lines = capsys.readouterr().out.splitlines()
    assert "Translation program: error the look failed" in lines
    assert lines[-1] == "Result: something is missing (see above)"


def test_doctor_names_the_third_reader_that_reads_and_says_when_it_is_the_one_before(tmp_path, monkeypatch, capsys):
    """An update from 2.2.1 that has not fetched manga-ocr-base-CPT yet reads with three all the same, CPT-flex the
    third: doctor names it and says how to read better; with the new one there, it names that one alone."""
    from taslation.config import OCR_CHARSPOT, OCR_CPT, OCR_CPT_FLEX, OCR_NAR

    s = _settings(tmp_path)
    monkeypatch.setattr(cli, "doctor_engine", lambda settings: True)  # (the OCR's lines are what this looks at)

    def install(model):
        (s.models_dir / model.dirname).mkdir(parents=True)
        for name in model.required:
            (s.models_dir / model.dirname / name).write_text("{}")

    for model in (OCR_CHARSPOT, OCR_NAR, OCR_CPT_FLEX):
        install(model)
    cli.cmd_doctor(SimpleNamespace(config=None), s)
    lines = capsys.readouterr().out.splitlines()
    ready = next(i for i, line in enumerate(lines) if line.startswith("OCR model: ready"))
    assert lines[ready + 1:ready + 3] == [
        "  and manga-ocr-nar-small, manga-ocr-base-CPT-flex (the same licence)",
        "  manga-ocr-base-CPT, the third reader of this version, is not installed: manga-ocr-base-CPT-flex, the one "
        f"before it, reads in its place -> run {cli.installer()} again to read better"]
    install(OCR_CPT)
    cli.cmd_doctor(SimpleNamespace(config=None), s)
    lines = capsys.readouterr().out.splitlines()
    ready = next(i for i, line in enumerate(lines) if line.startswith("OCR model: ready"))
    assert lines[ready + 1] == "  and manga-ocr-nar-small, manga-ocr-base-CPT (the same licence)"
    assert not any("CPT-flex" in line for line in lines)


def test_doctor_names_microsoft_s_runtime_only_where_a_dll_of_it_is_missing(tmp_path, monkeypatch):
    """On Windows, one line when a DLL of the Microsoft Visual C++ v14 Redistributable (x64) that PyTorch and the
    translation program load is not in System32, naming the fix (install.ps1's final check reads MISSING in it);
    nothing where all are there, and nothing on Linux and macOS."""
    system = tmp_path / "System32"
    system.mkdir()
    for name in cli.VC_RUNTIME_DLLS:
        (system / name).write_bytes(b"MZ")
    monkeypatch.setattr(osys, "is_windows", lambda: True)
    assert cli.vc_runtime_line(system) is None
    (system / "msvcp140_atomic_wait.dll").unlink()
    (system / "vcruntime140_threads.dll").unlink()
    assert cli.vc_runtime_line(system) == (
        "Microsoft Visual C++ v14 Redistributable (x64): MISSING (msvcp140_atomic_wait.dll, vcruntime140_threads.dll "
        f"not in {system}) -> run install.cmd again to install it, or install it from "
        "https://aka.ms/vc14/vc_redist.x64.exe")
    monkeypatch.setattr(osys, "is_windows", lambda: False)
    assert cli.vc_runtime_line(system) is None


def test_doctor_says_the_missing_runtime_before_torch_s_line_and_something_is_missing(tmp_path, monkeypatch, capsys):
    s = _settings(tmp_path)
    monkeypatch.setattr(cli, "doctor_engine", lambda settings: True)
    cli.cmd_doctor(SimpleNamespace(config=None), s)
    lines = capsys.readouterr().out.splitlines()
    assert not any(line.startswith("Microsoft Visual C++") for line in lines)  # (this computer has it, or no Windows)
    line = cli.VC_RUNTIME_MISSING.format(dlls="msvcp140.dll", folder="C:\\Windows\\System32", url=cli.VC_RUNTIME_URL)
    monkeypatch.setattr(cli, "vc_runtime_line", lambda: line)
    assert cli.cmd_doctor(SimpleNamespace(config=None), s) == 1
    lines = capsys.readouterr().out.splitlines()
    assert lines.count(line) == 1 and lines.index(line) < next(i for i, x in enumerate(lines) if x.startswith("  torch"))
    assert lines[-1] == "Result: something is missing (see above)"
