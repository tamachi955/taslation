"""Where the OCR readers go through ggml (`ocr.place.vulkan`), without a GPU: when a card is asked for, what the one
judgement counts and moves, the check at the start (`ocr.ggml.proof`), and what a reader does whose helper fails. The
helpers are stand-ins but in the last test, which has the real ones compute on ggml's processor backend."""
from __future__ import annotations

import sys
import threading
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

from taslation import devices, torchdev
from taslation.config import Settings
from taslation.ocr import Readers, place
from taslation.ocr.charspot import CharspotReading, check_model_dir
from taslation.ocr.ggml import client, pages, proof
from taslation.ocr.readers import missing_readers
from taslation.ocr.place import CPT, LAMA, LAYOUT, READERS, TRANSLATOR, VULKAN, GpuFacts, Need
from taslation.render import artwork

CARD = client.Device("A card", False, 6144)
GATHER = place.gather  # (the suite's own fixture puts a stand-in without a card in its place)
AVAILABLE, LATER_HERE = artwork.available, artwork.later_here  # (and says no to LaMa)
CROP = Image.new("RGB", (40, 40), "white")


@pytest.fixture(autouse=True)
def a_new_session(monkeypatch):
    place.reset()
    client.close_all()
    pages.forget()
    monkeypatch.setattr(artwork, "_cuda", False)
    monkeypatch.setattr(place, "gather", GATHER)
    monkeypatch.setattr(torchdev, "cuda", lambda: False)
    yield
    place.reset()
    client.close_all()


@pytest.fixture
def card(monkeypatch, tmp_path):
    """A GPU found through Vulkan, torch without one, no NVIDIA library; `.card` may be changed."""
    found = SimpleNamespace(card=CARD, asked=0, pages=(False, False))

    def device(_settings):
        found.asked += 1
        monkeypatch.setattr(client, "_found", found.card)
        return found.card

    monkeypatch.setattr(client, "possible", lambda _s: True)
    monkeypatch.setattr(place, "page_models_on_gpu", lambda _s, cuda=True: found.pages)
    monkeypatch.setattr(client, "device", device)
    monkeypatch.setattr(place, "card_total", lambda: None)
    monkeypatch.setattr(place, "translator_need", lambda _s: 1970)
    monkeypatch.setattr(place, "_translator_need", lambda _s, cache=None: 1970)
    monkeypatch.setattr("taslation.ocr.readers.missing_readers", lambda _d: [])
    return found


def settings(**changes) -> Settings:
    return Settings(**{"ocr_runs_on": "auto", **changes})


# ------------------------------------------------------------------ the judgement
def test_where_torch_has_a_gpu_no_card_is_asked_for(card, monkeypatch):
    assert place.vulkan(settings(), cuda=True) is None
    monkeypatch.setattr(artwork, "_cuda", True)
    assert place.vulkan(settings()) is None
    monkeypatch.setattr(artwork, "_cuda", False)
    monkeypatch.setattr(torchdev, "mps", lambda: True)
    assert place.vulkan(settings()) is None
    monkeypatch.setattr(torchdev, "mps", lambda: False)
    assert card.asked == 0
    assert place.vulkan(settings()) is CARD


def test_another_makers_card_is_judged_for_the_readers_alone(card):
    s = settings()
    facts, needs = place.gather(s), place.needs(s)
    assert facts == GpuFacts(6144, readers_only=True)
    assert [(n.part, n.fixed) for n in needs] == [(TRANSLATOR, True), (READERS, False), (CPT, False)]
    plan = place.judge(facts, needs)
    assert plan.gpu == (TRANSLATOR, READERS, CPT) and not plan.cpu and not plan.short
    assert not any(n.extra for n in needs)  # (no CUDA graphs)


@pytest.mark.parametrize("total, gpu, cpu", [
    (3400, (TRANSLATOR, READERS, CPT), ()), (3000, (TRANSLATOR, READERS), (CPT,)),
    (2500, (TRANSLATOR,), (CPT, READERS)), (512, (TRANSLATOR,), (CPT, READERS))])
@pytest.mark.parametrize("choice", ["ask", "processor"])
def test_short_of_room_the_readers_go_first_and_unasked(card, total, gpu, cpu, choice):
    plan = place.judge(GpuFacts(total, readers_only=True), place.needs(settings()), choice)
    assert (plan.gpu, plan.cpu) == (gpu, cpu)
    assert not plan.short and not plan.asks  # (the translation program chooses its device itself, as before)
    place.settle(plan)
    assert devices.plan_text() == ""


def test_on_an_nvidia_card_the_translator_is_judged_as_before(card, monkeypatch):
    monkeypatch.setattr(place, "card_total", lambda: 2300)
    s = settings()
    facts, needs = place.gather(s), place.needs(s)
    assert facts == GpuFacts(2300) and not needs[0].fixed
    plan = place.judge(facts, needs)
    assert plan.cpu == (CPT, READERS) and plan.asks and plan.could == (TRANSLATOR,)
    assert plan.short == place.MARGIN_MIB - (2300 - 1970)


def test_the_setting_fixes_the_readers_there(card):
    needs = place.needs(settings(ocr_runs_on="gpu"))
    assert [n.fixed for n in needs] == [True, True, True]
    plan = place.judge(GpuFacts(2500, readers_only=True), needs)
    assert plan.gpu == (TRANSLATOR, READERS, CPT) and plan.short and not plan.asks
    assert place.readers_placement(settings(ocr_runs_on="gpu")).device == "gpu"
    assert place.readers_placement(settings(ocr_runs_on="cpu")) == place.Placement("cpu", place.SET)


def test_without_a_card_everything_is_as_before(card):
    card.card = None
    s = settings()
    assert place.gather(s) is None and [n.part for n in place.needs(s)] == [TRANSLATOR]
    assert place.readers_placement(s) == place.Placement("cpu", place.NO_CUDA)
    assert place.gpu_device() == "cuda"


def test_the_pages_models_are_counted_beside_them(card):
    card.pages = (True, True)
    needs = place.needs(settings())
    assert [(n.part, n.unasked) for n in needs[1:]] == [(READERS, True), (CPT, False), (LAMA, True), (LAYOUT, True)]
    whole = sum(n.mib for n in needs) + place.CONTEXT_MIB + place.MARGIN_MIB
    for total, gone in ((whole, ()), (whole - 1, (CPT,)), (whole - place.VULKAN_CPT_MIB - 1, (CPT, READERS)),
                        (2500, (CPT, READERS, LAMA, LAYOUT))):
        plan = place.judge(GpuFacts(total, readers_only=True), needs)
        assert plan.cpu == gone and not plan.short and not plan.asks
    # (the readers kept on the processor by the setting: the page's models go there all the same)
    assert [n.part for n in place.needs(settings(ocr_runs_on="cpu"))] == [TRANSLATOR, LAMA, LAYOUT]


@pytest.mark.parametrize("total, nvml, room", [(6144, None, True), (6144, 6144, True), (2500, None, False),
                                               (6144, 2500, False)])
def test_whether_a_package_would_run_the_page_models(card, monkeypatch, total, nvml, room):
    """Every model counted as if it were there; the card's memory NVIDIA's figure where there is one."""
    card.card = client.Device("A card", False, total)
    monkeypatch.setattr(place, "card_total", lambda: nvml)
    monkeypatch.setattr("taslation.ocr.readers.missing_readers", lambda _d: ["nar", "cpt"])
    monkeypatch.setattr(artwork, "has_cuda", lambda: pytest.fail("torch was asked"))
    assert place.room_for_page_models(settings()) is room
    assert not place.room_for_page_models(settings(art_erase="off"))
    card.card = None
    assert not place.room_for_page_models(settings())


def test_page_models_downloaded_during_the_session_join_its_plan(card):
    s = settings()
    place.settle(place.judge(GpuFacts(6144, readers_only=True), place.needs(s)))
    assert LAMA not in place.session().gpu and not pages.due()
    card.pages = (True, True)
    assert place.join_page_models(s) and pages.due() == [LAYOUT, LAMA]
    assert not place.join_page_models(s)  # (there already)
    # no room beside what is there: with the next start
    card.pages = (False, False)
    card.card = client.Device("A card", False, 3400)
    place.settle(place.judge(GpuFacts(3400, readers_only=True), place.needs(s)))
    assert CPT in place.session().gpu
    card.pages = (True, True)
    assert not place.join_page_models(s) and CPT in place.session().gpu


# ------------------------------------------------------------------ the page's models
class PageNet:
    def __init__(self, part):
        self.part, self.closed, self.warmed, self.helper = part, 0, [], FakeHelper()
        self.wrong = None

    def warm(self, *sizes):
        self.warmed.append(sizes)

    def close(self):
        self.closed += 1

    def read(self, *arrays, **_values):
        if self.wrong is not None:
            raise self.wrong
        if self.part == LAYOUT:
            return [np.array([[0.9, 0.1, 0.0]], np.float32), np.array([[0.5, 0.5, 0.2, 0.2]], np.float32)]
        return [np.zeros_like(arrays[0])]


@pytest.fixture
def behind(card, monkeypatch):
    """`pages.Behind` with stand-ins for the models: `.why` what the check says of a part, `.nets`, `.told`."""
    card.pages = (True, True)
    found = SimpleNamespace(nets={}, why={}, told=[], busy="", closed=False, ms=(10.0, 100.0))

    def network(part, _folder):
        found.nets[part] = PageNet(part)
        return found.nets[part]

    monkeypatch.setattr(client, "network", network)
    monkeypatch.setattr(pages.Behind, "_check", lambda _s, part, _net: (*found.ms, found.why.get(part, "")))
    place.settle(place.judge(GpuFacts(6144, readers_only=True), place.needs(settings())))
    place.vulkan(settings())
    found.run = pages.Behind(settings(), lambda: found.busy, lambda: found.closed, lambda: found.told.append(1)).run
    return found


def test_a_page_model_goes_there_only_once_it_passed_its_check(behind, monkeypatch):
    from taslation import budget

    assert pages.due() == [LAYOUT, LAMA]
    assert not place.page_gpu(LAMA) and not artwork.runs_here("auto")
    assert budget.seconds_now() == budget.PAGE_BUDGET_CPU_S
    behind.run()
    assert behind.told == [1] and pages.due() == []
    assert behind.nets[LAMA].warmed == [(256, 264), *pages.WINDOWS] and behind.nets[LAYOUT].warmed == [(640, 640)]
    assert artwork.runs_here("auto") and budget.seconds_now() == budget.PAGE_BUDGET_S
    assert artwork.ArtEraser._device() == VULKAN and place.lama_room_mib() >= place.VULKAN_LAMA_MIB
    eraser = artwork.ArtEraser(settings().models_dir, mend=True)
    assert eraser.mends() and eraser.uses_gpu()
    filled = eraser._fill(np.full((64, 64, 3), 9, np.uint8), np.ones((64, 64), bool))
    assert filled.max() == 0 and eraser._model.device == VULKAN


def test_a_page_model_the_check_refuses_stays_without_a_gpu(behind):
    behind.why = {LAMA: "slower there"}
    behind.run()
    assert not place.page_gpu(LAMA) and place.page_gpu(LAYOUT) and behind.nets[LAMA].closed == 1
    assert not artwork.runs_here("auto") and place.failure(LAMA) == "" and pages.due() == []
    assert behind.nets[LAMA].warmed == [(256, 264)]


def test_nothing_passed_nobody_told(behind):
    behind.why = {LAMA: "slower there", LAYOUT: "slower there"}
    behind.run()
    assert behind.told == [] and all(net.closed == 1 for net in behind.nets.values())


def test_the_checks_wait_for_the_pages_work_and_end_with_the_window(behind):
    behind.busy = "job"
    thread = threading.Thread(target=behind.run)
    thread.start()
    thread.join(0.3)
    assert thread.is_alive() and not behind.nets  # (nothing loaded beside a page)
    behind.closed = True
    thread.join(5)
    assert not thread.is_alive() and not behind.told


def test_the_check_takes_the_same_and_the_faster(card, monkeypatch):
    import time as clock

    made = pages.Behind(settings(), lambda: "", lambda: False, lambda: None)

    def against(there_s, here_s, apart=""):
        calls = []

        def run(seconds, name):
            calls.append(name)
            clock.sleep(seconds)

        monkeypatch.setattr(pages, "_lama", lambda *_a: (lambda: run(there_s, "there"), lambda: run(here_s, "here"),
                                                         lambda _t, _h: apart))
        return made._check(LAMA, None)[2], len(calls)

    assert against(0.0, 0.05) == ("", 2)
    assert against(0.03, 0.0) == ("slower there", 2 * proof.ROUNDS)
    assert against(0.0, 0.05, "the picture 9.0 of 255 apart") == ("the picture 9.0 of 255 apart", 2)


def test_a_page_model_that_fails_there_goes_on_on_the_processor(behind, monkeypatch):
    from taslation.detect import layout

    behind.run()
    model = layout.LayoutModel(settings().models_dir)
    page = np.full((100, 200, 3), 255, np.uint8)
    (x0, y0, x1, y1, score, kind), = model.detect(page)
    assert (x0, y0, x1, y1, score) == pytest.approx((80, 40, 120, 60, 0.9)) and kind == layout.BUBBLE
    assert model.uses_gpu()
    loads = []

    def load(self, device=""):
        loads.append(device)
        self._net, self._device = object(), device or "cpu"

    monkeypatch.setattr(layout.LayoutModel, "_load", load)
    monkeypatch.setattr(layout.LayoutModel, "_forward",
                        lambda self, rgb: self._through_ggml(rgb, behind.nets[LAYOUT].read)
                        if self._device == VULKAN else ["the processor's"])
    behind.nets[LAYOUT].wrong = client.HelperFailed("the pipe was closed")
    assert model.detect(page) == ["the processor's"] and loads == ["cpu"]
    assert place.failure(LAYOUT) == "HelperFailed" and behind.nets[LAYOUT].closed == 1
    assert place.page_gpu(LAYOUT) and place.page_network(LAYOUT) is None  # (the rules stay a GPU's, as after CUDA's)
    eraser = artwork.ArtEraser(settings().models_dir)
    tried = []
    monkeypatch.setattr(artwork.ArtEraser, "_try", lambda self, device, part, hole, between=None: (
        tried.append(device) or ((None, "HelperFailed") if device == VULKAN else (part, ""))))
    part = np.zeros((64, 64, 3), np.uint8)
    assert eraser._fill(part, np.ones((64, 64), bool)) is part and tried == [VULKAN, "cpu"]
    assert place.failure(LAMA) == "HelperFailed" and artwork.ArtEraser._device() == "cpu"


def test_the_pipeline_makes_its_page_models_anew(behind, monkeypatch, tmp_path):
    from taslation.detect import layout as layout_model
    from taslation.pipeline import Pipeline

    monkeypatch.setattr(artwork, "installed", lambda _d: True)
    monkeypatch.setattr(artwork, "available", AVAILABLE)
    monkeypatch.setattr(artwork, "later_here", LATER_HERE)
    monkeypatch.setattr(layout_model, "available", lambda _d: True)
    monkeypatch.setattr(artwork.ArtEraser, "ready", lambda _s: True)
    pipeline = Pipeline(settings(models_dir=tmp_path), ocr=None, translator=None)
    assert pipeline.art_eraser.later and pipeline.layout is None  # (as without a GPU)
    pipeline.warm_page_models()
    assert pipeline._proving is None  # (nobody to tell)
    told = threading.Event()
    pipeline.page_models_passed = told.set
    pipeline.warm_page_models()
    assert told.wait(10)
    pipeline._proving.join(10)
    pipeline._build_detectors()
    assert not pipeline.art_eraser.later and pipeline.art_eraser.mends() and pipeline.layout.uses_gpu()
    rows = {r.stage: r for r in devices.stage_devices(settings(models_dir=tmp_path), SimpleNamespace(), cuda=False)}
    assert rows["detect"].where() == rows["erase"].where() == "GPU (A card)"


# ------------------------------------------------------------------ the check at the start
def reads(text="a", seconds=0.0):
    import time

    def read(_picture):
        time.sleep(seconds)
        return text

    return read


def test_the_check_wants_the_same_lines_and_the_faster_card():
    assert proof.check(reads(), reads(seconds=0.01)).why == ""
    assert proof.check(reads(seconds=0.01), reads()).why == "slower there"
    assert "3 of 3" in proof.check(reads("b"), reads(seconds=0.01)).why
    assert [p.mode for p in proof.crops()] == ["RGB"] * 3


# ------------------------------------------------------------------ the readers
class FakeHelper:
    failed = ""


class Net:
    """A network in a helper (`client.Network`); *wrong*: it fails at a read."""

    def __init__(self, name):
        self.name, self.helper, self.readied, self.closed, self.wrong = name, FakeHelper(), False, 0, None

    def close(self):
        self.closed += 1

    def warm(self, *_sizes):
        pass


class Engine(place.DeviceModels):
    def __init__(self, name):
        super().__init__()
        self.name, self._cpu_models, self.model_dir = name, ("cpu",), "folder"

    def read(self, _image):
        def one(device, models):
            if device == VULKAN and models[0].wrong is not None:
                raise models[0].wrong
            return f"{self.name} on {device}"

        return self.run(one)

    def read_chars(self, image):
        return CharspotReading(self.read(image))


@pytest.fixture
def readers(card, monkeypatch):
    """`Readers` with stand-ins, `.nets` what was put in a helper, `.why` the check's answers by reader."""
    made = object.__new__(Readers)
    made.charspot, made._nar, made._cpt = Engine("charspot"), Engine("nar"), Engine("cpt")
    made.third, made.missing, made.settings, made._placed_for = "cpt", [], None, None
    made._lock = threading.RLock()
    for engine in (made.charspot, made._nar):
        engine.on_gpu_failure = made._gpu_failed
    made._cpt.on_gpu_failure = made._cpt_failed
    made.nets, made.why = {}, {}

    def network(name, _folder):
        if isinstance(made.why.get(name), Exception):
            raise made.why[name]
        made.nets[name] = Net(name)
        return made.nets[name]

    def check(there, _here):
        name = there(CROP).split()[0]
        return proof.Proof(1.0, 2.0, made.why.get(name, ""))

    monkeypatch.setattr(client, "network", network)
    monkeypatch.setattr(client, "start", lambda _names: None)
    monkeypatch.setattr(proof, "check", check)
    return made


def test_the_readers_go_there_once_checked(readers):
    readers.use(settings())
    assert readers.on_gpu() == (True, True, True)
    assert readers.placement == place.Placement("gpu", place.ROOM, place.session().left)
    assert readers.charspot.read(CROP) == "charspot on vulkan"
    readers.settings = settings(ocr_runs_on="cpu")
    readers._check()
    assert readers.on_gpu() == (False, False, False) and readers._nar.read(CROP) == "nar on cpu"
    assert [net.closed for net in readers.nets.values()] == [1, 1, 1]


def test_a_reader_the_check_refuses_stays_on_the_processor_alone(readers, caplog):
    caplog.set_level("INFO")
    readers.why = {"nar": "slower there", "cpt": "1 of 3 crops read otherwise there"}
    readers.use(settings())
    assert readers.on_gpu() == (True, False, False)
    assert readers.placement.device == "gpu" and readers.cpt_placement == place.Placement("cpu", place.REFUSED)
    assert readers.nets["nar"].closed == 1 and readers._nar.read(CROP) == "nar on cpu"
    assert place.failure(READERS) == place.failure(CPT) == "" and devices.plan_text() == ""
    readers.place()  # (never tried again)
    assert readers.nets["nar"].closed == 1
    assert sum("slower there" in r.getMessage() for r in caplog.records) == 1
    row = devices.ocr_device(settings(), readers, False, "A card")
    assert row.where() == "GPU (A card)"
    assert [name.rsplit("(", 1)[1] for name in row.models] == ["GPU)", "Processor)", "Processor)"]


def test_the_system_page_and_the_error_log_name_the_card(card, monkeypatch, tmp_path):
    import torch

    from taslation import errorlog

    s = settings(models_dir=tmp_path)
    row = next(r for r in devices.stage_devices(s, SimpleNamespace(), cuda=False) if r.stage == "ocr")
    assert row.where() == "GPU (A card)" and all("(GPU)" in name for name in row.models)
    rows = {r.stage: r.where() for r in devices.stage_devices(s, SimpleNamespace(), cuda=False)}
    assert rows["detect"] == rows["erase"] == "Processor"
    monkeypatch.setattr(torch.cuda, "is_initialized", lambda: False)
    assert errorlog.torch_line().endswith("; the OCR readers' GPU through Vulkan: A card, 6144 MiB")
    monkeypatch.setattr(client, "_found", None)
    assert "Vulkan" not in errorlog.torch_line()


def test_doctor_has_the_readers_checked_there(card, monkeypatch):
    from taslation import cli

    asked = []
    monkeypatch.setattr("taslation.ocr.Readers", lambda *a: asked.append(a) or "the readers")
    s = settings()
    assert cli._readers_through_ggml(s) == {"ocr": "the readers"} and asked == [(s.models_dir, s.ocr_threads, s)]
    card.card = None
    assert cli._readers_through_ggml(s) == {} and len(asked) == 1


def test_both_refused(readers):
    readers.why = {"charspot": "slower there", "nar": "slower there", "cpt": "slower there"}
    readers.use(settings())
    assert readers.placement == place.Placement("cpu", place.REFUSED)
    row = devices.ocr_device(settings(), readers, False, "A card")
    assert (row.device, row.note, row.gpu) == ("cpu", "", "")


@pytest.mark.parametrize("wrong", [client.HelperFailed("the pipe was closed"), IndexError("a frame of another shape")])
def test_a_read_that_fails_there_is_read_on_the_processor_and_stays(readers, wrong):
    readers.use(settings())
    readers.nets["charspot"].wrong = wrong
    assert readers.charspot.read(CROP) == "charspot on cpu"
    assert readers.on_gpu() == (False, True, True) and readers.placement.device == "gpu"
    assert readers.nets["charspot"].closed == 1 and place.failure(READERS) == ""
    readers.nets["nar"].wrong = wrong
    assert readers._nar.read(CROP) == "nar on cpu"
    assert readers.placement == place.Placement("cpu", place.FAILED, error=type(wrong).__name__)
    assert place.failure(READERS) == type(wrong).__name__ and readers.on_gpu() == (False, False, True)
    readers.nets["cpt"].wrong = wrong
    assert readers._cpt.read(CROP) == "cpt on cpu" and readers.cpt_placement.why == place.FAILED


def test_a_reader_whose_network_does_not_load_leaves_the_other_there(readers):
    readers.why = {"charspot": client.HelperFailed("out of memory")}
    readers.use(settings())
    assert readers.on_gpu() == (False, True, True) and readers.placement.device == "gpu"
    assert place.failure(READERS) == ""


def test_a_copy_dropped_during_a_read_is_closed_after_it(readers):
    readers.use(settings())
    net, closed_meanwhile = readers.nets["nar"], []

    def one(device, _models):
        readers._nar.to("cpu")
        closed_meanwhile.append(net.closed)
        return device

    assert readers._nar.run(one) == VULKAN
    assert closed_meanwhile == [0] and net.closed == 1


def test_the_usual_shapes_are_readied_once_and_the_largest_first():
    shapes = client.usual()
    nar = [sizes for name, sizes in shapes if name == client.NAR]
    assert nar[0][0] * nar[0][1] == max(h * w for h, w in nar) == 324 and len(nar) < 96
    assert ("charspot", (256, 256)) in shapes and ("charspot", (1,)) in shapes
    seen = []
    net = SimpleNamespace(helper=FakeHelper(), warm=lambda *sizes: seen.append(sizes))
    client.ready([(net, (2, 3)), (net, (4,))])
    assert seen == [(2, 3), (4,)]
    net.helper.failed = "closed"
    client.ready([(net, (5,))])
    assert len(seen) == 2


# ------------------------------------------------------------------ the whole way, on ggml's processor backend
@pytest.mark.skipif(sys.platform != "win32", reason="Windows only: the engine's ggml DLLs")
def test_the_real_readers_read_through_the_real_helpers(monkeypatch):
    s = settings()
    if client.engine_folder(s) is None or check_model_dir(s.ocr_model_dir) or missing_readers(s.models_dir):
        pytest.skip("no engine folder with ggml's DLLs, or the models are not installed")
    monkeypatch.setenv(client.SWITCH, "cpu")
    monkeypatch.setattr(place, "card_total", lambda: 6144)
    checks = []

    def check(there, here):  # (the lines alone: whether the processor is slower than itself is chance)
        pictures = proof.crops()
        checks.append([there(p) for p in pictures] == [here(p) for p in pictures])
        return proof.Proof(1.0, 2.0)

    monkeypatch.setattr(proof, "check", check)
    monkeypatch.setattr(client, "usual", lambda: [("charspot", (256, 256)), ("charspot", (3,)), ("nar", (18, 18))])
    readers = Readers(s.models_dir, settings=s)
    try:
        assert checks == [True, True, True] and readers.on_gpu() == (True, True, True)
        assert readers.placement.why == place.ROOM
        plain = Readers(s.models_dir)
        for crop in proof.crops():
            mine, processors = readers.read_chars(crop), plain.read_chars(crop)
            assert mine.text == processors.text and mine.score == pytest.approx(processors.score, abs=1e-3)
            assert np.array([c.box for c in mine.chars]) == pytest.approx(
                np.array([c.box for c in processors.chars]), abs=0.05)
            assert readers.unanimous(crop, mine.text)
        helpers = list(client._helpers.values())
        assert {h.kind for h in helpers} == {"exact", "fast"}
        next(h for h in helpers if h.kind == "exact")._process.kill()
        assert readers.charspot.read(proof.crops()[2]) == plain.charspot.read(proof.crops()[2])
        assert readers.on_gpu() == (False, True, True)  # (CPT meets it at its own next read)
        assert readers._cpt.read(proof.crops()[2]) == plain._cpt.read(proof.crops()[2])
        assert readers.on_gpu() == (False, True, False)
    finally:
        client.close_all()
    assert all(h._process.wait(5) is not None for h in helpers)


def test_the_check_is_not_decided_by_a_busy_moment(monkeypatch):
    """A crop's time is its fastest read: one slow read on the card, or on the processor, decides nothing."""
    from taslation.ocr.ggml import proof

    clock = [0.0]
    monkeypatch.setattr(proof.time, "perf_counter", lambda: clock[0])

    def reader(times):
        left = list(times)

        def read(_picture):
            clock[0] += left.pop(0) if left else times[-1]
            return "x"
        return read

    there = reader([0.1] * 3 + [0.5] * 3 + [0.014])  # (readied, a busy round, then its own speed)
    assert proof.check(there, reader([0.024])).why == ""
    assert proof.check(reader([0.03]), reader([0.024])).why == "slower there"


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only: the engine's ggml DLLs")
def test_the_real_page_models_are_the_processors_on_the_drawn_page_and_window(monkeypatch):
    """The checks' own page and window through the real helper: the same, and the page holds boxes that count."""
    from taslation.config import LAMA_MODEL, LAYOUT_MODEL

    s = settings()
    if client.engine_folder(s) is None or LAMA_MODEL.missing(s.models_dir) or LAYOUT_MODEL.missing(s.models_dir):
        pytest.skip("no engine folder with ggml's DLLs, or the page's models are not installed")
    monkeypatch.setenv(client.SWITCH, "cpu")
    client.device(s)
    made = pages.Behind(s, lambda: "", lambda: False, lambda: None)
    try:
        for part, models in ((LAYOUT, pages._layout), (LAMA, pages._lama)):
            there, here, apart = models(s.models_dir, client.network(part, made._folder(part)))
            assert apart(there(), here()) == ""
        assert client._helpers.keys() == {"exact", "page"}
    finally:
        client.close_all()
