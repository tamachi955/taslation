"""tools/prompt_replay.py on a tiny dataset (tests/test_openmantra.write_dataset): the gold answers need no server, and
the live answers come from PLaMo's translator served by the engine of the process - here a fake engine over a fake
llama-server (tests/fake_engine.py, tests/fake_llama_server.py) -, whose counts of each request (the prompt's tokens
it computed and those it held) are set beside the tool's own."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import openmantra  # noqa: E402
import prompt_replay  # noqa: E402

from fake_engine import FakeEngine, install_model, use_engine  # noqa: E402
from fake_llama_server import FakeLlamaServer  # noqa: E402
from test_openmantra import write_dataset  # noqa: E402


@pytest.fixture
def groups(tmp_path):
    write_dataset(tmp_path / "om")
    return openmantra.by_series(openmantra.load(tmp_path / "om"))


def test_gold_answers_ask_no_server(settings, groups, monkeypatch):
    from taslation.translate import models

    monkeypatch.setattr(models, "engine_for", lambda s: pytest.fail("no engine for the gold answers"))
    out = prompt_replay.run_pages(settings, groups, "gold", None, 0)
    assert out["requests"] > 0 and out["lines"] > 0 and "server" not in out


def test_ask_again_after_every_page_leaves_the_readings_requests_as_they_were(settings, groups):
    import taslation.pipeline as pipe_mod

    own = pipe_mod.Pipeline.__dict__["_translate_regions"]
    plain = prompt_replay.run_pages(settings, groups, "gold", None, 0)
    asked = prompt_replay.run_pages(settings, groups, "gold", None, 0, ask_again=1)
    assert pipe_mod.Pipeline.__dict__["_translate_regions"] is own  # (the page's regions no longer kept)
    pages = sum(len(v) for v in groups.values())
    assert asked["kinds"].get("ask-again") == pages and "ask-again" not in plain["kinds"]
    assert asked["main_prompts"] == plain["main_prompts"]  # (nothing of it kept for the reading's next request)
    # Ask again of a page's first line: the reading's own prompt of it, which parts from what the server holds after
    # the page only where that line's request did
    assert asked["reasons"]["ask-again"]["details"]


def test_live_answers_come_from_the_engine_with_its_counts(settings, groups, monkeypatch, tmp_path):
    from taslation.translate import models

    settings.models_dir = tmp_path / "models"  # (this test's folder: the model's stand-in file goes there)
    install_model(monkeypatch, settings.models_dir, models.PLAMO)
    monkeypatch.setattr(models, "on_gpu", lambda s: False)  # (no look at this computer's GPU)
    with FakeLlamaServer() as fake:
        engine = use_engine(monkeypatch, FakeEngine(fake))
        out = prompt_replay.run_pages(settings, groups, "live", 3, 0)
        completions = [r for r in fake.requests if "prompt" in r]
    assert engine.starts == 1 and engine.launches[0].model_id == models.PLAMO.id and not engine.launches[0].gpu
    assert completions and {r.get("seed") for r in completions} >= {3}  # (the seed the tool was given)
    rows = out["server_rows"]
    assert len(rows) == len(completions) == sum(v["requests"] for v in out["server"].values())
    assert all(r["computed_n"] is not None and r["cached_n"] is not None for r in rows)
    assert all(r["prompt_eval_count"] == r["computed_n"] + r["cached_n"] for r in rows)  # (the whole prompt)
    assert engine.stops == 1  # (the run's end lets the server go: `release_now`)


def test_the_tool_takes_no_server_of_its_own_any_more():
    for old in (["--url", "http://127.0.0.1:11435"], ["--start-ollama", "11436"]):
        with pytest.raises(SystemExit):
            prompt_replay.main(["--root", "nowhere", *old])
