"""The readers' networks as ggml graphs (`taslation.ocr.ggml`) against torch's, on the processor: ggml's own processor
backend, never a GPU. Run where the engine folder holds the DLLs and the models are there."""
from __future__ import annotations

import multiprocessing
import sys

import ggml_child
import numpy as np
import pytest

from taslation.config import LAMA_MODEL, LAYOUT_MODEL, OCR_CHARSPOT, OCR_CPT, OCR_CPT_FLEX, OCR_NAR, REPO_DIR, Settings
from taslation.ocr.ggml import proof

ENGINE = REPO_DIR / "engine"
MODELS = Settings().models_dir


def installed(model) -> pytest.MarkDecorator:
    return pytest.mark.skipif(bool(model.missing(MODELS)), reason=f"{model.dirname} is not installed")


pytestmark = pytest.mark.skipif(
    sys.platform != "win32" or not (ENGINE / "ggml.dll").is_file() or not list(ENGINE.glob("ggml-cpu*.dll")),
    reason="no engine folder with ggml's processor backend")


@pytest.fixture(scope="module")
def ask():
    context = multiprocessing.get_context("spawn")
    here, there = context.Pipe()
    child = context.Process(target=ggml_child.answer, args=(there, str(ENGINE)), daemon=True)
    child.start()

    def asked(name, model, method, *arguments, **options):
        here.send((name, str(MODELS / model.dirname), options, method, arguments))
        assert here.poll(120), "the ggml process did not answer"
        value, torch_there = here.recv()
        assert not isinstance(value, str), value
        assert not torch_there
        return value

    yield asked
    here.send(None)
    child.join(10)
    child.terminate()


def noise(shape, seed):
    return np.random.default_rng(seed).normal(size=shape).astype(np.float32)


@installed(OCR_NAR)
@pytest.mark.parametrize("half", [False, True])
def test_nar_gives_torchs_ids(ask, half):
    import torch

    from taslation.ocr import nar

    engine = nar.NarEngine(MODELS / OCR_NAR.dirname)
    net, = engine._cpu_models
    end = len(engine._chars)
    for crop in proof.crops():
        patches, valid, rows, cols, h, w = nar.preprocess(crop)
        with torch.inference_mode():
            want = net(*(torch.from_numpy(a)[None] for a in (patches, valid, rows, cols)), torch.tensor([h]),
                       torch.tensor([w])).argmax(-1)[0].tolist()
        got = ask("nar", OCR_NAR, "read", patches[:h * w], h, w, half=half).tolist()
        assert got[:got.index(end) + 1] == want[:want.index(end) + 1]
        assert want.index(end) >= 5


@installed(OCR_CHARSPOT)
def test_charspots_maps_and_characters_are_torchs(ask):
    import torch

    from taslation.ocr import charspot

    engine = charspot.CharspotEngine(MODELS / OCR_CHARSPOT.dirname)
    for crop in proof.crops():
        pixels, (fx, fy) = charspot.preprocess(crop)
        with torch.inference_mode():
            want = np.concatenate([m[0].numpy() for m in engine._cpu_models[0](torch.from_numpy(pixels)[None].float())])
        got = ask("charspot", OCR_CHARSPOT, "maps", pixels)
        assert got.shape == want.shape
        assert np.abs(got - want).max() < 1e-3 * np.abs(want).max()
        reading = engine.read_chars(crop)
        boxes, heat, sure, ids = ask("charspot", OCR_CHARSPOT, "read", pixels)
        assert "".join(engine._out_str[i] for i in ids) == "".join(c.char for c in reading.chars) != ""
        assert heat == pytest.approx([c.score for c in reading.chars], abs=1e-3)
        assert sure == pytest.approx([c.sure for c in reading.chars], abs=1e-3)
        assert boxes * [fx, fy, fx, fy] == pytest.approx(np.array([c.box for c in reading.chars]), abs=0.05)


@installed(OCR_CHARSPOT)
def test_charspot_finds_nothing_on_white(ask):
    boxes, heat, sure, ids = ask("charspot", OCR_CHARSPOT, "read", np.full((3, 256, 256), 255, np.uint8))
    assert boxes.shape == (0, 4) and len(heat) == len(sure) == len(ids) == 0


def test_the_samples_inside_a_box_are_torchs():
    import torch

    from taslation.ocr.ggml.charspot import sampled

    maps = noise((5, 6, 9), 0)
    boxes = np.array([[3, 2, 40, 30], [-9, -7, 6, 5], [60, 40, 90, 60], [0, 0, 72, 48]], np.float32)
    x = boxes[:, 0:1] + np.array([.25, .75, .25, .75], np.float32) * (boxes[:, 2:3] - boxes[:, 0:1])
    y = boxes[:, 1:2] + np.array([.25, .25, .75, .75], np.float32) * (boxes[:, 3:4] - boxes[:, 1:2])
    at = torch.from_numpy(np.stack((x / 72 * 2 - 1, y / 48 * 2 - 1), -1))[None].float()
    want = torch.nn.functional.grid_sample(torch.from_numpy(maps)[None], at, mode="bilinear", align_corners=False)
    assert sampled(maps, boxes) == pytest.approx(want[0].permute(1, 2, 0).reshape(4, -1).numpy(), abs=1e-5)


@pytest.mark.parametrize("model", [pytest.param(m, marks=installed(m), id=m.dirname) for m in (OCR_CPT, OCR_CPT_FLEX)])
def test_cpt_writes_torchs_line(ask, model):
    import torch

    from taslation.ocr import cpt

    engine = cpt.CptEngine(MODELS / model.dirname)
    lengths = []
    inputs = [engine.inputs(crop) for crop in proof.crops()]
    # (patches of noise: a line that may run to the longest there is)
    inputs += [(noise((196, 768), seed), np.ones(196, bool), 14, 14) for seed in range(2)]
    for patches, valid, h, w in inputs:
        n = h * w
        with torch.inference_mode():
            places = engine._net.pe(h, w)
            want = engine._net.greedy(torch.from_numpy(patches)[None], torch.from_numpy(valid)[None], places[None])
        table = None if engine.kind == cpt.SQUARE else places[:n].numpy()
        assert ask("cpt", model, "read", patches[:n], table).tolist() == want
        lengths.append(len(want))
    assert max(lengths) > 8  # (past the first graph's steps)


@pytest.mark.parametrize("longest", [65, 299])
def test_cpts_longest_line_ends_where_torchs_does(longest):
    """A line without an end token: `max_new` ids, every step at a place there is a slot for."""
    from types import SimpleNamespace

    from taslation.ocr.ggml.cpt import STEPS, Cpt

    network, asked = object.__new__(Cpt), []

    def go_on(token, places):
        asked.append((int(token[0]), places.tolist()))
        return [np.arange(places[0], places[0] + STEPS, dtype=np.int32) + 100]

    network.max_new, network.table = longest, np.zeros((4, 768), np.float32)
    network.slots = -(-(longest + 1) // 64) * 64
    network.begins = SimpleNamespace(get=lambda _n: SimpleNamespace(run=lambda _p, _t, token, at: go_on(token, at)))
    network.goes_on = SimpleNamespace(get=lambda _n: SimpleNamespace(run=go_on))
    assert network.read(np.zeros((4, 768), np.float32)).tolist() == list(range(100, 100 + longest))
    assert asked[0][0] == 2 and [token for token, _ in asked[1:]] == [100 + p[0] - 1 for _, p in asked[1:]]
    assert max(p[-1] for _, p in asked) < network.slots


# ------------------------------------------------------------------ the page's models
@pytest.mark.parametrize("h, w", [(8, 8), (33, 32), (9, 14)])
def test_the_waves_are_the_fourier_transform_torch_computes(h, w):
    """Forward and back, an odd width and an even one; back from a spectrum of no real picture too, as LaMa's units
    give one."""
    import torch

    from taslation.ocr.ggml.lama import Waves

    waves, x = Waves(h, w), noise((h, w), 3).astype(np.float64)
    parts = (x @ waves.along.T).reshape(h, 2, waves.f)
    parts = waves.down @ np.concatenate((parts[:, 0], parts[:, 1]))
    want = np.fft.rfft2(x, norm="ortho")
    assert parts == pytest.approx(np.concatenate((want.real, want.imag)), abs=1e-9)
    any_ = noise((2 * h, waves.f), 4).astype(np.float64)
    up = waves.up @ any_
    back = np.concatenate((up[:h], up[h:]), 1) @ waves.back.T
    spectrum = torch.complex(torch.from_numpy(any_[:h]), torch.from_numpy(any_[h:]))
    wanted = torch.fft.irfft2(spectrum, s=(h, w), norm="ortho")
    assert back == pytest.approx(wanted.numpy(), abs=1e-9)


@installed(LAMA_MODEL)
@pytest.mark.parametrize("h, w", [(128, 128), (99, 141)])
def test_lamas_picture_is_torchs(ask, h, w):
    from taslation.render.lama import LamaInpainter

    picture = np.random.default_rng(5).integers(0, 256, (h, w, 3), np.uint8)
    hole = np.zeros((h, w), np.uint8)
    hole[h // 3:h // 2, w // 3:w // 2] = 1
    model = LamaInpainter(MODELS / LAMA_MODEL.dirname / LAMA_MODEL.installed[0], "cpu")
    assert 255 * np.abs(ask("lama", LAMA_MODEL, "raw", picture, hole) - model.raw(picture, hole)).max() < 0.5
    filled = ask("lama", LAMA_MODEL, "read", picture, hole)
    assert filled.dtype == np.uint8 and np.abs(filled.astype(int) - model.run(picture, hole)).max() <= 1


@installed(LAYOUT_MODEL)
def test_the_layout_models_maps_and_boxes_are_transformers(ask):
    import cv2
    import torch
    from PIL import Image

    from taslation.detect import layout

    model = layout.LayoutModel(MODELS)
    model._load("cpu")
    page = np.asarray(Image.open(REPO_DIR / "tests" / "fixtures" / "sample_page.png").convert("RGB"))
    with torch.inference_mode():
        whole = model._net(pixel_values=model._pixels(page))
    small = cv2.resize(page, (layout.SIZE, layout.SIZE), interpolation=cv2.INTER_LINEAR)
    for mine, theirs in zip(ask("layout", LAYOUT_MODEL, "maps", small), whole.encoder_last_hidden_state, strict=True):
        assert np.abs(mine - theirs[0].numpy()).max() < 1e-3
    for stages in (1, 4):  # (the keep-warm's work leaves the graphs beside it as they are)
        assert ask("layout", LAYOUT_MODEL, "wake", stages) is None
    boxes = model._through_ggml(page, lambda rgb: ask("layout", LAYOUT_MODEL, "read", rgb))
    wanted = model._forward(page)
    assert len(boxes) == len(wanted) > 0
    alone, side, score = proof.boxes_apart(boxes, wanted, lambda _kind: 0.3)
    assert (alone, side < 0.01, score < 1e-4) == (0, True, True)


@installed(LAYOUT_MODEL)
def test_the_anchors_and_the_sampling_are_transformers(ask):
    """Every query of a page of noise, whose places lie all over the maps and past their edges, not only the sure
    ones."""
    import torch

    from taslation.detect import layout
    from taslation.ocr.ggml.layout import SIDES, anchors

    model = layout.LayoutModel(MODELS)
    model._load("cpu")
    boxes, counts = model._net.model.generate_anchors(tuple((side, side) for side in SIDES))
    mine = anchors()
    assert np.array_equal(mine[1], counts[0].numpy()) and np.abs(mine[0] - boxes[0].numpy()).max() < 1e-5
    page = np.random.default_rng(1).integers(0, 256, (layout.SIZE, layout.SIZE, 3), np.uint8)
    with torch.inference_mode():
        out = model._net(pixel_values=model._pixels(page))
    scores, places = ask("layout", LAYOUT_MODEL, "read", page)
    wanted = out.pred_boxes[0].numpy()
    near = np.abs(places[:, None] - wanted[None]).max(-1).argmin(1)
    assert places.shape == (300, 4) and np.abs(places - wanted[near]).max() < 1e-3
    assert np.abs(scores - out.logits[0].sigmoid().numpy()[near]).max() < 1e-3


def test_how_far_boxes_are_apart():
    a = [(0, 0, 10, 10, 0.9, "text"), (50, 50, 90, 90, 0.8, "bubble"), (1, 1, 2, 2, 0.1, "text")]
    b = [(50, 50, 90, 91.5, 0.75, "bubble"), (0, 0, 10, 10.5, 0.9, "text")]
    assert proof.boxes_apart(a, b, lambda _k: 0.5) == (0, 1.5, pytest.approx(0.05))
    assert proof.boxes_apart(a, b[:1], lambda _k: 0.5)[0] == 1 and proof.boxes_apart(b[:1], a, lambda _k: 0.5)[0] == 1
    assert proof.boxes_apart([a[0]], [(0, 0, 10, 10, 0.9, "bubble")], lambda _k: 0.5)[0] == 1
