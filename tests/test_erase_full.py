"""An erase the person asked for in the region editor (a rectangle of theirs, or "Redraw the picture") is made at the
page's own resolution: never scaled down to the caps a page read along keeps, bounded by memory alone - on the GPU
where it fits in what the judgement at the start leaves LaMa, else and where the GPU runs out of memory on the
processor, at the most the computer's free memory holds -, never refused by the page's budget; without a GPU it is
made at once while the editor asks for it, else in the pass at its size. With a GPU, a page read along where that fill
would leave the GPU shows a page's own fill first and the pass makes the fill at its size after it, with a copy of the
model of its own. A page read along is erased as before."""

from __future__ import annotations

import copy
import threading
import time

import numpy as np
import pytest
from test_artwork import REAL, fallback_calls, lettered, needs_lama, region
from test_editor_flow import cached  # noqa: F401 - (a fixture)
from test_refine import _as_try, _Model, later_pipeline  # noqa: F401 - (a fixture)

from taslation import budget
from taslation import pipeline as pl
from taslation.messages import Cancelled
from taslation.ocr import place
from taslation.pipeline import manual_region
from taslation.render import artwork, own_erase
from taslation.render.artwork import FILLED, LATER, ArtEraser
from taslation.ui import refine as ui_refine

GPU_CAP, CPU_CAP = 200 * 200, 160 * 160  # (the caps made small: the test pages' 500 x 500 part is larger than both)
PART = 500 * 500


class Model:
    """LaMa's stand-in: fills the hole with *value* (128), keeps the size of every part it was run on and the thread;
    *fails*: an exception raised for a part of more pixels than *over*."""

    def __init__(self, device="cpu", fails: BaseException | None = None, over: int = 0, value: int = 128):
        self.device, self.fails, self.over, self.value = device, fails, over, value
        self.sizes: list[int] = []
        self.threads: list[int] = []

    def run(self, image, mask, between=None):
        self.sizes.append(image.shape[0] * image.shape[1])
        self.threads.append(threading.get_ident())
        if self.fails is not None and image.shape[0] * image.shape[1] > self.over:
            raise self.fails
        out = image.copy()
        out[mask] = self.value
        return out


@pytest.fixture
def small_caps(monkeypatch):
    monkeypatch.setattr(artwork, "LAMA_PART_PX", GPU_CAP)
    monkeypatch.setattr(artwork, "LAMA_PART_CPU_PX", CPU_CAP)
    monkeypatch.setattr(artwork, "free_memory_mib", lambda: 64 * 1024)  # (plenty, unless a test says otherwise)


def _eraser(tmp_path, model, later=False, mend=False):
    calls, app = fallback_calls()
    eraser = ArtEraser(tmp_path, "auto", app, later=later, mend=mend)
    eraser._model = model
    return eraser, calls


def _loads_on_cpu(eraser, monkeypatch, model=None):
    """`_load` stood in for: a copy on the processor (*model*, by default a working one); the devices asked kept."""
    loaded = []

    def load(device):
        loaded.append(device)
        eraser._model = model if model is not None else Model("cpu")
    monkeypatch.setattr(eraser, "_load", load)
    return loaded


# ------------------------------------------------------------------ what is asked for in the editor
def test_a_rectangle_of_the_persons_or_its_picture_drawn_again_is_asked_for_in_the_editor():
    from taslation.annotations import RegionStyle

    assert artwork.asked_in_editor(region("manual")) and artwork.asked_in_editor(region("manual-dark"))
    assert not artwork.asked_in_editor(region("text")) and not artwork.asked_in_editor(region("bubble"))
    redraw = region("text")
    redraw.style = RegionStyle.make(erase="inpaint")
    assert artwork.asked_in_editor(redraw)
    assert not artwork.asked_in_editor(redraw, RegionStyle.make(erase="fill"))  # (the editor's own, not saved yet)
    assert artwork.asked_in_editor(region("text"), RegionStyle.make(erase="inpaint"))


def test_editing_marks_the_very_region_on_this_thread_alone():
    r, other = region("manual"), region("manual")
    seen = []
    with artwork.editing(r):
        assert artwork.edited_now(r) and not artwork.edited_now(other) and not artwork.edited_now(None)
        thread = threading.Thread(target=lambda: seen.append(artwork.edited_now(r)))
        thread.start()
        thread.join()
    assert seen == [False] and not artwork.edited_now(r)


# ------------------------------------------------------------------ a page read along: as before
@pytest.mark.parametrize("device, cap", [("cuda", GPU_CAP), ("cpu", CPU_CAP)])
def test_a_region_read_along_is_still_run_scaled_down_to_its_cap(tmp_path, small_caps, device, cap):
    model = Model(device)
    eraser, calls = _eraser(tmp_path, model)
    page, before = lettered(), lettered()
    eraser.erase(page, region())
    assert model.sizes and model.sizes[0] <= cap and not calls  # (scaled down: the part is 500 x 500)
    small, _taken = artwork.scaled_part(before, np.zeros(before.shape[:2], bool), cap)
    assert model.sizes[0] == small.shape[0] * small.shape[1]


def test_a_region_read_along_is_refused_by_the_pages_budget_as_before(tmp_path, small_caps):
    model = Model("cpu")
    eraser, _calls = _eraser(tmp_path, model)
    page = budget.PageBudget(45.0, PART)
    page.lama_windows = budget.LAMA_PAGE_WINDOWS  # (spent)
    with budget.adopt(page):
        r = region()
        eraser.erase(lettered(), r)
    assert not model.sizes and eraser.counts["telea"] == 1 and r.refused


# ------------------------------------------------------------------ asked for in the editor: at the part's own size
@pytest.mark.parametrize("device", ["cuda", "cpu"])
def test_a_rectangle_of_the_persons_is_filled_at_the_parts_own_size(tmp_path, small_caps, monkeypatch, device):
    monkeypatch.setattr(place, "lama_room_mib", lambda: 10**6)
    model = Model(device)
    eraser, calls = _eraser(tmp_path, model)
    page = lettered()
    r = manual_region(page, (100, 100, 200, 300))
    eraser.erase(page, r)
    assert model.sizes == [PART] and not calls and eraser.counts["art"] == 1
    assert isinstance(r.inpainted, tuple) and eraser._model is model and not place.failure(place.LAMA)
    automatic = lettered()
    eraser.erase(automatic, region())
    assert model.sizes[1] < PART  # (the page's own regions: as before)
    again = lettered()
    eraser.erase(again, r)
    assert len(model.sizes) == 2 and np.array_equal(again, page)  # (the fill kept on the region, made at its size)


@pytest.mark.parametrize("device", ["cuda", "cpu"])
def test_the_picture_drawn_again_as_the_person_set_it_is_filled_at_the_parts_own_size(tmp_path, small_caps,
                                                                                        monkeypatch, device):
    monkeypatch.setattr(place, "lama_room_mib", lambda: 10**6)
    model = Model(device)
    eraser, _calls = _eraser(tmp_path, model)
    page = lettered()
    r = manual_region(page, (100, 100, 200, 300))
    hole = own_erase.lettering_hole(page, r)
    assert eraser.fill_hole(page, r, hole) == "filled" and model.sizes == [PART] and (page[hole] == 128).all()


def test_the_pages_budget_never_refuses_an_erase_asked_for_in_the_editor_nor_counts_its_time(tmp_path, small_caps):
    class Slow(Model):
        def run(self, image, mask, between=None):
            time.sleep(0.3)
            return super().run(image, mask, between)

    model = Slow("cpu")
    eraser, calls = _eraser(tmp_path, model)
    page = budget.PageBudget(45.0, PART)
    page.lama_windows = budget.LAMA_PAGE_WINDOWS  # (spent: a region read along would get OpenCV's fill)
    with budget.adopt(page):
        sheet = lettered()
        r = manual_region(sheet, (100, 100, 200, 300))
        eraser.erase(sheet, r)
    assert model.sizes == [PART] and not r.refused and eraser.counts["telea"] == 0 and not calls
    assert page.lama_windows == budget.LAMA_PAGE_WINDOWS and not page.refused  # (nothing charged)
    assert page.spent() < 0.25  # (its time set aside: the page's other regions keep theirs)


# ------------------------------------------------------------------ the GPU's room, and running out of memory
def test_the_peak_on_the_gpu_and_the_room_the_start_left_lama():
    assert place.lama_peak_mib(768 * 768) == 700 and place.lama_peak_mib(1400 * 1400) == 1750
    assert place.lama_peak_mib(3000 * 2000) == 4860


def test_the_room_is_what_lama_was_counted_at_and_what_the_plan_left_above_the_margin(monkeypatch):
    monkeypatch.setattr(place, "tall_screen", lambda: False)
    assert place.lama_room_mib() == place.LAMA_MIB  # (no plan: what it was counted at)
    place.settle(place.Plan(gpu=(place.TRANSLATOR, place.LAMA), left=1874))
    assert place.lama_room_mib() == place.LAMA_MIB + 1874 - place.MARGIN_MIB
    place.settle(place.Plan(gpu=(place.TRANSLATOR, place.LAMA), left=300))  # (short: nothing above the margin)
    assert place.lama_room_mib() == place.LAMA_MIB
    place.settle(place.Plan(gpu=(place.TRANSLATOR,), cpu=(place.LAMA,), left=1874))
    assert place.lama_room_mib() == place.LAMA_MIB
    monkeypatch.setattr(place, "tall_screen", lambda: True)
    assert place.lama_room_mib() == place.LAMA_TALL_MIB


def test_a_part_too_large_for_the_gpus_room_is_filled_on_the_processor_at_its_size(tmp_path, small_caps,
                                                                                    monkeypatch):
    monkeypatch.setattr(place, "lama_room_mib", lambda: 300)  # (a 500 x 500 part takes about 430 MiB there)
    gpu = Model("cuda")
    eraser, calls = _eraser(tmp_path, gpu)
    cpu = Model("cpu")
    loaded = _loads_on_cpu(eraser, monkeypatch, cpu)
    page = lettered()
    eraser.erase(page, manual_region(page, (100, 100, 200, 300)))
    assert not gpu.sizes and cpu.sizes == [PART] and loaded == ["cpu"] and not calls
    assert eraser._model is gpu and eraser._lent is None and not place.failure(place.LAMA)  # (the session's stays)
    eraser.erase(lettered(), region())
    assert len(gpu.sizes) == 1  # (the next region read along: on the GPU, as before)


@pytest.mark.parametrize("error", [RuntimeError("CUDA out of memory. Tried to allocate 2.00 GiB"),
                                   RuntimeError("CUBLAS_STATUS_ALLOC_FAILED")])
def test_the_gpu_running_out_of_memory_moves_that_fill_alone_to_the_processor(tmp_path, small_caps, monkeypatch,
                                                                              error):
    monkeypatch.setattr(place, "lama_room_mib", lambda: 10**6)  # (the room says yes, the card says no)
    gpu = Model("cuda", fails=error, over=GPU_CAP)
    eraser, calls = _eraser(tmp_path, gpu)
    cpu = Model("cpu")
    loaded = _loads_on_cpu(eraser, monkeypatch, cpu)
    page = lettered()
    r = manual_region(page, (100, 100, 200, 300))
    eraser.erase(page, r)
    assert gpu.sizes == [PART] and cpu.sizes == [PART] and loaded == ["cpu"] and not calls
    assert isinstance(r.inpainted, tuple) and (page[r.inpainted[2]] == 128).all()
    assert eraser._model is gpu and not eraser.failed and not place.failure(place.LAMA)
    eraser.erase(lettered(), region())
    assert gpu.sizes[-1] <= GPU_CAP and len(cpu.sizes) == 1  # (a region read along: on the GPU as before)


def test_torchs_own_out_of_memory_error_counts_too(tmp_path, small_caps, monkeypatch):
    torch = pytest.importorskip("torch")
    monkeypatch.setattr(place, "lama_room_mib", lambda: 10**6)
    gpu = Model("cuda", fails=torch.OutOfMemoryError("CUDA error"), over=GPU_CAP)
    eraser, _calls = _eraser(tmp_path, gpu)
    _loads_on_cpu(eraser, monkeypatch)
    page = lettered()
    eraser.erase(page, manual_region(page, (100, 100, 200, 300)))
    assert eraser._model is gpu and not place.failure(place.LAMA) and eraser.counts["art"] == 1


def test_another_failure_on_the_gpu_is_the_net_as_before(tmp_path, small_caps, monkeypatch):
    monkeypatch.setattr(place, "lama_room_mib", lambda: 10**6)
    gpu = Model("cuda", fails=RuntimeError("an illegal memory access"))
    eraser, calls = _eraser(tmp_path, gpu)
    cpu = Model("cpu")
    _loads_on_cpu(eraser, monkeypatch, cpu)
    page = lettered()
    eraser.erase(page, manual_region(page, (100, 100, 200, 300)))
    assert cpu.sizes == [PART] and eraser._model is cpu and place.failure(place.LAMA) == "RuntimeError"
    assert not calls and eraser.counts["art"] == 1  # (filled all the same, on the processor from now on)


# ------------------------------------------------------------------ the processor's memory
def test_the_processor_takes_the_part_as_it_is_while_the_free_memory_holds_it(monkeypatch):
    monkeypatch.setattr(artwork, "free_memory_mib", lambda: 20_000)
    assert artwork.cpu_most(6_000_000) == 6_000_000  # (some 10.6 GB with 1 GB left over)
    monkeypatch.setattr(artwork, "free_memory_mib", lambda: 4_000)
    most = artwork.cpu_most(6_000_000)
    assert most == (4_000 - artwork.CPU_FLOOR_MIB) * 1_000_000 // artwork.LAMA_CPU_MPX_MIB
    monkeypatch.setattr(artwork, "free_memory_mib", lambda: 900)
    assert artwork.cpu_most(6_000_000) == artwork.LAMA_PART_CPU_PX  # (never less than a page read along takes)
    assert artwork.cpu_most(100_000) == 100_000
    monkeypatch.setattr(artwork, "free_memory_mib", lambda: None)
    assert artwork.cpu_most(6_000_000) == 6_000_000  # (not known: as it is, the out of memory its net)


def test_the_free_memory_is_read_here():
    free = artwork.free_memory_mib()
    assert free is None or free > 0


def test_short_memory_takes_the_most_pixels_that_fit_and_says_so(tmp_path, small_caps, monkeypatch, caplog):
    most = 300 * 300
    monkeypatch.setattr(artwork, "free_memory_mib",
                        lambda: artwork.CPU_FLOOR_MIB + most * artwork.LAMA_CPU_MPX_MIB // 1_000_000 + 1)
    model = Model("cpu")
    eraser, calls = _eraser(tmp_path, model)
    page = lettered()
    with caplog.at_level("INFO", logger=artwork.LOG.name):
        eraser.erase(page, manual_region(page, (100, 100, 200, 300)))
    assert CPU_CAP < model.sizes[0] <= most and not calls and eraser.counts["art"] == 1
    assert any("filled at" in m for m in caplog.messages)


def test_out_of_memory_on_the_processor_runs_it_again_at_half_as_many_pixels(tmp_path, small_caps):
    model = Model("cpu", fails=MemoryError(), over=PART // 3)
    eraser, calls = _eraser(tmp_path, model)
    page = lettered()
    eraser.erase(page, manual_region(page, (100, 100, 200, 300)))
    sizes = model.sizes
    assert len(sizes) == 3 and sizes[0] == PART and sizes[1] <= PART // 2 and sizes[2] <= sizes[1] // 2 + 1
    assert not calls and not eraser.failed and eraser.counts["art"] == 1
    never = Model("cpu", fails=MemoryError())
    eraser, calls = _eraser(tmp_path, never)
    page = lettered()
    eraser.erase(page, manual_region(page, (100, 100, 200, 300)))
    assert never.sizes[-1] <= CPU_CAP and calls and eraser.failed  # (down to the cap, then as a failure there)


# ------------------------------------------------------------------ without a GPU
def test_without_a_gpu_a_rectangle_read_along_is_owed_and_the_pass_fills_it_at_its_size(tmp_path, small_caps,
                                                                                         monkeypatch):
    model = _Model()
    monkeypatch.setattr(ArtEraser, "_try", _as_try(model))
    eraser, _calls = _eraser(tmp_path, None, later=True)
    page = lettered()
    r = manual_region(page, (100, 100, 200, 300))
    eraser.erase(page.copy(), r)
    assert eraser.owes() and not model.given
    with eraser.refining(artwork.Refining(budget.PageBudget(float("inf"), PART))) as refining:
        eraser.erase(page.copy(), r)
    assert refining.outcome == "lama" and model.given[0][0].shape[:2] == (500, 500)  # (no LATER_PART_PX for it)
    automatic = region()
    eraser.erase(page.copy(), automatic)
    with eraser.refining(artwork.Refining()):
        eraser.erase(page.copy(), automatic)
    given = model.given[-1][0]
    assert given.shape[0] * given.shape[1] <= artwork.LATER_PART_PX  # (a region read along: as before)


def test_without_a_gpu_the_editors_erase_is_made_at_once_on_its_own_thread(tmp_path, small_caps):
    model = Model("cpu")
    eraser, calls = _eraser(tmp_path, model, later=True)
    page = lettered()
    r = manual_region(page, (100, 100, 200, 300))
    with artwork.editing(r):
        eraser.erase(page, r)
    assert model.sizes == [PART] and model.threads == [threading.get_ident()] and not calls
    assert not eraser.owes() and eraser.made_now() and not eraser.made_now() and isinstance(r.inpainted, tuple)
    automatic = region()
    with artwork.editing(automatic):  # (a region of the page's own, previewed: owed as before)
        eraser.erase(lettered(), automatic)
    assert eraser.owes() and len(model.sizes) == 1
    hole_page = lettered()
    redraw = manual_region(hole_page, (100, 100, 200, 300))
    with artwork.editing(redraw):
        assert eraser.fill_hole(hole_page, redraw, own_erase.lettering_hole(hole_page, redraw)) == "filled"
    assert model.sizes[-1] == PART and eraser.made_now()


def test_the_editors_erase_gives_up_a_run_of_the_pass_paused_for_a_turn(tmp_path, small_caps):
    model = Model("cpu")
    eraser, _calls = _eraser(tmp_path, model, later=True)
    paused = artwork._Forward()  # (a run whose step was stopped by a turn: it waits, holding the model's lock)
    eraser._later_jobs[b"window"] = paused
    held = threading.Event()

    def run():
        with eraser._lock:
            held.set()
            try:
                paused.between()
            except artwork._GivenUp:
                paused.why = artwork.GIVEN_UP
            paused.done.set()

    thread = threading.Thread(target=run)
    thread.start()
    assert held.wait(2)
    page = lettered()
    r = manual_region(page, (100, 100, 200, 300))
    began = time.monotonic()
    with artwork.editing(r):
        eraser.erase(page, r)
    thread.join(2)
    assert time.monotonic() - began < 5 and paused.why == artwork.GIVEN_UP and b"window" not in eraser._later_jobs
    assert model.sizes == [PART]


def test_without_a_gpu_the_saved_page_takes_the_fill_made_at_once_not_the_first_fill(later_pipeline, monkeypatch):
    p, model = later_pipeline
    page = lettered()
    r0 = manual_region(page, (100, 100, 200, 300))
    r0.status, r0.translated_text = "translated", "Hi"
    shown, r1 = page.copy(), copy.deepcopy(r0)
    p._render(shown, [r1])  # (read along: its first fill, the model's owed)
    key = p.erase_key(page, r0)
    assert r1.inpainted == LATER and p._owed_state(key) == LATER and not model.given
    saved, r2 = page.copy(), copy.deepcopy(r0)
    with artwork.editing(r2):  # (the editor's Save: the page lettered again)
        p._render(saved, [r2])
    assert len(model.given) == 1 and model.given[0][0].shape[:2] == page.shape[:2]  # (at once, at its size)
    assert p._owed_state(key) == FILLED and isinstance(r2.inpainted, tuple) and (saved != shown).any()
    again, r3 = page.copy(), copy.deepcopy(r0)
    p._render(again, [r3])  # (shown again: the erase kept, no run, and the region says so)
    assert np.array_equal(again, saved) and len(model.given) == 1 and r3.inpainted == FILLED
    step = pl._RefineStep(None, *p._refine_budget(b"page", page.shape[0] * page.shape[1]))
    pl._REFINE.step = step
    try:
        p._render(page.copy(), [copy.deepcopy(r0)])
    finally:
        pl._REFINE.step = None
    assert step.done is None and len(model.given) == 1  # (nothing owed: the pass leaves it)


def test_without_a_gpu_a_rectangle_just_drawn_is_filled_at_once_in_the_page_read_again(later_pipeline):
    p, model = later_pipeline
    page = lettered()
    r = manual_region(page, (100, 100, 200, 300))
    r.status, r.translated_text = "translated", "Hi"
    with p._owed_lock:
        p._framed = [((100, 100, 200, 300), time.monotonic())]  # (`add_region`: the rectangle just drawn)
    out = page.copy()
    p._render(out, [r])
    assert len(model.given) == 1 and model.given[0][0].shape[:2] == page.shape[:2] and not p._framed
    assert isinstance(r.inpainted, tuple) and p._owed_state(p.erase_key(page, r)) == FILLED
    other = manual_region(page, (100, 100, 200, 300))
    other.status, other.translated_text = "translated", "Hi"
    p.erased_regions.clear()
    p._render(page.copy(), [other])  # (taken once: the next showing owes it as a page read along)
    assert len(model.given) == 1 and other.inpainted == LATER


def test_the_preview_asks_for_the_regions_erase_as_the_editors(settings, monkeypatch):
    p = pl.Pipeline(settings, translator=None, cache=None)
    page = lettered()
    r = manual_region(page, (100, 100, 200, 300))
    seen = []
    monkeypatch.setattr(p, "_letter_region", lambda out, region, text, style, part=None:
                        (seen.append(artwork.edited_now(region)), (None, None))[1])
    p.preview_region(page, r, "Hi", None)
    assert seen == [True] and not artwork.edited_now(r)


# ------------------------------------------------------------------ the editor while it waits
class _HeldJobs:
    def __init__(self):
        self.held = []

    def put(self, job):
        self.held.append(job)


class _Drawing:
    """The pipeline's preview as a stand-in: the page with the region's box grey."""

    def page_without(self, result, region):
        return np.asarray(result.original).copy()

    def preview_region(self, page, region, text, style, **part):
        from types import SimpleNamespace

        out = page.copy()
        x0, y0, x1, y1 = region.bbox
        out[y0:y1, x0:x1] = 90
        return out, SimpleNamespace(flags=(), size=20)


class _WaitingEditor:
    def __init__(self, region):
        self.region, self.drawing = region, []

    def winfo_exists(self):
        return True

    def show_lettered(self, picture):
        pass

    def show_fit(self, flags, size=None):
        pass

    def show_drawing(self, on):
        self.drawing.append(on)


@pytest.mark.parametrize("slow", [True, False])
def test_a_preview_slow_to_come_has_the_editors_running_bar_on_until_it_is_there(monkeypatch, slow):
    from types import SimpleNamespace

    from PIL import Image

    from taslation.annotations import RegionStyle
    from taslation.ui import app as app_mod
    from taslation.ui import translator
    from taslation.ui.translator import LivePreview

    class Window:
        _preview_region = app_mod.App._preview_region
        _show_preview = app_mod.App._show_preview

        def __init__(self, result):
            self.pipeline, self.last_result, self._jobs = _Drawing(), result, _HeldJobs()
            self._editor = None
            self.timers = []

        def after(self, _ms, callback):
            self.timers.append(callback)

        def _redisplay(self):
            pass

    monkeypatch.setattr(translator, "DRAWING_SHOWN_S", 0.0 if slow else 60.0)
    result = SimpleNamespace(original=Image.new("RGB", (300, 200), "white"), image=Image.new("RGB", (300, 200)))
    r = SimpleNamespace(bbox=(20, 30, 120, 90))
    w = Window(result)
    w._editor = editor = _WaitingEditor(r)
    preview = LivePreview(result, r)
    w._preview_region(preview, "Hi.", RegionStyle())
    w.timers.pop(0)()  # (looked for: not there yet)
    assert editor.drawing == ([True] if slow else []) and w.timers
    w._jobs.held.pop(0)()  # (the worker letters it)
    w.timers.pop(0)()
    assert editor.drawing == ([True, False] if slow else [False]) and not w.timers and preview.waiting_since is None


# ------------------------------------------------------------------ the real model
def _glyph_grid(h, w, box, seed=0):
    """A drawing's texture *h* by *w* with outlined lettering in a grid over *box*."""
    import cv2

    noise = np.random.default_rng(seed).integers(150, 256, (h, w), dtype=np.uint8)
    gray = cv2.GaussianBlur(noise, (0, 0), 1.0)
    x0, y0, x1, y1 = box
    for y in range(y0 + 6, y1 - 30, 34):
        for x in range(x0 + 6, x1 - 30, 34):
            cv2.rectangle(gray, (x - 3, y - 3), (x + 23, y + 23), 255, -1)
            cv2.rectangle(gray, (x, y), (x + 20, y + 20), 0, 3)
    return np.dstack([gray] * 3)


@needs_lama
def test_the_real_model_fills_a_rectangle_at_its_own_size(monkeypatch):
    from taslation.render import lama

    models = REAL.models_dir
    sizes = []
    run = lama.LamaInpainter.run

    def spied(self, image, mask, *more):
        sizes.append(image.shape[:2])
        return run(self, image, mask, *more)

    monkeypatch.setattr(lama.LamaInpainter, "run", spied)
    box = (100, 100, 900, 700)
    page = _glyph_grid(900, 1100, box)
    before = page.copy()
    eraser = ArtEraser(models, "lama")
    r = manual_region(page, box)
    eraser.erase(page, r)
    eraser.release()
    window = artwork.window(page.shape, 100, 100, 600, 800)
    assert sizes == [(window[3] - window[1], window[2] - window[0])]  # (no scaling: 864 x 664, past both caps)
    assert sizes[0][0] * sizes[0][1] > artwork.LAMA_PART_CPU_PX and eraser.counts["art"] == 1 and not eraser.failed
    assert (page != before).any()


# ------------------------------------------------------------------ where the editor asks
def test_a_resize_or_a_move_letters_the_page_again_with_the_regions_erase_as_the_editors(cached, monkeypatch):
    pipeline, result = cached
    region = result.translated[0]
    seen = []
    monkeypatch.setattr(pipeline, "rerender", lambda res: seen.append(artwork.edited_now(region)))
    x0, y0, x1, y1 = region.bbox
    assert pipeline.move_region(result, region, (x0 + 2, y0 + 2, x1 + 2, y1 + 2))
    assert seen == [True] and region.kind in ("manual", "manual-dark") and not artwork.edited_now(region)


def test_a_rectangle_drawn_is_waited_for_once_and_for_a_while(cached, monkeypatch):
    pipeline, result = cached
    box = (10, 10, 120, 90)
    assert pipeline.add_region(result, box) and [f[0] for f in pipeline._framed] == [box]
    r = manual_region(np.asarray(result.original), box)
    other = manual_region(np.asarray(result.original), (200, 200, 260, 260))
    assert not pipeline._framed_now(other) and pipeline._framed_now(r) and not pipeline._framed_now(r)
    assert pipeline.add_region(result, box)
    monkeypatch.setattr(pl.Pipeline, "FRAMED_HELD_S", 0.0)  # (its page never read again for it: no longer waited for)
    assert not pipeline._framed_now(r) and not pipeline._framed


# ------------------------------------------------------------------ with a GPU: shown first, mended after
class CopyModel(Model):
    """The model a copy loads on the processor (`ArtEraser._load` stood in for): fills the hole with 77; *layers* of
    *layer_s* each with the pass's pause between them (`between`), counted in *ran*; the threads' names kept.
    *parked* is set while the run waits between two layers for a step to want its fill again (it came to the pause
    with no step waiting: `artwork._Forward.go` clear), so that a test knows the run paused whatever its layers take
    on the machine."""

    def __init__(self, device="cpu", layers=1, layer_s=0.0, fails=None):
        super().__init__(device, fails=fails, value=77)
        self.layers, self.layer_s, self.ran = layers, layer_s, 0
        self.names: list[str] = []
        self.parked = threading.Event()

    def run(self, image, mask, between=None):
        self.names.append(threading.current_thread().name)
        for i in range(self.layers):
            time.sleep(self.layer_s)
            self.ran += 1
            if between is not None and i < self.layers - 1:
                job = getattr(between, "__self__", None)
                if job is not None and not job.go.is_set():
                    self.parked.set()
                try:
                    between()
                finally:
                    self.parked.clear()
        return super().run(image, mask, between)


@pytest.fixture
def gpu_pipeline(settings, small_caps, monkeypatch):
    """A pipeline on a computer with a GPU (`has_cuda`) whose session's model is on it (a stand-in, "cuda"), with no
    room there for a 500 x 500 part at its size (about 430 MiB: `place.lama_room_mib` 300); the copies loaded on the
    processor (``made.models``, made by ``made.make``)."""
    from types import SimpleNamespace

    monkeypatch.setattr(artwork, "later_here", lambda models_dir, setting="auto", cuda=None: False)
    monkeypatch.setattr(artwork, "available", lambda models_dir, setting="auto", cuda=None: True)
    monkeypatch.setattr(artwork, "has_cuda", lambda: True)
    monkeypatch.setattr(ArtEraser, "ready", lambda self: True)
    monkeypatch.setattr(place, "lama_room_mib", lambda: 300)
    made = SimpleNamespace(models=[], make=lambda device: CopyModel(device))

    def load(self, device):
        self._model = made.make(device)
        made.models.append(self._model)

    monkeypatch.setattr(ArtEraser, "_load", load)
    p = pl.Pipeline(settings, translator=None, cache=None)
    assert p.art_eraser is not None and not p.art_eraser.later and p.art_eraser.mend and p.art_eraser.mends()
    gpu = Model("cuda")
    p.art_eraser._model = gpu
    return p, gpu, made


def _rectangle(page):
    r = manual_region(page, (100, 100, 200, 300))
    r.status, r.translated_text = "translated", "Hi"
    return r


def _pass_step(p, page, r, cancel=None, held=None):
    step = pl._RefineStep(cancel, *(held or p._refine_budget(b"page", page.shape[0] * page.shape[1])))
    pl._REFINE.step = step
    try:
        out = page.copy()
        p._render(out, [r])
        return out, step
    finally:
        pl._REFINE.step = None


def _paused(p, page, r0, made):
    """A step of the pass on *page* stopped by a turn while the copy's run (``made``'s last model) is at work: the run
    paused - its layer at work ended and the run waiting before the next, however long a layer takes here (the pass's
    thread is below normal priority: on a busy runner a layer of 0.02 s took more than 0.1 s, ci/linux-63's macOS)."""
    cancel = threading.Event()
    held = p._refine_budget(b"page", page.shape[0] * page.shape[1])
    threading.Timer(0.15, cancel.set).start()
    with pytest.raises(Cancelled):
        _pass_step(p, page, copy.deepcopy(r0), cancel, held)
    assert made.models[-1].parked.wait(10)  # (the layer at work ended, the run waits)
    return held


@pytest.mark.parametrize("device, cap", [("cuda", GPU_CAP), ("cpu", CPU_CAP)])
def test_with_a_gpu_a_rectangle_read_along_whose_fill_leaves_the_gpu_gets_a_pages_fill_first(tmp_path, small_caps,
                                                                                            monkeypatch, device, cap):
    monkeypatch.setattr(artwork, "has_cuda", lambda: True)
    monkeypatch.setattr(place, "lama_room_mib", lambda: 300)  # (on "cpu": LaMa itself is on the processor)
    model = Model(device)
    eraser, calls = _eraser(tmp_path, model, mend=True)
    page, before = lettered(), lettered()
    r = manual_region(page, (100, 100, 200, 300))
    eraser.erase(page, r)
    small, _taken = artwork.scaled_part(before, np.zeros(before.shape[:2], bool), cap)
    assert model.sizes == [small.shape[0] * small.shape[1]] and not calls  # (the cap, at once: a page's own fill)
    assert eraser.owes() and eraser.counts["later"] == 1 and eraser.counts["art"] == 1
    assert r.inpainted is None  # (nothing kept under the key of the fill at its size: the editor would take it)
    eraser.erase(lettered(), r)
    assert len(model.sizes) == 2 and eraser.owes()  # (read along again: the same, still owed)
    spent = budget.PageBudget(15.0, PART)
    spent.lama_windows = budget.LAMA_PAGE_WINDOWS
    with budget.adopt(spent):  # (the page's budget as for a page's own region: OpenCV's fill, owed all the same)
        refused = manual_region(lettered(), (100, 100, 200, 300))
        eraser.erase(lettered(), refused)
    assert len(model.sizes) == 2 and refused.refused and eraser.owes() and eraser.counts["telea"] == 1


def test_with_a_gpu_the_picture_drawn_again_read_along_gets_a_pages_fill_first(tmp_path, small_caps, monkeypatch):
    monkeypatch.setattr(artwork, "has_cuda", lambda: True)
    monkeypatch.setattr(place, "lama_room_mib", lambda: 300)
    gpu = Model("cuda")
    eraser, _calls = _eraser(tmp_path, gpu, mend=True)
    page = lettered()
    r = manual_region(page, (100, 100, 200, 300))
    hole = own_erase.lettering_hole(page, r)
    assert eraser.fill_hole(page, r, hole) == "filled" and gpu.sizes[0] <= GPU_CAP and eraser.owes()
    assert r.inpainted is None and (page[hole] != lettered()[hole]).any()
    spent = budget.PageBudget(15.0, PART)
    spent.lama_windows = budget.LAMA_PAGE_WINDOWS
    with budget.adopt(spent):
        assert eraser.fill_hole(lettered(), r, hole) == "owed" and len(gpu.sizes) == 1 and eraser.owes()
    cpu = CopyModel()
    _loads_on_cpu(eraser, monkeypatch, cpu)
    found = region("text", from_model=True)  # (the layout model's: its erase hangs on its reading, which the pass
    page = lettered()  #                        letters again from the cache without - made at once, as before)
    assert eraser.fill_hole(page, found, own_erase.lettering_hole(page, found)) == "filled"
    assert cpu.sizes == [PART] and not eraser.owes() and isinstance(found.inpainted, tuple)


def test_with_a_gpu_where_the_fill_at_its_size_fits_or_the_editor_asks_it_is_made_at_once(tmp_path, small_caps,
                                                                                         monkeypatch):
    monkeypatch.setattr(artwork, "has_cuda", lambda: True)
    monkeypatch.setattr(place, "lama_room_mib", lambda: 10**6)
    gpu = Model("cuda")
    eraser, _calls = _eraser(tmp_path, gpu, mend=True)
    page = lettered()
    eraser.erase(page, manual_region(page, (100, 100, 200, 300)))
    assert gpu.sizes == [PART] and not eraser.owes()  # (room for it on the GPU: as before)
    monkeypatch.setattr(place, "lama_room_mib", lambda: 300)
    cpu = CopyModel()
    loaded = _loads_on_cpu(eraser, monkeypatch, cpu)
    page = lettered()
    r = manual_region(page, (100, 100, 200, 300))
    with artwork.editing(r):
        eraser.erase(page, r)
    assert cpu.sizes == [PART] and loaded == ["cpu"] and not eraser.owes() and eraser.made_now()
    assert isinstance(r.inpainted, tuple) and eraser._model is gpu  # (at once on the processor, as before)


def test_without_a_gpu_nothing_is_mended(tmp_path, small_caps, monkeypatch):
    monkeypatch.setattr(artwork, "has_cuda", lambda: False)
    monkeypatch.setattr(artwork, "on_apple_gpu", lambda: False)  # (nor Apple silicon's GPU this session)
    monkeypatch.setattr(place, "lama_room_mib", lambda: 300)
    cpu = Model("cpu")
    eraser, _calls = _eraser(tmp_path, cpu, mend=True)
    page = lettered()
    assert not eraser.mends()
    eraser.erase(page, manual_region(page, (100, 100, 200, 300)))
    assert cpu.sizes == [PART] and not eraser.owes()  # ("lama" there: at once at its size, as before)
    assert not ArtEraser(tmp_path, "auto", later=True, mend=True).mend  # (the pass there is *later*'s)


def test_on_apple_silicons_gpu_a_rectangle_read_along_is_mended_as_with_cuda(tmp_path, small_caps, monkeypatch):
    """A session whose page erase runs on Apple silicon's GPU (`on_apple_gpu`: no CUDA) mends as one on CUDA does
    (`mends`, the port's rule of `runs_here`): a rectangle of the person's read along whose fill at its size leaves the
    GPU gets a page's fill first, its fill at its size owed to the pass; in the editor it is made at once. Where LaMa is
    not on Apple silicon's GPU this session, nothing is mended, as without a GPU."""
    monkeypatch.setattr(artwork, "has_cuda", lambda: False)
    monkeypatch.setattr(artwork, "on_apple_gpu", lambda: True)
    monkeypatch.setattr(place, "lama_room_mib", lambda: 300)
    gpu = Model("mps")
    eraser, calls = _eraser(tmp_path, gpu, mend=True)
    assert eraser.mends()
    page, before = lettered(), lettered()
    r = manual_region(page, (100, 100, 200, 300))
    eraser.erase(page, r)
    small, _taken = artwork.scaled_part(before, np.zeros(before.shape[:2], bool), GPU_CAP)
    assert gpu.sizes == [small.shape[0] * small.shape[1]] and not calls  # (the cap, at once: a page's own fill)
    assert eraser.owes() and eraser.counts["later"] == 1 and r.inpainted is None
    cpu = CopyModel()
    loaded = _loads_on_cpu(eraser, monkeypatch, cpu)
    page = lettered()
    asked = manual_region(page, (100, 100, 200, 300))
    with artwork.editing(asked):
        eraser.erase(page, asked)
    assert cpu.sizes == [PART] and loaded == ["cpu"] and eraser.made_now() and isinstance(asked.inpainted, tuple)
    monkeypatch.setattr(artwork, "on_apple_gpu", lambda: False)
    assert not eraser.mends()  # (LaMa not on Apple silicon's GPU this session: as on a computer without a GPU)

def test_with_a_gpu_the_page_is_shown_with_a_pages_fill_and_the_pass_mends_it_with_a_copy_of_its_own(gpu_pipeline):
    p, gpu, made = gpu_pipeline
    page = lettered()
    r0 = _rectangle(page)
    shown, r1 = page.copy(), copy.deepcopy(r0)
    p._render(shown, [r1])  # (read along: the cap on the GPU at once, the fill at its size owed)
    key = p.erase_key(page, r0)
    assert len(gpu.sizes) == 1 and gpu.sizes[0] <= GPU_CAP and not made.models
    assert r1.inpainted == LATER and p._owed_state(key) == LATER and p.refines()
    assert ui_refine.owes(type("Shown", (), {"regions": [r1]})()) == 1  # (the window's pass looks at it)
    r2 = copy.deepcopy(r0)
    refined, step = _pass_step(p, page, r2)
    assert step.refined == 1 and step.done == key and not step.dropped and step.pending == 0
    copied = made.models[0]
    assert len(made.models) == 1 and copied.device == "cpu" and copied.sizes == [PART]  # (at its size)
    assert copied.names == ["taslation-refine"] and len(gpu.sizes) == 1 and p.art_eraser._model is gpu
    assert p._owed_state(key) == FILLED and isinstance(r2.inpainted, tuple) and not p.refines()
    changed = np.any(refined != shown, axis=2)  # (the page's swap: the fill at its size under the same lettering)
    assert changed.any() and (refined[changed] == 77).all(axis=-1).mean() > 0.5
    assert (r2.font_size, r2.fitted, r2.letter_flags) == (r1.font_size, r1.fitted, r1.letter_flags)
    again, r3 = page.copy(), copy.deepcopy(r0)
    p._render(again, [r3])  # (shown again: the fill at its size taken, no run)
    assert np.array_equal(again, refined) and r3.inpainted == FILLED and len(gpu.sizes) == 1 and len(made.models) == 1


def test_with_a_gpu_a_turn_pauses_the_pass_and_the_pages_keep_the_gpu(gpu_pipeline):
    p, gpu, made = gpu_pipeline
    made.make = lambda device: CopyModel(device, layers=40, layer_s=0.02)
    page = lettered()
    r0 = _rectangle(page)
    p._render(page.copy(), [copy.deepcopy(r0)])
    key = p.erase_key(page, r0)
    held = _paused(p, page, r0, made)
    paused = made.models[0].ran
    time.sleep(0.3)
    assert 0 < paused < 40 and made.models[0].ran == paused  # (no layer runs while no step waits)
    assert p._owed_state(key) == LATER and p.refines()  # (owed for the next visit)
    assert p.art_eraser._lock.acquire(blocking=False)  # (the session's model and its lock: free for the pages)
    p.art_eraser._lock.release()
    p.art_eraser.erase(lettered(), region())
    assert len(gpu.sizes) == 2 and gpu.sizes[-1] <= GPU_CAP  # (a page's own region meanwhile: on the GPU at once)
    _out, step = _pass_step(p, page, copy.deepcopy(r0), held=held)
    assert step.refined == 1 and made.models[0].ran == 40 and len(made.models) == 1  # (the same run went on)
    assert p._owed_state(key) == FILLED


def test_with_a_gpu_the_editor_asking_meanwhile_has_the_fill_at_its_size_at_once(gpu_pipeline):
    p, gpu, made = gpu_pipeline
    made.make = lambda device: CopyModel(device, layers=40, layer_s=0.02)
    page = lettered()
    r0 = _rectangle(page)
    shown = page.copy()
    p._render(shown, [copy.deepcopy(r0)])
    key = p.erase_key(page, r0)
    _paused(p, page, r0, made)
    (job,) = p.art_eraser._later_jobs.values()
    made.make = lambda device: CopyModel(device)
    saved, r2 = page.copy(), copy.deepcopy(r0)
    with artwork.editing(r2):  # (the editor's Save: the page lettered again)
        p._render(saved, [r2])
    now = made.models[1]
    assert now.sizes == [PART] and now.threads == [threading.get_ident()]  # (at once, on this thread, at its size)
    assert job.done.wait(2) and job.why == artwork.GIVEN_UP and not p.art_eraser._later_jobs  # (the pass's given up)
    assert p._owed_state(key) == FILLED and isinstance(r2.inpainted, tuple) and not p.refines()
    assert (saved != shown).any() and len(gpu.sizes) == 1
    again, r3 = page.copy(), copy.deepcopy(r0)
    p._render(again, [r3])
    assert np.array_equal(again, saved) and r3.inpainted == FILLED and len(made.models) == 2


def test_with_a_gpu_nothing_else_is_owed_and_no_pass_runs(gpu_pipeline, monkeypatch):
    p, gpu, made = gpu_pipeline
    page = lettered()
    r = region()
    r.status, r.translated_text = "translated", "Hi"
    p._render(page.copy(), [r])  # (a page's own region: as before)
    assert len(gpu.sizes) == 1 and r.inpainted != LATER and not p.refines() and not p._owed
    monkeypatch.setattr(place, "lama_room_mib", lambda: 10**6)  # (room on the GPU for the fill at its size)
    page = lettered()
    m = _rectangle(page)
    p._render(page.copy(), [m])
    assert gpu.sizes[-1] == PART and isinstance(m.inpainted, tuple) and not p._owed and not p.refines()
    assert not made.models
    framed = _rectangle(lettered())  # (a rectangle just drawn: the person waits for it, as the editor's)
    monkeypatch.setattr(place, "lama_room_mib", lambda: 300)
    with p._owed_lock:
        p._framed = [((100, 100, 200, 300), time.monotonic())]
    p.erased_regions.clear()
    p._render(lettered(), [framed])
    assert made.models[-1].sizes == [PART] and isinstance(framed.inpainted, tuple) and not p.refines()


def test_with_a_gpu_a_copy_that_cannot_run_ends_the_pass_and_the_editors_erases_are_made_at_once(gpu_pipeline):
    p, gpu, made = gpu_pipeline
    made.make = lambda device: CopyModel(device, fails=RuntimeError("broken"))
    page = lettered()
    r0 = _rectangle(page)
    shown = page.copy()
    p._render(shown, [copy.deepcopy(r0)])
    out, step = _pass_step(p, page, copy.deepcopy(r0))
    assert step.refined == 0 and p.art_eraser.later_failed and not p.art_eraser.mends() and not p.refines()
    assert np.array_equal(out, shown) and p.art_eraser._model is gpu  # (the first fill stays; the GPU's model too)
    made.make = lambda device: CopyModel(device)
    p.erased_regions.clear()
    r = copy.deepcopy(r0)
    p._render(lettered(), [r])
    assert made.models[-1].sizes == [PART] and isinstance(r.inpainted, tuple)  # (read along: at once, as before)
