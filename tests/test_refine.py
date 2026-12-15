"""The inpainting model's fill after the page is shown, on a computer without a GPU (`Pipeline.refine`,
`ArtEraser.later`, `ui.refine`): who gets it, the first fill, a step of the pass from the page as it was with the
lettering as shown, the page's budget, what stops it, and the window's side."""

from __future__ import annotations

import copy
import queue
import threading
import time
from types import SimpleNamespace

import numpy as np
import pytest
from test_artwork import FakeModel, fallback_calls, outlined_on_texture, torch_says  # noqa: F401 - (a fixture)

from taslation import budget
from taslation import pipeline as pl
from taslation.config import LAMA_MODEL, PAGE_MODELS, Settings
from taslation.messages import Cancelled
from taslation.pipeline import Pipeline
from taslation.render import artwork, memo, route
from taslation.render.artwork import DROPPED, FILLED, LATER, ArtEraser
from taslation.ui import refine as ui_refine


def _install(models_dir, models=PAGE_MODELS):
    for model in models:
        for name in model.installed or [n for n, _sha in model.files]:
            (models_dir / model.dirname).mkdir(parents=True, exist_ok=True)
            (models_dir / model.dirname / name).write_bytes(b"x")


# ------------------------------------------------------------------ who gets it
@pytest.mark.page_models
def test_the_fill_comes_after_the_page_on_auto_without_a_gpu_with_the_model_alone(tmp_path):
    models = tmp_path / "models"
    assert not artwork.later_here(models, "auto", cuda=False)  # (not installed: as before, no model at all)
    _install(models, [LAMA_MODEL])
    assert artwork.later_here(models, "auto", cuda=False)
    assert not artwork.later_here(models, "auto", cuda=True)  # (with a GPU: at once)
    assert not artwork.later_here(models, "lama", cuda=False)  # ("lama": at once on the processor)
    assert not artwork.later_here(models, "off", cuda=False)


@pytest.mark.page_models
def test_a_pipeline_without_a_gpu_makes_the_later_erase_and_no_layout_model_unless_asked(tmp_path, torch_says):
    torch_says(False)
    models = tmp_path / "models"
    _install(models)
    made = {}
    for name, extra in (("default", {}), ("layout on", {"detect_model": "on"}), ("lama", {"art_erase": "lama"}),
                        ("off", {"art_erase": "off"}), ("classic", {"erase_mode": "classic"})):
        s = Settings(state_dir=tmp_path / name, models_dir=models, **extra)
        p = Pipeline(s, translator=None, cache=None)
        made[name] = (p.art_eraser is not None and p.art_eraser.later, p.art_eraser is not None, p.layout is not None)
    assert made["default"] == (True, True, False)  # (the layout model on the processor: 0.8 s a page before reading)
    assert made["layout on"] == (False, False, True)  # (its regions' erases from the reading: as before, no model)
    assert made["lama"] == (False, True, True)  # (at once on the processor, the layout model with it: as before)
    assert made["off"] == (False, False, False) and made["classic"] == (False, False, False)


@pytest.mark.page_models
def test_with_a_gpu_or_without_the_model_nothing_changes_and_no_pass_runs(tmp_path, torch_says, sample_page):
    torch_says(True)
    models = tmp_path / "models"
    _install(models)
    p = Pipeline(Settings(state_dir=tmp_path / "gpu", models_dir=models), translator=None, cache=None)
    assert p.art_eraser is not None and not p.art_eraser.later and not p.refines()
    assert p.refine(sample_page) == (None, p.refine(sample_page)[1])
    torch_says(False)
    p = Pipeline(Settings(state_dir=tmp_path / "none", models_dir=tmp_path / "empty"), translator=None, cache=None)
    assert p.art_eraser is None and not p.refines() and p.refine(sample_page)[0] is None


@pytest.mark.page_models
def test_the_system_page_names_lama_in_the_erase_where_it_fills_in_after_the_page(tmp_path, torch_says):
    from taslation import devices
    from taslation.ui.dialogs.system_page import with_later_erase

    torch_says(False)
    models = tmp_path / "models"
    _install(models)
    rows = [devices.StageDevice("detect", "cpu", ("classical",)), devices.StageDevice("erase", "cpu", ("fill",))]
    later = with_later_erase(Settings(state_dir=tmp_path / "a", models_dir=models), rows)
    assert later[0] is rows[0] and later[1].models == (devices.LAMA_NAME, "fill") and later[1].device == "cpu"
    for extra in ({"art_erase": "off"}, {"art_erase": "lama"}, {"erase_mode": "classic"}, {"detect_model": "on"}):
        assert with_later_erase(Settings(state_dir=tmp_path / "b", models_dir=models, **extra), rows) == rows
    torch_says(True)
    assert with_later_erase(Settings(state_dir=tmp_path / "c", models_dir=models), rows) == rows


# ------------------------------------------------------------------ the first fill
def test_a_region_the_model_would_fill_gets_the_fill_without_it_and_is_owed(tmp_path):
    calls, app = fallback_calls()
    eraser = ArtEraser(tmp_path, "auto", app, later=True)
    eraser._model = FakeModel()
    page, r = outlined_on_texture(ring=6)
    expected, r_expected = outlined_on_texture(ring=6)
    if artwork.tone_erase(expected, r_expected) is None:  # (the erase with no model: `Pipeline._erase`)
        app(expected, r_expected)
    eraser.erase(page, r)
    assert eraser._model.runs == 0 and eraser.counts["later"] == 1
    assert (page == expected).all() and (page != outlined_on_texture(ring=6)[0]).any()
    assert eraser.owes() and not eraser.owes()  # (asked, forgotten)
    plain = ArtEraser(tmp_path, "auto", app)
    plain._model = FakeModel()
    page, r = outlined_on_texture(ring=6)
    plain.erase(page, r)
    assert plain._model.runs == 1 and not plain.owes()  # (with the model at once: nothing owed)


# ------------------------------------------------------------------ a step of the pass
class _Model:
    """LaMa's stand-in for the pass: fills the hole with 77, keeps what it was given; *gate* holds a run back; it
    runs *layers* layers of *layer_s* each with the pass's pause between them (`between`), counted in *ran*;
    *pausing* is set while the run is in a pause. *turn* (layer, stop, stopped): a turn during that layer - *stop* set
    as it ends, which ends it only once *stopped* is set (the wait for the fill has given up: a layer at work ends after
    the turn whatever the computer's speed, without a time a test must guess)."""

    def __init__(self, gate: threading.Event | None = None, layers: int = 1, layer_s: float = 0.0,
                 turn: tuple[int, threading.Event, threading.Event] | None = None):
        self.given: list[tuple[np.ndarray, np.ndarray]] = []
        self.gate, self.turn = gate, turn
        self.layers, self.layer_s, self.ran = layers, layer_s, 0
        self.pausing = threading.Event()

    def __call__(self, eraser, device, part, hole, between=None):
        self.given.append((part.copy(), hole.copy()))
        if self.gate is not None:
            self.gate.wait(10)
        for i in range(self.layers):
            time.sleep(self.layer_s)
            self.ran += 1
            if self.turn is not None and self.ran == self.turn[0]:
                self.turn[1].set()
                self.turn[2].wait(10)
            if between is not None and i < self.layers - 1:
                self.pausing.set()
                try:
                    between()
                finally:
                    self.pausing.clear()
        out = part.copy()
        out[hole] = 77
        return out, ""


def _as_try(model):
    """*model* in place of `ArtEraser._try`."""
    return lambda self, device, part, hole, between=None: model(self, device, part, hole, between)


@pytest.fixture
def later_pipeline(settings, monkeypatch):
    """A pipeline whose erase owes the model's fill (`ArtEraser.later`), with LaMa's stand-in (`_Model`)."""
    monkeypatch.setattr(artwork, "later_here", lambda models_dir, setting="auto", cuda=None: True)
    monkeypatch.setattr(ArtEraser, "ready", lambda self: True)
    model = _Model()
    monkeypatch.setattr(ArtEraser, "_try", _as_try(model))
    p = Pipeline(settings, translator=None, cache=None)
    assert p.art_eraser is not None and p.art_eraser.later and p.layout is None
    return p, model


def _translated():
    page, r = outlined_on_texture(ring=6)
    r.status, r.translated_text = "translated", "Hi"
    return page, r


def _step(p, page, r, step):
    pl._REFINE.step = step
    try:
        out = page.copy()
        p._render(out, [r])
        return out
    finally:
        pl._REFINE.step = None


def test_a_step_fills_the_region_from_the_page_as_it_was_and_letters_it_as_shown(later_pipeline, monkeypatch):
    p, model = later_pipeline
    monkeypatch.setattr(artwork, "LATER_PART_PX", 10**7)  # (the window as it is: compared with the page below)
    page, r0 = _translated()
    shown, r1 = page.copy(), copy.deepcopy(r0)
    p._render(shown, [r1])  # (the page as shown: its first fill, the model's fill owed)
    key = p.erase_key(page, r0)
    assert r1.inpainted == LATER and p._owed_state(key) == LATER and not model.given
    assert route.way_of(r1) == "pending"
    r2 = copy.deepcopy(r0)
    step = pl._RefineStep(None, *p._refine_budget(b"page", page.shape[0] * page.shape[1]))
    refined = _step(p, page, r2, step)
    assert step.refined == 1 and step.done == key and not step.dropped
    part, hole = model.given[0]
    x0, y0, x1, y1 = artwork.window(page.shape, *[r0.x0, r0.y0, r0.y1 - r0.y0, r0.x1 - r0.x0])
    assert (part == page[y0:y1, x0:x1]).all()  # (the page as it was: the lettering there, not its first fill)
    assert (part[hole] < 60).any()
    assert (r2.font_size, r2.fitted, r2.letter_flags, r2.plate) == (r1.font_size, r1.fitted, r1.letter_flags, r1.plate)
    assert isinstance(r2.inpainted, tuple) and p._owed_state(key) == FILLED and route.way_of(r2) == "redrawn"
    changed = np.any(refined != shown, axis=2)
    assert changed.any() and (refined[changed] == 77).all(axis=-1).mean() > 0.5  # (the fill, under the same lettering)
    ys, xs = np.nonzero(changed)
    assert x0 <= xs.min() and xs.max() < x1 and y0 <= ys.min() and ys.max() < y1
    again, r3 = page.copy(), copy.deepcopy(r0)
    p._render(again, [r3])  # (the next showing: the model's erase taken, no run, and the region says so)
    assert (again == refined).all() and len(model.given) == 1 and r3.inpainted == FILLED
    assert memo._copied([r2], keep_inpainted=False)[0].inpainted == FILLED  # (a page kept in memory says so too)
    step = pl._RefineStep(None, *p._refine_budget(b"page", page.shape[0] * page.shape[1]))
    _step(p, page, copy.deepcopy(r0), step)
    assert step.done is None and step.refined == 0 and step.pending == 0  # (nothing owed any more)


def test_the_pages_budget_gives_a_region_up_and_it_stays_so(later_pipeline):
    p, model = later_pipeline
    page, r0 = _translated()
    shown = page.copy()
    p._render(shown, [copy.deepcopy(r0)])
    held, charged = p._refine_budget(b"page", page.shape[0] * page.shape[1])
    held.lama_windows = budget.LAMA_PAGE_WINDOWS  # (the page's windows for the model spent)
    step = pl._RefineStep(None, held, charged)
    r = copy.deepcopy(r0)
    out = _step(p, page, r, step)
    assert step.dropped == ["windows"] and step.refined == 0 and step.done is None and not model.given
    assert r.inpainted == DROPPED and (out == shown).all()  # (the first fill stays)
    held.lama_windows = 0
    step = pl._RefineStep(None, held, charged)
    _step(p, page, copy.deepcopy(r0), step)
    assert step.refined == 0 and not model.given  # (given up for the session, as a refused window on the GPU)


def test_a_turn_stops_the_wait_at_once_and_the_fill_is_taken_at_the_next_step(later_pipeline, monkeypatch):
    p, _model = later_pipeline
    gate = threading.Event()
    model = _Model(gate)
    monkeypatch.setattr(ArtEraser, "_try", _as_try(model))
    page, r0 = _translated()
    p._render(page.copy(), [copy.deepcopy(r0)])
    cancel = threading.Event()
    held = p._refine_budget(b"page", page.shape[0] * page.shape[1])
    threading.Timer(0.2, cancel.set).start()
    began = time.monotonic()
    with pytest.raises(Cancelled):
        _step(p, page, copy.deepcopy(r0), pl._RefineStep(cancel, *held))
    assert time.monotonic() - began < 1.0 and len(model.given) == 1  # (stopped while the model ran)
    gate.set()  # (the run goes on and ends on its own thread)
    step = pl._RefineStep(None, *held)
    _step(p, page, copy.deepcopy(r0), step)
    assert step.refined == 1 and len(model.given) == 1 and held[0].lama_windows == 1  # (its fill taken, charged once)


def test_a_turn_pauses_the_run_after_its_layer_and_the_next_step_lets_it_go_on(later_pipeline, monkeypatch):
    p, _model = later_pipeline
    cancel, stopped = threading.Event(), threading.Event()
    model = _Model(layers=40, layer_s=0.02, turn=(3, cancel, stopped))  # (a turn during the third layer)
    monkeypatch.setattr(ArtEraser, "_try", _as_try(model))
    page, r0 = _translated()
    p._render(page.copy(), [copy.deepcopy(r0)])
    held = p._refine_budget(b"page", page.shape[0] * page.shape[1])
    with pytest.raises(Cancelled):
        _step(p, page, copy.deepcopy(r0), pl._RefineStep(cancel, *held))
    # The wait gave up (it took the run's go-ahead back before it said so); now the layer at work ends, and the run
    # pauses after it - not after a time the layers were guessed to take (a loaded runner once took more than 0.1 s
    # for one of these 20 ms layers). The 0.3 s after only give a run that would go on the chance to show it.
    stopped.set()
    end = time.monotonic() + 10.0
    while not model.pausing.is_set() and time.monotonic() < end:
        time.sleep(0.01)
    time.sleep(0.3)
    assert model.ran == 3 and model.pausing.is_set()  # (no layer runs while no step waits)
    step = pl._RefineStep(None, *held)
    _step(p, page, copy.deepcopy(r0), step)
    assert step.refined == 1 and model.ran == 40 and len(model.given) == 1  # (the same run went on to its end)


def test_a_paused_run_is_given_up_for_another_window_or_after_a_while(tmp_path, monkeypatch):
    calls, app = fallback_calls()
    eraser = ArtEraser(tmp_path, "auto", app, later=True)
    model = _Model(layers=40, layer_s=0.02)
    monkeypatch.setattr(ArtEraser, "_try", _as_try(model))
    part = np.full((64, 64, 3), 200, np.uint8)
    hole = np.zeros((64, 64), bool)
    hole[20:40, 20:40] = True

    def stopped(key):
        cancel = threading.Event()
        threading.Timer(0.1, cancel.set).start()
        with pytest.raises(Cancelled):
            eraser._fill_later(part, hole, key, cancel)
        return eraser._later_jobs[key]

    first = stopped(b"a")
    filled = eraser._fill_later(part, hole, b"b")  # (another window: the paused run is given up, the model free)
    assert (filled[hole] == 77).all() and first.done.wait(1) and first.why == artwork.GIVEN_UP
    assert b"a" not in eraser._later_jobs and len(model.given) == 2
    monkeypatch.setattr(artwork, "LATER_PAUSE_S", 0.1)
    second = stopped(b"a")
    assert second.done.wait(1) and second.why == artwork.GIVEN_UP and second.filled is None  # (paused too long)
    filled = eraser._fill_later(part, hole, b"a")  # (asked again: run afresh)
    assert (filled[hole] == 77).all() and len(model.given) == 4


def test_the_network_a_layer_at_a_time_gives_the_very_same_picture():
    torch = pytest.importorskip("torch")
    from taslation.render import lama

    torch.manual_seed(3)
    net = lama.Lama().eval()
    image, mask = torch.rand(1, 3, 32, 40), (torch.rand(1, 1, 32, 40) > 0.7).float()
    calls = []
    with torch.inference_mode():
        plain = net(image, mask)
        stepped = net.stepped(image, mask, lambda: calls.append(1))
    assert torch.equal(plain, stepped) and len(calls) == len(net.model) - 1


def test_the_pass_runs_the_model_on_few_threads_below_normal(later_pipeline, monkeypatch):
    p, _model = later_pipeline
    seen = {}

    def run(self, device, part, hole, between=None):
        from taslation.threads import thread_priority

        seen["priority"] = thread_priority()
        seen["thread"] = threading.current_thread().name
        out = part.copy()
        out[hole] = 77
        return out, ""

    monkeypatch.setattr(ArtEraser, "_try", run)
    page, r0 = _translated()
    p._render(page.copy(), [copy.deepcopy(r0)])
    _step(p, page, copy.deepcopy(r0), pl._RefineStep(None, *p._refine_budget(b"p", 1)))
    assert seen["thread"] == "taslation-refine" and seen["priority"] in (None, -1)  # (below normal where it is known)


# ------------------------------------------------------------------ the window's side
class _Pipeline:
    def __init__(self):
        self.behind_stop = None
        self.asked = []

    def refines(self):
        return True

    def behind_allowed(self):
        return True

    def refine(self, image, cancel=None):
        self.asked.append(image)
        while not cancel.is_set():
            time.sleep(0.01)
        raise Cancelled


def _window(regions):
    result = SimpleNamespace(original=object(), image=object(), regions=regions)
    events = []
    return SimpleNamespace(pipeline=_Pipeline(), last_result=result, ready=True, busy=False, _queued=None,
                           _jobs=queue.Queue(), _following=None, _post=lambda kind, **data: events.append((kind, data)),
                           _redisplay=lambda: events.append(("redisplay", {})), events=events)


def test_the_pass_waits_for_the_page_to_be_finished_and_for_the_hold(monkeypatch):
    owed = SimpleNamespace(inpainted=LATER)
    w = _window([owed])
    w.busy = True  # (the page's job at work: its translation, its lettering)
    ui_refine.tick(w)
    ui_refine.tick(w)
    assert w._jobs.empty()
    w.busy = False
    ui_refine.tick(w)  # (the page seen: its hold begins)
    assert w._jobs.empty()
    monkeypatch.setattr(ui_refine, "HOLD_S", 0.0)
    w._jobs.put(lambda: None)  # (a job waiting: it comes first)
    ui_refine.tick(w)
    assert w._jobs.qsize() == 1
    w._jobs.get()
    ui_refine.tick(w)
    assert w._jobs.qsize() == 1 and w._refine_queued
    w.last_result.regions = [SimpleNamespace(inpainted=None)]
    w._refine_queued = False
    w._jobs.get()
    ui_refine.tick(w)
    assert w._jobs.empty()  # (nothing owed: nothing to do)


def test_a_turn_stops_the_step_under_way_at_once():
    w = _window([SimpleNamespace(inpainted=LATER)])
    t = threading.Thread(target=ui_refine.step_of, args=(w, w.pipeline, w.last_result, w.last_result.image))
    t.start()
    for _ in range(200):
        if w.pipeline.behind_stop is not None:
            break
        time.sleep(0.01)
    began = time.monotonic()
    w.pipeline.behind_stop.set()  # (what `ui.live._stop_behind` does at a turn)
    t.join(2)
    assert not t.is_alive() and time.monotonic() - began < 0.5
    assert w.events[-1][0] == "refined" and w.events[-1][1]["step"] is None and w.pipeline.behind_stop is None


def test_the_steps_page_is_shown_only_on_the_same_page_lettered_the_same():
    def regions():
        return [SimpleNamespace(bbox=(0, 0, 9, 9), status="translated", translated_text="Hi", font_size=20, size_cap=0,
                                fitted="", letter_flags=(), plate="", kept="", ceded=None, style=None, inpainted=LATER)]

    w = _window(regions())
    of, image = w.last_result, w.last_result.image
    new = regions()
    new[0].inpainted = ("key", None, None)
    new[0].erase_route = route.Route(way="redrawn")
    page = SimpleNamespace(image=object(), regions=new)
    w._refine_queued = True
    ui_refine.shown(w, {"of": of, "image": image, "page": page, "step": SimpleNamespace(refined=1, dropped=[],
                                                                                         pending=0)})
    assert of.image is page.image and of.regions[0].inpainted == ("key", None, None) and not w._refine_queued
    assert of.regions[0].erase_route is new[0].erase_route  # (the way the pass's erase went: the editor's line)
    assert ("redisplay", {}) in w.events and w._refine_done_for is of
    w = _window(regions())
    of, image = w.last_result, w.last_result.image
    moved = regions()
    moved[0].font_size = 18  # (lettered otherwise: the page on show stays)
    ui_refine.shown(w, {"of": of, "image": image, "page": SimpleNamespace(image=object(), regions=moved),
                        "step": SimpleNamespace(refined=1, dropped=[], pending=1)})
    assert of.image is image and of.regions[0].inpainted == LATER and w._refine_moved == 1
    # a cap another by a point (the book's usual size moved since: a region whose own lettering was not measured) where
    # the size it was set at is the same: the same lettering
    w = _window(regions())
    of, image = w.last_result, w.last_result.image
    capped = regions()
    capped[0].size_cap, capped[0].inpainted = 22, ("key", None, None)
    of.regions[0].size_cap = 23
    ui_refine.shown(w, {"of": of, "image": image, "page": SimpleNamespace(image=object(), regions=capped),
                        "step": SimpleNamespace(refined=1, dropped=[], pending=0)})
    assert of.image is not image and getattr(w, "_refine_moved", 0) == 0 and of.regions[0].size_cap == 23
    # a region left as drawn (an unsure reading, no Japanese) comes "unmatched" on the step's page, lettered from the
    # cache, which keeps no judgement of it: the same lettering - but not where the one is lettered and the other not
    for left, there, same in (("low-confidence", "unmatched", True), ("not-japanese", "unmatched", True),
                              ("translated", "unmatched", False), ("unmatched", "erase", False)):
        w = _window(regions() + regions())
        of, image = w.last_result, w.last_result.image
        of.regions[1].status, of.regions[1].font_size, of.regions[1].inpainted = left, 0, None
        new = regions() + regions()
        new[0].inpainted = ("key", None, None)
        new[1].status, new[1].fitted, new[1].inpainted = there, "x", None
        ui_refine.shown(w, {"of": of, "image": image, "page": SimpleNamespace(image=object(), regions=new),
                            "step": SimpleNamespace(refined=1, dropped=[], pending=0)})
        assert (of.image is not image) == same and getattr(w, "_refine_moved", 0) == (0 if same else 1)
        assert of.regions[1].status == left  # (the regions on show keep theirs)
    w = _window(regions())
    of, image = w.last_result, w.last_result.image
    w.last_result = SimpleNamespace(regions=[])  # (another page on show by now)
    ui_refine.shown(w, {"of": of, "image": image, "page": SimpleNamespace(image=object(), regions=regions()),
                        "step": SimpleNamespace(refined=1, dropped=[], pending=0)})
    assert of.image is image
