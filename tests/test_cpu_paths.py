"""The processor's ways that differ by system: charspot's layout on the processor (channels-last with oneDNN, as on
Windows and Linux's x86 builds of torch; the usual layout and its depthwise layers by torch's own kernel or by unfold
where torch has no oneDNN, as on Apple silicon) - the same numbers either way, its tensors shared, the GPU's copies
made as before -, and the OpenMP limit of LaMa's pass after the page (`render.artwork._omp_threads`), which finds the
library torch runs on in this process on each system. On the processor alone; the real model's test needs it
installed."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import requires_ocr

torch = pytest.importorskip("torch")

from taslation.ocr import charspot  # noqa: E402
from taslation.render import artwork  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.filterwarnings("ignore:TF32 acceleration")  # (torch's oneDNN switch says it on Windows)


def _small_dense():
    """A network of charspot's kind of layers: a stem, depthwise layers of stride 1 and 2 with and without bias, a
    pointwise one."""
    from torch import nn

    torch.manual_seed(0)
    net = nn.Sequential(nn.Conv2d(3, 16, 3, 2, 1), nn.ReLU(), nn.Conv2d(16, 16, 3, 1, 1, groups=16),
                        nn.Conv2d(16, 32, 1), nn.Hardswish(), nn.Conv2d(32, 32, 3, 2, 1, groups=32),
                        nn.Sequential(nn.Conv2d(32, 32, 3, 1, 1, groups=32, bias=False), nn.Conv2d(32, 8, 1)))
    return net.eval()


@pytest.mark.parametrize("kernels", [charspot.DEPTHWISE_KERNELS, ()])
def test_the_depthwise_layers_without_onednn_give_the_same_numbers_and_share_the_tensors(kernels):
    net = _small_dense()
    before = {name: p.detach().clone() for name, p in net.named_parameters()}
    run = charspot._depthwise_for_cpu(net, kernels)
    x = torch.rand((1, 3, 61, 47)) * 255
    with torch.inference_mode():
        want = net(x)
        got = run(x)
        got_cl = run(x.contiguous(memory_format=torch.channels_last))  # (an input laid out otherwise reads the same)
    assert torch.allclose(got, want, atol=1e-4, rtol=1e-5) and torch.allclose(got_cl, want, atol=1e-4, rtol=1e-5)
    # its tensors are the network's own (nothing copied), the network is left as it was
    ptrs = {p.data_ptr() for p in net.parameters()}
    assert {p.data_ptr() for p in run.parameters()} <= ptrs
    assert all(torch.equal(p, before[name]) for name, p in net.named_parameters())
    assert all(type(m).__name__ != "CpuDepthwise" for m in net.modules())
    ways = charspot.depthwise_ways(run)
    assert sum(ways.values()) == 3 and charspot.depthwise_ways(net) == {"conv": 3}
    if not kernels:
        assert ways == {"unfold": 3}


def test_torch_s_own_kernel_is_taken_given_a_contiguous_input(monkeypatch):
    """Where torch has a kernel for a whole depthwise layer (ARM's Winograd kernel; stood in for here), the layer runs
    by it - F.conv2d on its input made contiguous - and reads the same."""
    monkeypatch.setattr(charspot, "_own_kernel", lambda conv: "Winograd3x3Depthwise" if conv.stride == (1, 1) else "")
    net = _small_dense()
    run = charspot._depthwise_for_cpu(net)
    assert charspot.depthwise_ways(run) == {"Winograd3x3Depthwise": 2, "unfold": 1}
    x = (torch.rand((1, 3, 40, 40)) * 255).contiguous(memory_format=torch.channels_last)
    with torch.inference_mode():
        assert torch.allclose(run(x), net(x), atol=1e-4, rtol=1e-5)


def test_torch_is_asked_which_backend_it_picks():
    from torch import nn

    conv = nn.Conv2d(8, 8, 3, 1, 1, groups=8)
    picked = charspot._own_kernel(conv)
    assert isinstance(picked, str) and picked  # (a torch that cannot say gives "": unfold)
    with torch.backends.mkldnn.flags(enabled=False):
        assert charspot._own_kernel(conv) in ("Slow2d", "Winograd3x3Depthwise")


def test_the_layout_follows_onednn(monkeypatch):
    monkeypatch.setattr(torch.backends.mkldnn, "is_available", lambda: True)
    assert charspot.cpu_layout() == charspot.CHANNELS_LAST
    with torch.backends.mkldnn.flags(enabled=False):
        assert charspot.cpu_layout() == charspot.PLAIN
    monkeypatch.setattr(torch.backends.mkldnn, "is_available", lambda: False)
    assert charspot.cpu_layout() == charspot.PLAIN


def test_the_model_s_files_are_looked_at_before_the_layout(tmp_path):
    with pytest.raises(charspot.ModelNotInstalled):
        charspot.CharspotEngine(tmp_path, layout="sideways")


def _fixture_crops():
    from PIL import Image

    crops = []
    for name in ("sample_page", "sample_page2"):
        page = Image.open(ROOT / "tests" / "fixtures" / f"{name}.png").convert("RGB")
        for b in json.loads((ROOT / "tests" / "fixtures" / f"{name}.json").read_text("utf-8"))["bubbles"]:
            x0, y0, x1, y1 = b["text_box"]
            crops.append(page.crop((x0 - 12, y0 - 12, x1 + 12, y1 + 12)))
    return crops


@requires_ocr
def test_the_real_model_reads_alike_in_every_layout(settings):
    """The test pages' crops read in each layout - as torch reads here, and as a torch without oneDNN reads in the
    layout TASlation takes there, in the one it took before and by unfold alone: the same characters, scores and
    boxes."""
    import warnings

    crops = _fixture_crops()

    def readings(layout):
        engine = charspot.CharspotEngine(settings.ocr_model_dir, layout=layout)
        return [engine.read_chars(c) for c in crops]

    here = readings(None)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with torch.backends.mkldnn.flags(enabled=False):
            others = {layout: readings(layout) for layout in charspot.CPU_LAYOUTS}
    for layout, got in others.items():
        assert [r.text for r in got] == [r.text for r in here], layout
        for a, b in zip(got, here):
            assert len(a.chars) == len(b.chars) and abs(a.score - b.score) < 1e-4, layout
            for ca, cb in zip(a.chars, b.chars):
                assert ca.char == cb.char and max(abs(u - v) for u, v in zip(ca.box, cb.box)) < 0.05, layout


@requires_ocr
def test_the_gpu_copy_is_made_from_the_network_as_loaded(settings):
    """A layout without oneDNN keeps the network as loaded for the GPU's copies (`_source`): its depthwise layers are
    plain convolutions there, which `_depthwise_by_unfold` swaps as before."""
    from torch import nn

    engine = charspot.CharspotEngine(settings.ocr_model_dir, layout=charspot.PLAIN)
    assert engine._source is not engine._cpu_models[0]
    assert any(isinstance(m, nn.Conv2d) and m.groups > 1 for m in engine._source.modules())
    assert not any(type(m).__name__ == "CpuDepthwise" for m in engine._source.modules())
    same = charspot.CharspotEngine(settings.ocr_model_dir, layout=charspot.CHANNELS_LAST)
    assert same._source is same._cpu_models[0]
    with pytest.raises(ValueError, match="not a layout"):
        charspot.CharspotEngine(settings.ocr_model_dir, layout="sideways")


# ------------------------------------------------------------------ the OpenMP limit of the pass after the page
MAPS = """5581a000-5581b000 r--p 00000000 08:01 131 /usr/bin/python3.13
7f10a000-7f10b000 r-xp 00000000 08:01 222 /venv/lib/python3.13/site-packages/torch/lib/libgomp-a34b3233.so.1
7f10b000-7f10c000 r--p 00001000 08:01 222 /venv/lib/python3.13/site-packages/torch/lib/libgomp-a34b3233.so.1
7f20a000-7f20b000 r-xp 00000000 08:01 333 /usr/lib/x86_64-linux-gnu/libgomp.so.1.0.0
7f30a000-7f30b000 r-xp 00000000 08:01 444 /usr/lib/libomptarget.so.18
7f40a000-7f40b000 r-xp 00000000 00:00 0 [heap]
7f50a000-7f50b000 r-xp 00000000 08:01 555 /opt/lib/libiomp5.so
"""


def test_the_openmp_libraries_are_found_by_their_names_in_the_process_s_maps():
    found = artwork.openmp_in_maps(MAPS)
    assert [p.name for p in found] == ["libgomp-a34b3233.so.1", "libgomp.so.1.0.0", "libiomp5.so"]
    for name in ("libomp.dylib", "libgomp.so.1", "libiomp5md.dll"):
        assert bool(artwork.OPENMP_FILE.match(name)) == (name != "libiomp5md.dll")
    assert not artwork.OPENMP_FILE.match("libompitarget.so") and not artwork.OPENMP_FILE.match("libgompx.so")


def test_on_windows_the_library_is_torch_s_own_as_before(monkeypatch):
    path = Path(torch.__file__).parent / "lib" / "libiomp5md.dll"
    assert artwork.openmp_libraries("win32") == ([path] if path.exists() else [])
    assert artwork.openmp_libraries("sunos5") == []


def test_the_limit_is_set_in_every_library_found_for_this_thread(monkeypatch):
    calls = []

    class Library:
        def __init__(self, path):
            self.path = path

        def omp_set_num_threads(self, n):
            calls.append((Path(self.path).name, n))

    import ctypes

    monkeypatch.setattr(ctypes, "CDLL", Library)
    monkeypatch.setattr(artwork, "openmp_libraries", lambda: [Path("/a/libgomp-1.so.1"), Path("/b/libomp.dylib")])
    assert artwork._omp_threads(1) is True
    assert calls == [("libgomp-1.so.1", 1), ("libomp.dylib", 1)]
    monkeypatch.setattr(artwork, "openmp_libraries", lambda: [])
    assert artwork._omp_threads(1) is False


def test_a_library_that_cannot_be_loaded_again_is_passed_over(monkeypatch):
    import ctypes

    def refuse(path):
        raise OSError("no")

    monkeypatch.setattr(ctypes, "CDLL", refuse)
    monkeypatch.setattr(artwork, "openmp_libraries", lambda: [Path("/a/libgomp.so.1")])
    assert artwork._omp_threads(1) is False
