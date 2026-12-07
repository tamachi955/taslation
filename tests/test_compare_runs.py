"""The comparison of two evaluation arms (tools/compare_runs.py), the seed option of the translator, and the eval's
book mode and repeated runs (tools/openmantra_eval.py) with a fake llama-server served by a fake engine
(tests/fake_llama_server.py, tests/fake_engine.py)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import compare_runs  # noqa: E402
import openmantra  # noqa: E402
import openmantra_eval  # noqa: E402

from fake_engine import FakeEngine, install_model  # noqa: E402
from fake_llama_server import FakeLlamaServer  # noqa: E402
from test_openmantra import write_dataset  # noqa: E402

LINES = [120, 300, 250, 400, 180]


def synthetic(effect: float, runs: int, rng: np.random.Generator, series_sd: float = 1.2) -> tuple[np.ndarray, np.ndarray]:
    """chrF per (run, series) of two arms: every series has its own level, every run moves every series by a noise
    of *series_sd* (as one early reply shifts a whole series); arm B is *effect* higher."""
    level = rng.uniform(25, 35, size=len(LINES))
    a = level + rng.normal(0, series_sd, size=(runs, len(LINES)))
    b = level + effect + rng.normal(0, series_sd, size=(runs, len(LINES)))
    return a, b


def arm(matrix: np.ndarray, seeds=None) -> dict:
    names = [f"s{i}" for i in range(matrix.shape[1])]
    runs = [{"seed": None if seeds is None else seeds[k],
             "series": {n: {"lines": LINES[i], "chrf": float(matrix[k, i])} for i, n in enumerate(names)}}
            for k in range(matrix.shape[0])]
    return {"runs": runs, "settings": [{}]}


# ----------------------------------------------------------------------------------------------- bootstrap
def test_bootstrap_finds_a_known_effect():
    rng = np.random.default_rng(1)
    a, b = synthetic(3.0, 5, rng)
    res = compare_runs.compare(arm(a), arm(b), n_boot=4000)
    boot = res["bootstrap"]
    assert boot["lo"] > 0 and boot["lo"] < boot["diff"] < boot["hi"]
    assert 1.5 < boot["diff"] < 4.5
    assert res["called"] and res["significant"] and res["verdict"].startswith("significant")
    assert 0.3 < res["sd"]["a"]["per_series"] < 2.5  # the run-to-run noise the data was made with


def test_bootstrap_on_pure_noise_is_rarely_significant():
    rng = np.random.default_rng(2)
    hits = 0
    for _ in range(40):
        a, b = synthetic(0.0, 3, rng)
        res = compare_runs.compare(arm(a), arm(b), n_boot=1000, seed=int(rng.integers(1 << 30)))
        assert res["called"]
        hits += res["significant"]
    assert hits <= 6  # a 95 % interval: about 2 of 40 by chance; a page bootstrap would call most of them


def test_noise_moving_whole_series_widens_the_interval():
    rng = np.random.default_rng(3)
    a, b = synthetic(0.0, 4, rng, series_sd=0.1)
    narrow = compare_runs.bootstrap(a, b, LINES, 2000)
    a, b = synthetic(0.0, 4, rng, series_sd=2.0)
    wide = compare_runs.bootstrap(a, b, LINES, 2000)
    assert wide["hi"] - wide["lo"] > 4 * (narrow["hi"] - narrow["lo"])


def test_bootstrap_value_is_the_line_weighted_mean_difference():
    a = np.array([[10.0, 20.0], [12.0, 22.0]])
    b = np.array([[11.0, 30.0], [13.0, 32.0]])
    boot = compare_runs.bootstrap(a, b, [1, 3], 200)
    assert boot["diff"] == pytest.approx((1 * 1 + 3 * 10) / 4)
    with pytest.raises(ValueError):
        compare_runs.bootstrap(a, b[:, :1], [1, 3])


def test_too_few_runs_are_not_called_without_the_same_fixed_seeds():
    rng = np.random.default_rng(4)
    a, b = synthetic(6.0, 1, rng)
    res = compare_runs.compare(arm(a), arm(b), n_boot=1000)
    assert not res["called"] and not res["significant"]
    assert res["verdict"].startswith("not called") and "3 runs" in res["verdict"]
    assert res["sd"]["a"]["overall"] is None
    assert any("one run" in c for c in res["caveats"])
    assert "not called" in compare_runs.report(res)
    # the same fixed seeds in both arms: one run each may be called (the eval writes no notes: "" for every run)
    res = compare_runs.compare(arm(a, [7]), arm(b, [7]), n_boot=1000)
    assert res["same_seeds"] and res["called"] and "same fixed seeds in both arms: yes" in compare_runs.report(res)
    # different seeds, or no fixed seed, are not the same conditions
    assert not compare_runs.compare(arm(a, [7]), arm(b, [8]), n_boot=200)["called"]
    assert not compare_runs.compare(arm(a, [None]), arm(b, [None]), n_boot=200)["called"]


def test_runs_of_the_end_to_end_arm():
    run = {"seed": 1, "series": {"x": {"lines": 10, "chrf": 40.0}},
           "e2e": {"series": {"x": {"lines": 10, "chrf": 35.0}}, "series_lenient": {"x": {"lines": 9, "chrf": 38.0}}}}
    data = {"translation": {"run_results": [run]}}
    assert compare_runs.runs_of(data)[0]["series"]["x"]["chrf"] == 40.0
    assert compare_runs.runs_of(data, "e2e")[0]["series"]["x"]["chrf"] == 35.0
    assert compare_runs.runs_of(data, "e2e_lenient")[0]["series"]["x"] == {"lines": 9, "chrf": 38.0}
    with pytest.raises(ValueError):
        compare_runs.runs_of({"translation": {"run_results": [{"seed": 1, "series": {}}]}}, "e2e")
    with pytest.raises(ValueError):
        compare_runs.runs_of({"translation": {"run_results": [{"seed": 1, "e2e": run["e2e"]}]}})


def test_runs_of_an_old_results_file():
    old = {"translation": {"model": "m"}, "summary": {"by_series": {
        "x": {"translation": {"lines": 10, "chrf": 30.5}}, "y": {"pages": 1}}}}
    assert compare_runs.runs_of(old) == [{"seed": None, "series": {"x": {"lines": 10, "chrf": 30.5}}}]
    with pytest.raises(ValueError):
        compare_runs.runs_of({"translation": {"error": "the translation engine did not start"}})


# ------------------------------------------------------------------------------------------------ the seed
def test_the_seed_reaches_the_payload_only_when_set():
    from taslation.translate import ChatTranslator

    with FakeLlamaServer() as fake:
        ChatTranslator(fake.url, "qwen3.5:4b").translate_page(["こんにちは"])
        assert "seed" not in fake.requests[-1]  # the app: no seed, a fresh draw
        tr = ChatTranslator(fake.url, "qwen3.5:4b", seed=41)
        tr.translate_page(["こんにちは"])
        assert fake.requests[-1]["seed"] == 41


# ------------------------------------------------------------------------------------- page by page and runs
def test_a_series_is_translated_page_by_page_as_reading_does_it(tmp_path, settings):
    from taslation.translate.simple import DictTranslator

    write_dataset(tmp_path / "om")
    pages = openmantra.by_series(openmantra.load(tmp_path / "om"))["series_a"]
    geos = [[None] * len(p.bubbles) for p in pages]
    tr = DictTranslator({"こんにちは": "Hello"}, default="X")
    stats = openmantra_eval._Stats()
    said = []
    out = openmantra_eval.translate_series_page(settings, tr, "series_a", pages, geos, stats, said.append)
    assert tr.calls and len(out) == len(pages) and stats.requests_failed == 0
    assert [line.split(" translated,")[0] for line in said] == [f"  series_a: page {k}/{len(pages)}"
                                                                for k in range(1, len(pages) + 1)]  # (one a page)
    assert all(kw["notes"] == "" for kw in tr.kwargs)  # no series sheet, and no notes of the model's


def test_runs_with_a_seed(tmp_path, monkeypatch):
    from taslation.translate import models

    write_dataset(tmp_path / "om")
    monkeypatch.setattr(openmantra_eval.netguard, "install", lambda *a, **k: None)
    monkeypatch.setenv("TASLATION_MODELS_DIR", str(tmp_path / "models"))  # (the tool's settings: this test's folder)
    install_model(monkeypatch, tmp_path / "models", models.QWEN)  # (Qwen installed, PLaMo not)
    monkeypatch.setattr(models, "on_gpu", lambda settings: False)  # (no look at this computer's GPU)
    with FakeLlamaServer() as fake:
        engine = FakeEngine(fake)
        real = models.make_translator

        def at_fake(settings, model=None, *, seed=None, **_others):
            return real(settings, model, seed=seed, engine=engine)  # (the app's translator, served by the fake)

        monkeypatch.setattr(models, "make_translator", at_fake)
        common = ["--root", str(tmp_path / "om"), "--no-ocr", "--detect-model", "off", "--model", "qwen3.5:4b",
                  "--runs", "2", "--seed", "5"]
        a_out, b_out = tmp_path / "a.json", tmp_path / "b.json"
        assert openmantra_eval.main(common + ["--out", str(a_out)]) == 0
        seeds = {r.get("seed") for r in fake.requests if r.get("messages")}
        assert seeds == {5, 6}  # run k: seed + k - 1
        assert not [r for r in fake.requests if r.get("messages") and "Pages:" in r["messages"][-1]["content"]]
        assert engine.starts == 1 and engine.launches[0].model_id == "qwen3.5:4b"
        assert openmantra_eval.main(common + ["--out", str(b_out)]) == 0

    a = json.loads(a_out.read_text(encoding="utf-8"))
    runs = a["translation"]["run_results"]
    started = a["translation"]["server_started"]  # (the engine made to serve the model before the first page)
    assert started["setup"]["model_id"] == "qwen3.5:4b" and started["setup"]["gpu"] is False
    assert started["port"] == fake.port and started["start_s"] >= 0 and "error" not in started
    # (what every request sent besides its prompt, the seed at the start; the fake engine has no program, no log)
    assert started["launch"]["sampling"] == {"temperature": 0.2, **models.sampling_of(models.QWEN), "seed": 5}
    assert started["launch"]["args"] is None and started["launch"]["backends"] is None
    assert isinstance(a["translation"]["engine"], str) and "ollama" not in a["translation"]
    assert [r["seed"] for r in runs] == [5, 6] and [r["notes"] for r in runs] == ["none", "none"]
    assert a["translation"]["translator"] == "ChatTranslator" and runs[0]["speed"]["requests"] > 0
    assert set(runs[0]["series"]) == {"series_a", "series_b"}
    assert "A short story" not in a_out.read_text(encoding="utf-8")
    res = compare_runs.compare(compare_runs.load_arm([a_out]), compare_runs.load_arm([b_out]), n_boot=200)
    assert res["same_seeds"] and res["called"] and not res["significant"]  # the same fixed seeds: called
    assert res["bootstrap"]["diff"] == 0.0  # the fake answers alike
    assert compare_runs.main([str(a_out), str(b_out)]) == 0


# --------------------------------------------------------------------------------------- the engine of the eval
def test_the_eval_takes_no_server_of_its_own_any_more():
    """The engine TASlation starts is the eval's only server: the address of another and a starter's port are gone."""
    for old in (["--url", "http://127.0.0.1:11435"], ["--start-ollama", "11436"], ["--ollama-window-cache", "off"]):
        with pytest.raises(SystemExit):
            openmantra_eval.main(["--no-translate", *old])


def test_a_start_that_fails_is_the_translation_error():
    """No model file: nothing is started and the error says so; a start that fails: the error with the code of what
    the translator said."""
    from taslation.config import Settings
    from taslation.messages import Message
    from taslation.translate.base import TranslationError

    class Translator:
        model = "taslation-plamo3-translate-2b"
        engine = None
        present = False
        started = 0

        def has_model(self, name):
            return self.present

        def ensure_loaded(self, cancel=None, on_slow=None, quiet=False):
            self.started += 1
            raise TranslationError(Message("translator.model_missing"))

    tr = Translator()
    assert openmantra_eval.start_engine(tr, Settings()) == {"error": f"the model {tr.model} is not installed"}
    assert tr.started == 0  # (nothing started for a model that is not there)
    tr.present = True
    assert openmantra_eval.start_engine(tr, Settings()) == {
        "error": "the translation engine did not start (translator.model_missing)"}


def test_the_engine_release_is_read_from_the_installers_record(tmp_path):
    """``translation.engine``: the release the installer wrote into the engine folder (`setup_models.ENGINE_STAMP`),
    looked for up from the program's folder; the program's name alone without it, nothing without a program."""
    sys.path.insert(0, str(ROOT))
    import setup_models
    from taslation import llama_server
    from taslation.config import Settings

    assert openmantra_eval.ENGINE_STAMP == setup_models.ENGINE_STAMP
    engine = tmp_path / "engine"
    (engine / "llama-b1-bin-win-cpu-x64").mkdir(parents=True)
    (engine / "llama-b1-bin-win-cpu-x64" / llama_server.EXE_NAME).write_bytes(b"")  # (llama-server.exe on Windows)
    s = Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models")
    s.engine_path = str(engine)
    assert openmantra_eval.engine_release(s) == f"{llama_server.EXE_NAME} (no installer's record)"
    (engine / setup_models.ENGINE_STAMP).write_text(json.dumps({"tag": "b00001", "variant": "cpu"}), encoding="utf-8")
    assert openmantra_eval.engine_release(s) == "llama.cpp b00001 (cpu)"
    s.engine_path = str(tmp_path / "nowhere")
    assert openmantra_eval.engine_release(s) == ""


def test_the_launch_is_recorded_with_file_names_alone_the_sampling_sent_and_the_backends_the_log_names(tmp_path):
    """``translation.server_started.launch`` (`openmantra_eval.launch_record`): the server's command line as the
    engine builds it, the program's and the model's file names without their folders; the temperature, the model's
    sampling and the seed every request sends; the backends and the processor's line from the server's log, file
    names alone. Nothing of a log for a server this engine did not start."""
    from types import SimpleNamespace

    from taslation import llama_server

    log = tmp_path / "engine.log"
    log.write_text("build: 1 (abc) with a compiler for x86_64\n"
                   "load_backend: loaded RPC backend from C:\\Users\\someone\\engine\\ggml-rpc.dll\n"
                   "load_backend: loaded CPU backend from C:\\Users\\someone\\engine\\ggml-cpu-haswell.dll\n"
                   "system info: n_threads = 4, n_threads_batch = 4, total_threads = 4\n"
                   "system_info: n_threads = 4 (n_threads_batch = 4) / 4 | CPU : SSE3 = 1 | AVX2 = 1 | \n",
                   encoding="utf-8")
    launch = llama_server.Launch.make(tmp_path / "someone" / "models" / "plamo.gguf", "taslation-plamo3-translate-2b",
                                      8192, False).at(50123)
    engine = SimpleNamespace(exe=tmp_path / "someone" / "engine" / "llama-server.exe", launch=launch, _last_log=log)
    tr = SimpleNamespace(temperature=0.2, sampling={"top_k": 40, "top_p": 0.9, "min_p": 0.0}, seed=5)
    out = openmantra_eval.launch_record(tr, engine)
    assert out["args"] == [Path(a).name if k in (0, 2) else a for k, a in enumerate(launch.args(engine.exe))]
    assert out["args"][:3] == ["llama-server.exe", llama_server.FLAGS["model"], "plamo.gguf"]
    assert "50123" in out["args"] and llama_server.FLAGS["device"] in out["args"]
    assert out["sampling"] == {"temperature": 0.2, "top_k": 40, "top_p": 0.9, "min_p": 0.0, "seed": 5}
    assert out["backends"] == [["RPC", "ggml-rpc.dll"], ["CPU", "ggml-cpu-haswell.dll"]]
    assert out["system"] == ["system info: n_threads = 4, n_threads_batch = 4, total_threads = 4",
                             "system_info: n_threads = 4 (n_threads_batch = 4) / 4 | CPU : SSE3 = 1 | AVX2 = 1 |"]
    assert "someone" not in json.dumps(out) and str(tmp_path) not in json.dumps(out)
    # a server another TASlation started (no log of this engine's), and no engine at all
    joined = openmantra_eval.launch_record(tr, SimpleNamespace(exe=engine.exe, launch=launch, _last_log=None))
    assert joined["args"] == out["args"] and joined["backends"] is None and joined["system"] is None
    none = openmantra_eval.launch_record(SimpleNamespace(temperature=0.2, sampling=None, seed=None), None)
    assert none == {"args": None, "sampling": {"temperature": 0.2, "seed": None}, "backends": None, "system": None}
