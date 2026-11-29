"""tools/cpt_gpu_bench.py, the developer's measuring of CPT on the GPU: the crops it reads, how it counts the weights
and the times, what it refuses (beside another TASlation) and what it does without CUDA. No model, no GPU."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import cpt_gpu_bench as bench  # noqa: E402


def test_it_reads_the_sample_pages_text_boxes():
    pieces = bench.crops()
    assert len(pieces) == bench.CROPS and all(p.width > 8 and p.height > 8 for p in pieces)


def test_the_weights_are_counted_once_each_and_the_times_as_median_p90_and_max():
    import torch

    from taslation.ocr import cpt

    net = object.__new__(cpt.CptNet)
    word = torch.zeros(1024, 256)  # 1 MiB in fp32
    net.__dict__.update(word=word, out=(word, torch.zeros(1024)), dec=[{"q": (torch.zeros(256, 1024), None)}],
                        _pe={(1, 1): torch.zeros(1024, 1024)})
    assert bench.weights_mib(net) == 2 + 4 / 1024
    assert bench.spread([float(v) for v in range(1, 11)]) == "median 5.5, p90 9.0, max 10.0"
    assert bench.mib(None) == "?" and bench.mib(423.6) == "424"


def test_it_does_not_start_beside_another_taslation(monkeypatch, capsys):
    import standin_viewer as sv

    monkeypatch.setattr(sv, "command_lines", lambda: [(4242, "pythonw.exe -m taslation gui")])  # (a person's window)
    monkeypatch.setattr(sv, "processes", lambda: [])
    monkeypatch.setattr(bench, "measure", lambda *a: 1 / 0)  # (nothing measured)
    assert bench.main([]) == sv.REFUSED and "4242" in capsys.readouterr().err


def test_without_cuda_it_measures_nothing_and_leaves_no_state_folder(tmp_path, monkeypatch, capsys):
    import tempfile

    import standin_viewer as sv
    import torch

    monkeypatch.setattr(sv, "command_lines", lambda: [])
    monkeypatch.setattr(sv, "processes", lambda: [])
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    monkeypatch.setenv("TASLATION_STATE_DIR", str(tmp_path / "suite"))  # (given back after the test: the tool sets it)
    monkeypatch.delenv("SELFTRANS_STATE_DIR", raising=False)
    state = tmp_path / "state"
    monkeypatch.setattr(tempfile, "mkdtemp", lambda prefix="": str(state.mkdir() or state))
    assert bench.main(["--models", str(tmp_path / "models")]) == bench.NO_CUDA
    assert "no CUDA GPU" in capsys.readouterr().err and not state.exists()
