"""Giving the GPU back (`ChatTranslator.release_now`, ``translator_device``): where the engine runs the model - the GPU
where this computer has an NVIDIA one, unless the setting says "gpu" or "cpu" - for both translators, carried by the
launch alone (no request says anything of it); `release_now` (the end of a live run of tools/prompt_replay.py)
stopping the server TASlation's translator was served by, also with ``keep_alive`` "-1", and nothing for one that used
none; the setting checked and read from the file (the Settings dialog does not hold it). A fake engine over a fake
llama-server: no process is started."""
from __future__ import annotations

import json

import pytest
from fake_engine import FakeEngine, use_engine
from fake_llama_server import FakeLlamaServer, free_port

from taslation import devices, llama_server, netguard
from taslation.config import ConfigError, Settings
from taslation.translate import ChatTranslator
from taslation.translate.models import PLAMO, QWEN, make_translator
from taslation.translate.plamo import PlamoTranslator
from taslation.ui.dialogs import settings as dlg

MODEL = QWEN.id


@pytest.fixture
def fake():
    with FakeLlamaServer() as server:
        netguard.install(allowed_ports={server.port}, audit_hook=False)
        try:
            yield server
        finally:
            netguard.uninstall()


@pytest.fixture
def engine(fake, monkeypatch, tmp_path):
    """The engine every translator of the test is served by; this computer as one with a 6 GB NVIDIA GPU."""
    monkeypatch.setattr(devices, "nvml_memory_mib", lambda: 6144)
    monkeypatch.setattr(llama_server, "small_gpu", lambda: True)
    return use_engine(monkeypatch, FakeEngine(fake))


def _settings(tmp_path, **more) -> Settings:
    return Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models", **more)


# ------------------------------------------------------------------ the setting
def test_the_device_is_empty_by_default_and_the_former_layers_are_read_as_a_device(tmp_path):
    assert Settings().translator_device == ""
    for good in ("", "gpu", "cpu"):
        Settings(state_dir=tmp_path, translator_device=good).validate()
    for bad in ("0", "20", "GPU0", "auto"):
        with pytest.raises(ConfigError, match="translator_device"):
            Settings(state_dir=tmp_path, translator_device=bad).validate()
    path = tmp_path / "taslation.toml"
    for text, device in (("ollama_num_gpu = 0\n", "cpu"), ('ollama_num_gpu = "0"\n', "cpu"),
                         ('ollama_num_gpu = "20"\n', ""), ("ollama_num_gpu = 999\n", ""),
                         ('ollama_num_gpu = "0"\ntranslator_device = "gpu"\n', "gpu")):  # (the new name wins)
        path.write_text(text, encoding="utf-8")
        loaded = Settings.from_toml(path)
        assert loaded.translator_device == device and loaded.ignored_keys == ()
        loaded.validate()


# ------------------------------------------------------------------ where the engine runs the model
def test_without_the_setting_the_model_runs_on_the_gpu_where_there_is_one(engine, fake, tmp_path, monkeypatch):
    tr = make_translator(_settings(tmp_path, translator_model=MODEL))
    assert isinstance(tr, ChatTranslator) and tr.launch.gpu and tr.launch.kv_cache == "q8_0"
    assert tr.translate_page(["はい"]) == ["T:はい"]
    assert engine.served.gpu and tr.gpu_share() == 1.0
    sent = json.dumps(fake.requests)
    assert "n_gpu_layers" not in sent and "num_gpu" not in sent  # (the launch says it: no request does)
    monkeypatch.setattr(devices, "nvml_memory_mib", lambda: 0)  # (no NVIDIA GPU, nor a program for another's)
    monkeypatch.setattr("taslation.translate.models.engine_kind", lambda _settings: "")
    assert not make_translator(_settings(tmp_path, translator_model=MODEL)).launch.gpu


@pytest.mark.parametrize("setting, gpu", [("cpu", False), ("gpu", True)])
def test_with_the_setting_the_engine_runs_the_model_where_it_says(engine, fake, tmp_path, monkeypatch, setting, gpu):
    monkeypatch.setattr(devices, "nvml_memory_mib", lambda: 0 if gpu else 6144)  # (whatever the computer has)
    tr = make_translator(_settings(tmp_path, translator_model=MODEL, translator_device=setting))
    assert tr.launch.gpu is gpu
    args = tr.launch.at(50200).args("llama-server.exe")
    assert args[args.index("-ngl") + 1] == ("99" if gpu else "0") and (("-dev" in args) is not gpu)
    tr.translate_page(["はい"])
    tr.translate_page(["いいえ"])
    assert engine.starts == 1 and engine.served.gpu is gpu and len(fake.requests) == 2
    assert tr.gpu_share() == (1.0 if gpu else 0.0)


def test_plamo_runs_where_the_setting_says_and_its_requests_say_nothing_of_it(engine, fake, tmp_path):
    plain = make_translator(_settings(tmp_path))
    assert isinstance(plain, PlamoTranslator) and plain.launch.gpu and plain.launch.model_id == PLAMO.id
    assert plain.translate_page(["はい"]) == ["T:はい"]
    assert "n_gpu_layers" not in json.dumps(fake.requests[-1])
    plain.release_now()
    on_cpu = make_translator(_settings(tmp_path, translator_device="cpu"))
    assert not on_cpu.launch.gpu
    on_cpu.translate_page(["はい"])
    assert engine.starts == 2 and not engine.served.gpu and engine.served.model_id == PLAMO.id


# ------------------------------------------------------------------ releasing the model now
def test_release_now_stops_plamo_s_server(engine, tmp_path):
    tr = make_translator(_settings(tmp_path))
    tr.translate_page(["はい"])
    assert tr.release_now() == [PLAMO.id]
    assert engine.stops == 1 and engine.served is None


def test_release_now_stops_the_server_taslation_s_translator_was_served_by(engine, tmp_path):
    tr = make_translator(_settings(tmp_path, translator_model=MODEL))
    tr.translate_page(["はい"])
    assert tr.release_now() == [MODEL]
    assert engine.stops == 1 and engine.served is None
    assert tr.release_now() == [] and engine.stops == 1  # nothing used since: nothing is asked to go
    tr.translate_page(["いいえ"])  # the next translation starts it again, as ever
    assert engine.starts == 2 and engine.served is not None


def test_release_now_stops_nothing_for_a_translator_that_used_no_model(engine, tmp_path):
    tr = make_translator(_settings(tmp_path, translator_model=MODEL))
    engine.serve(tr.launch)  # served for someone else (another translator of the session)
    assert tr.release_now() == [] and engine.stops == 0 and engine.served is not None


def test_release_now_stops_a_model_kept_for_good_too(engine, tmp_path):
    tr = make_translator(_settings(tmp_path, translator_model=MODEL, translator_keep_alive="-1"))
    tr.warm_up()
    tr.release()  # the end of a run: kept for good
    assert engine.served is not None and engine.stops == 0
    assert tr.release_now() == [MODEL] and engine.served is None


def test_release_now_skips_a_server_gone_already_and_a_translator_without_an_engine(engine, tmp_path):
    tr = make_translator(_settings(tmp_path, translator_model=MODEL))
    tr.translate_page(["はい"])
    engine.served = None  # its idle timer ran out
    assert tr.release_now() == [] and engine.stops == 0
    port = free_port()  # nothing listens there
    gone = ChatTranslator(f"http://127.0.0.1:{port}", MODEL, timeout=1.0)
    assert gone.release_now() == []


# ------------------------------------------------------------------ the Settings dialog
@pytest.fixture
def in_force(tmp_path, monkeypatch):
    monkeypatch.setattr(dlg, "place_window", lambda win, parent=None: None)
    return Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models", config_path=tmp_path / "taslation.toml")


def test_a_file_with_the_former_name_loads_and_is_not_written_again(hidden_root, in_force):
    """A file that sets ``translator_device`` by its former name ``ollama_num_gpu`` loads ("cpu"), and the System
    page neither shows it nor writes it again: no dialog offers ``translator_device``."""
    in_force.config_path.write_text("ollama_num_gpu = 0\n", encoding="utf-8")
    loaded = Settings.from_toml(in_force.config_path).with_overrides(state_dir=in_force.state_dir,
                                                                    models_dir=in_force.models_dir)
    assert loaded.translator_device == "cpu" and loaded.ignored_keys == ()
    d = dlg.SettingsDialog(hidden_root, loaded)
    assert "translator_device" not in d.values()
    assert not hasattr(d.system, "num_gpu") and d.changed() == {}
