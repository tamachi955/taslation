"""What runs on the GPU for the session (`taslation.ocr.place`): one judgement at the start - the card's capacity, less
every part the settings put on the GPU at its measured peak and this process's context, must leave the margin free;
nothing else is read for it (no free memory, no other program) - enough or short by N MiB; short, what does not fit
goes to the processor in a fixed order (only as many parts as it takes, never one a setting fixed), or the window
asks; nothing moves during the session but the one-way net of a failure on the GPU; the readers go where the plan has
them; the System page and ``taslation doctor`` say where they are, why, and what the start found short. Everything
here uses stand-ins: no GPU, no model, no engine but the stand-in one. (The start's dialog and the window's start:
tests/test_gpu_short_dialog.py.)"""

from __future__ import annotations

import dataclasses
import json
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from conftest import requires_ocr

from taslation import analysis, devices, llama_server
from taslation.config import ConfigError, Settings
from taslation.devices import stage_devices
from taslation.ocr import place, readers
from taslation.ocr.place import (CHARSPOT_MIB, CONTEXT_MIB, CPT, CPT_MIB, FLOOR_MIB, KNOWN_TRANSLATORS, LAMA_MIB,
                                 LAMA_TALL_MIB, LAYOUT_MIB, LAMA, LAYOUT, MARGIN_MIB, NAR_MIB, READERS,
                                 READERS_GRAPHS_MIB, TRANSLATOR,
                                 DeviceModels, GpuFacts, Need, Placement, Plan, judge, left_at_peak, short_by)

OCR = CHARSPOT_MIB + NAR_MIB
ASKED = (READERS, LAMA, LAYOUT, TRANSLATOR)  # (what could go to the processor, asked, with CPT not among the needs)
PLAMO_NAME = "taslation-plamo3-translate-2b"
PLAMO = KNOWN_TRANSLATORS[(PLAMO_NAME, 8192)][("q8_0", False)]  # (a server without the window cache)
PLAMO_WINDOW = KNOWN_TRANSLATORS[(PLAMO_NAME, 8192)][("q8_0", True)]  # (the default: with it, on a 6 GB card)
QWEN = KNOWN_TRANSLATORS[("qwen3.5:4b", 16384)][("q8_0", True)]  # (the chat model: Portuguese (Brazil), Turkish)
GPU = "NVIDIA Test GPU"
REAL_GATHER = place.gather  # (taken before conftest's stand-in is put in its place for every test)
REAL_SERVER_CACHE = place.server_cache  # (likewise)
# the smallest card with room for `_needs()` (PLaMo with the window cache, charspot and nar, LaMa, the layout model:
# 3530 MiB, the context 100, the margin 490): a card EDGE - N MiB is short by N
EDGE = PLAMO_WINDOW + OCR + LAMA_MIB + LAYOUT_MIB + CONTEXT_MIB + MARGIN_MIB


def _settings(tmp_path: Path, **kw) -> Settings:
    return Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models", **kw)


def _needs(translator=PLAMO_WINDOW, ocr=OCR, lama=LAMA_MIB, layout=LAYOUT_MIB, fixed=(), graphs=0,
           cpt=0) -> list[Need]:
    """The default settings' needs on a 6 GB card (PLaMo with the window cache, both readers, LaMa, the layout model);
    a part given as 0 is not on the GPU; *fixed*: the parts a setting fixes there; *graphs*: the readers' CUDA graphs
    with them (their need's extra; `place.needs` counts `READERS_GRAPHS_MIB`); *cpt*: CPT's need (`place.needs`
    counts `CPT_MIB` where all three readers are installed)."""
    graphs = graphs if ocr else 0
    parts = ((TRANSLATOR, translator, 0), (READERS, ocr + graphs, graphs), (CPT, cpt, 0), (LAMA, lama, 0),
             (LAYOUT, layout, 0))
    return [Need(part, mib, part in fixed, extra) for part, mib, extra in parts if mib]


def _every(**kw) -> list[Need]:
    """What the default settings put on the GPU with all three readers installed: `_needs` with the readers' graphs
    and CPT."""
    return _needs(graphs=READERS_GRAPHS_MIB, cpt=CPT_MIB, **kw)


def _card(total: int = 6144) -> GpuFacts:
    """A card of *total* MiB: all the judgement reads of it."""
    return GpuFacts(total=total)


# ------------------------------------------------------------------ the judgement
def test_left_at_the_peak_is_the_card_s_capacity_less_every_need_and_this_process_s_context():
    assert left_at_peak(_card(), _needs()) == 6144 - (PLAMO_WINDOW + OCR + LAMA_MIB + LAYOUT_MIB) - CONTEXT_MIB
    assert left_at_peak(_card(), _needs(ocr=0, lama=0, layout=0)) == 6144 - PLAMO_WINDOW  # (no torch part)
    assert short_by(_card(EDGE), _needs()) == 0 and short_by(_card(EDGE - 1), _needs()) == 1


def test_the_card_s_capacity_is_all_that_is_read_of_it(tmp_path, monkeypatch):
    """Nothing of the moment goes into the judgement: not the card's used or free memory, not this process's, not what
    the translation engine holds - the same card is judged the same whatever other programs hold, before a start or
    after it."""
    assert [f.name for f in dataclasses.fields(GpuFacts)] == ["total", "readers_only"]  # (whose card it is)
    monkeypatch.setattr(place, "_translator_need", lambda *a, **k: pytest.fail("the translator was counted as a fact"))
    s = _settings(tmp_path)
    for used in (300, 2700, 5900):  # (the desktop alone, a browser and a game, a card past full)
        monkeypatch.setattr(devices, "nvml_usage_mib", lambda used=used: (6144, used))
        assert REAL_GATHER(s) == GpuFacts(6144) and place.card_total() == 6144
    for gone in ("SWAY_MIB", "snapshot", "own_mib", "card_memory", "wait_freed", "FREED_S", "FREED_SHARE",
                 "other_models", "Loaded", "say_facts"):
        assert not hasattr(place, gone), gone


def test_no_nvidia_gpu_has_no_capacity_and_no_facts(tmp_path, monkeypatch):
    monkeypatch.setattr(devices, "nvml_usage_mib", lambda: None)
    monkeypatch.setattr(place.sys, "platform", "win32")  # (Windows: torch's figure is this process's alone)
    assert place.card_total() is None and REAL_GATHER(_settings(tmp_path)) is None


def test_the_margin_is_the_driver_s_floor_alone():
    """Of the margin of before - the driver's floor and how far other programs' memory rose at once - the floor is
    left: TASlation's own count is kept that far under the card's capacity; other programs are not counted."""
    manual = (Path(__file__).resolve().parents[1] / "docs" / "MANUAL.md").read_text(encoding="utf-8")
    assert (FLOOR_MIB, MARGIN_MIB) == (490, 490)
    assert round(MARGIN_MIB * place.MiB / 1e8) * 100 == 500 and "about 500 MB of it left free" in manual


def test_a_6_gb_card_puts_everything_on_the_gpu():
    """The owner's card (GTX 1660 Ti, 6 GB), as the A/B rounds of 2026-11-30 found it: every part on the GPU, the
    readers' graphs and CPT among them, nothing asked - on a screen up to 1440 px and on a taller one (LaMa's larger
    windows); with the figures measured for the engine (2026-12-02) the chat model of two languages too."""
    plan = judge(_card(), _every())
    assert plan == Plan((TRANSLATOR, READERS, CPT, LAMA, LAYOUT), (), 0, 1874, place.ROOM, place.TO_PROCESSOR)
    assert plan.graphs and not plan.asks
    tall = judge(_card(), _every(lama=LAMA_TALL_MIB))
    assert tall.cpu == () and tall.graphs and tall.left == 1584 and tall.why == place.ROOM
    plain = judge(_card(), _every(translator=PLAMO))  # (a server without the window cache)
    assert plain.cpu == () and plain.left == 1904
    chat = judge(_card(), _every(translator=QWEN))
    assert chat.cpu == () and chat.graphs and not chat.asks and chat.why == place.ROOM and chat.left == 714


@pytest.mark.parametrize("total", [8192, 10240, 12288, 16384, 24576])
def test_8_gb_and_more_puts_everything_on_the_gpu(total):
    plan = judge(_card(total), _every(lama=LAMA_TALL_MIB))
    assert plan.cpu == () and plan.graphs and plan.why == place.ROOM and plan.short == 0
    assert judge(_card(total), _every(translator=QWEN, lama=LAMA_TALL_MIB)).cpu == ()


def test_a_4_gb_card_and_smaller_send_the_parts_to_the_processor_in_their_order():
    """4 GB: the readers' graphs off and CPT on the processor unasked, room for the rest; 100 MiB less, still 24 MiB
    short - the start asks, and Start on the processor sends the readers there too; smaller cards send LaMa, the layout
    model and at last the translation model, in that order, only as many as it takes."""
    four = judge(_card(4096), _every())
    assert four.why == place.ROOM and not four.asks and four.short == 0 and four.cpu == (CPT,) and not four.graphs
    assert four.gpu == (TRANSLATOR, READERS, LAMA, LAYOUT) and four.left == MARGIN_MIB + 76
    less = judge(_card(3996), _every())
    assert less.why == place.SHORT and less.asks and less.short == 24 and less.cpu == (CPT,) and not less.graphs
    assert less.could == ASKED and less.gpu == (TRANSLATOR, READERS, LAMA, LAYOUT)
    for total, cpu in ((3996, (CPT, READERS)), (3072, (CPT, READERS, LAMA)), (2560, (CPT, READERS, LAMA, LAYOUT)),
                       (2048, place.TO_PROCESSOR)):
        plan = judge(_card(total), _every(), "processor")
        assert plan.cpu == cpu and plan.why == place.PROCESSOR and not plan.asks, total
        assert plan.gpu == tuple(p for p in (TRANSLATOR, READERS, LAMA, LAYOUT) if p not in cpu), total
    assert devices.parts_text(judge(_card(3996), _every(), "processor").cpu) == "the OCR readers"


def test_a_card_whose_capacity_is_not_known_starts_as_before_on_the_processor(tmp_path, monkeypatch):
    """No figure of the card (no NVML; not Windows and torch's CUDA not up): nothing judged, nothing asked - the
    readers on the processor (`UNKNOWN`), LaMa and the layout model as the settings say, as a start was without one."""
    monkeypatch.setattr(devices, "nvml_usage_mib", lambda: None)
    monkeypatch.setattr(place.sys, "platform", "win32")
    monkeypatch.setattr(place, "gather", REAL_GATHER)
    monkeypatch.setattr(place, "needs", lambda *a, **k: pytest.fail("the needs were counted without a card"))
    s = _settings(tmp_path)
    assert place.plan_for(s) == Plan(why=place.NO_GPU) and not place.plan_for(s).asks
    assert place.readers_placement(s, cuda=True) == Placement("cpu", place.UNKNOWN)
    assert place.cpt_placement(s, cuda=True) == Placement("cpu", place.UNKNOWN)
    assert place.on_gpu(LAMA) and place.on_gpu(LAYOUT) and devices.plan_text() == ""


def test_the_page_models_are_counted_at_their_measured_peaks():
    """What the page models' figures stand on (the module's comments; the translation models': the test of PLaMo's
    table below): the layout model, whose input is always one size (640 px square), at its measured peak rounded up
    to 10 MiB, nothing added for inputs not measured; LaMa a fifth past the largest window met."""
    from taslation.detect import layout

    assert layout.SIZE == 640 and 356 <= LAYOUT_MIB < 366
    assert LAMA_MIB >= round(564 * 1.2)  # (552-564 MiB at the largest windows met on screens up to 1440 px)


def test_the_readers_cuda_graphs_are_left_off_unasked_where_the_room_is_short_with_them():
    """A card with room for everything but the graphs' 270 MiB: the readers stay on the GPU without them, nothing
    asked, the rest judged as without graphs - enough down to `EDGE`, short below it as ever (and asked about, short by
    what it lacks without them)."""
    with_graphs = _needs(graphs=READERS_GRAPHS_MIB)
    assert READERS_GRAPHS_MIB == 270
    room = judge(_card(EDGE + 270), with_graphs)
    assert room.graphs and room.why == place.ROOM and room.left == MARGIN_MIB and READERS in room.gpu
    bare = judge(_card(EDGE + 269), with_graphs)
    assert not bare.graphs and bare.why == place.ROOM and not bare.asks and READERS in bare.gpu
    assert bare.short == 0 and bare.left == MARGIN_MIB + 269
    assert judge(_card(EDGE), with_graphs) == Plan((TRANSLATOR, READERS, LAMA, LAYOUT), (), 0, MARGIN_MIB, place.ROOM,
                                                   ASKED, graphs=False)
    short = judge(_card(EDGE - 1), with_graphs)
    assert short.asks and short.short == 1 and not short.graphs
    assert judge(_card(EDGE - 1), _needs()).graphs  # (no graphs counted, none left off: a plan's default)


def test_where_parts_go_to_the_processor_the_graphs_stay_if_the_rest_has_room_for_them():
    moved = judge(_card(EDGE - 1), _needs(graphs=READERS_GRAPHS_MIB), "processor")
    assert moved.cpu == (READERS,) and not moved.graphs  # (the readers on the processor: no graphs there)
    fixed = judge(_card(EDGE - 1), _needs(graphs=READERS_GRAPHS_MIB, fixed=(READERS,)), "processor")
    assert fixed.cpu == (LAMA,) and READERS in fixed.gpu and fixed.graphs  # (LaMa's room holds them)
    assert fixed.left == left_at_peak(_card(EDGE - 1), _needs(lama=0, graphs=READERS_GRAPHS_MIB))
    tight = judge(_card(EDGE - LAMA_MIB), _needs(graphs=READERS_GRAPHS_MIB, fixed=(READERS,)), "processor")
    assert tight.cpu == (LAMA,) and not tight.graphs and tight.left == MARGIN_MIB


def test_cpt_goes_to_the_processor_unasked_after_the_graphs_where_the_room_is_short_with_it():
    """CPT is a part of its own at its measured figure (442 MiB of this process at most beside the rest, its weights'
    423.2 among them, 2026-11-30, for manga-ocr-base-CPT-flex; manga-ocr-base-CPT 20 MiB more, as measured for the
    comparison of 2026-12-07), the first of `TO_PROCESSOR`, and goes there without asking (on the processor it cost the
    made-up art spreads nothing measurable): where the start is short with everything, the readers' graphs are left off
    first, then CPT goes, the graphs kept after all where the rest has room for them. Everything with 4760 MiB of the
    card (`EDGE` + 740; the 6 GB card has 1384 to spare); CPT on the GPU without the graphs down to 4490; CPT on the
    processor with the graphs down to 4290, without them down to `EDGE`; below it short as ever, asked about by what
    the rest lacks (CPT on the processor already), and Start on the processor sends the readers there too."""
    assert CPT_MIB == 470 and -(-442 // 10) * 10 + 20 == CPT_MIB
    assert EDGE == 4020  # (PLaMo with the window cache as measured with the engine, 1970)
    both = _every()
    everything = judge(_card(EDGE + 740), both)
    assert everything.gpu == (TRANSLATOR, READERS, CPT, LAMA, LAYOUT) and everything.cpu == () and everything.graphs
    assert everything.left == MARGIN_MIB and everything.why == place.ROOM and everything.could == place.TO_PROCESSOR
    for total, gpu, graphs, left in ((EDGE + 739, True, False, MARGIN_MIB + 269), (EDGE + 470, True, False, MARGIN_MIB),
                                     (EDGE + 469, False, True, MARGIN_MIB + 199),
                                     (EDGE + 270, False, True, MARGIN_MIB),
                                     (EDGE + 269, False, False, MARGIN_MIB + 269), (EDGE, False, False, MARGIN_MIB)):
        plan = judge(_card(total), both)
        assert (CPT in plan.gpu, plan.graphs, plan.left) == (gpu, graphs, left), total
        assert plan.cpu == (() if gpu else (CPT,)) and READERS in plan.gpu and plan.why == place.ROOM, total
        assert plan.short == 0 and not plan.asks, total
    short = judge(_card(EDGE - 1), both)
    assert short.why == place.SHORT and short.short == 1 and short.asks and short.cpu == (CPT,) and not short.graphs
    assert short.could == ASKED and short.gpu == (TRANSLATOR, READERS, LAMA, LAYOUT)
    offer = judge(_card(EDGE - 1), both, "processor")
    assert offer.cpu == (CPT, READERS) and offer.gpu == (TRANSLATOR, LAMA, LAYOUT) and offer.short == 1
    assert devices.parts_text(offer.cpu) == "the OCR readers"  # (all three: CPT went before them)
    assert devices.parts_text((CPT,)) == "manga-ocr-base-CPT"
    place.third_loaded("manga-ocr-base-CPT-flex")  # (the readers of an update that has not fetched it yet)
    assert devices.parts_text((CPT,)) == "manga-ocr-base-CPT-flex"


def test_cpt_fixed_by_the_setting_never_goes_and_a_forced_start_leaves_it_to_the_processor():
    """``ocr_runs_on`` "gpu" fixes CPT with the readers: never sent to the processor, nothing asked, the start goes on
    short as the settings say. Forced by another part (a number of layers for the translation model), CPT not fixed
    goes to the processor unasked as ever."""
    fixed = judge(_card(EDGE + 404), _every(fixed=(READERS, CPT)), "processor")
    assert CPT in fixed.gpu and fixed.cpu == (LAMA,) and fixed.forced and not fixed.asks
    forced = judge(_card(EDGE - 196), _needs(cpt=CPT_MIB, fixed=(TRANSLATOR,)))
    assert forced.cpu == (CPT,) and forced.why == place.SHORT and forced.short == 196 and not forced.asks


def test_enough_puts_everything_on_the_gpu_and_asks_nothing():
    plan = judge(_card(EDGE), _needs())
    assert plan == Plan((TRANSLATOR, READERS, LAMA, LAYOUT), (), 0, MARGIN_MIB, place.ROOM, ASKED)
    assert not plan.asks


def test_short_asks_with_everything_where_the_settings_put_it_until_answered():
    plan = judge(_card(EDGE - 196), _needs())
    assert plan.why == place.SHORT and plan.short == 196 and plan.asks and plan.cpu == ()
    assert plan.gpu == (TRANSLATOR, READERS, LAMA, LAYOUT)


def test_the_processor_takes_only_as_many_parts_as_it_takes_least_loss_first():
    """The order: CPT (a few crops a page; unasked: the test below), the readers (their reads overlap the
    translation), LaMa, the layout model, the translation model last; the context goes with the last torch part."""
    assert place.TO_PROCESSOR == (CPT, READERS, LAMA, LAYOUT, TRANSLATOR) and place.UNASKED == (CPT,)
    for short, moved in ((1, (READERS,)), (OCR, (READERS,)), (OCR + 1, (READERS, LAMA)),
                         (OCR + LAMA_MIB, (READERS, LAMA)), (OCR + LAMA_MIB + 1, (READERS, LAMA, LAYOUT)),
                         (OCR + LAMA_MIB + LAYOUT_MIB + CONTEXT_MIB, (READERS, LAMA, LAYOUT)),
                         (OCR + LAMA_MIB + LAYOUT_MIB + CONTEXT_MIB + 1, (READERS, LAMA, LAYOUT, TRANSLATOR))):
        plan = judge(_card(EDGE - short), _needs(), "processor")
        assert plan.cpu == moved and plan.why == place.PROCESSOR and plan.short == short, short
        assert plan.gpu == tuple(p for p in (TRANSLATOR, READERS, LAMA, LAYOUT) if p not in moved)
        assert not plan.asks
    everything = judge(_card(512), _needs(), "processor")  # (nothing fits: all of it on the processor)
    assert everything.cpu == ASKED and everything.gpu == () and everything.short == EDGE - 512
    with_cpt = judge(_card(512), _needs(cpt=CPT_MIB), "processor")
    assert with_cpt.cpu == place.TO_PROCESSOR and with_cpt.gpu == () and with_cpt.short == EDGE - 512


def test_a_part_a_setting_fixes_is_counted_and_never_sent_to_the_processor():
    """A setting that forces a part onto the GPU never asks: the start goes on short as the settings say; with
    ``gpu_short`` "processor" the other parts go to the processor as ever."""
    for fixed in ((READERS,), (TRANSLATOR,)):  # (``ocr_runs_on`` "gpu"; ``translator_device`` "gpu")
        asked = judge(_card(EDGE - 196), _needs(fixed=fixed))
        assert asked.why == place.SHORT and asked.short == 196 and asked.forced and not asked.asks and not asked.cpu
    plan = judge(_card(EDGE - 196), _needs(fixed=(READERS,)), "processor")
    assert plan.cpu == (LAMA,) and READERS in plan.gpu and plan.could == (LAMA, LAYOUT, TRANSLATOR)
    assert not judge(_card(EDGE - 196), _needs()).forced
    assert judge(_card(EDGE - OCR - 276), _needs(ocr=0)).asks  # ("cpu" forces nothing)
    every = _needs(fixed=(TRANSLATOR, READERS, LAMA, LAYOUT))
    for choice in ("ask", "processor"):
        fixed = judge(_card(EDGE - 196), every, choice)  # (nothing could go: nothing asked, nothing moved)
        assert fixed.why == place.SHORT and fixed.short == 196 and not fixed.asks and fixed.cpu == ()


def test_no_nvidia_gpu_judges_and_asks_nothing(tmp_path):
    plan = judge(None, _needs())
    assert plan.why == place.NO_GPU and not plan.asks and plan.short == 0
    assert place.make_plan(_settings(tmp_path), facts=lambda s: None) == Plan(why=place.NO_GPU)
    assert place.make_plan(_settings(tmp_path), "processor", facts=lambda s: None) == Plan(why=place.NO_GPU)


def test_a_plan_is_made_on_the_card_s_capacity_and_the_needs_of_the_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(place, "needs", lambda settings, cuda=None: _needs())
    s = _settings(tmp_path)
    assert place.make_plan(s, facts=lambda _s: _card(EDGE)).why == place.ROOM
    assert place.make_plan(s, facts=lambda _s: _card(EDGE - 196)).asks
    assert place.make_plan(s, "processor", facts=lambda _s: _card(EDGE - 196)).cpu == (READERS,)


def test_a_judgement_says_what_it_stood_on_in_numbers(tmp_path, monkeypatch, caplog):
    """Two starts that judged otherwise are told apart by the log alone, and by the analysis log's ``gpu`` line: the
    card's capacity, each need (LaMa's tall figure, the translator's by the window cache, the readers' graphs), the
    context and the margin, what is left and short, and the MiB short as each part goes to the processor in turn - the
    graphs first, then `TO_PROCESSOR`'s order -, the outcome: numbers and the program's own names."""
    monkeypatch.setattr(place, "needs", lambda settings, cuda=None: _every())
    analysis.start(tmp_path, "on")
    try:
        with caplog.at_level("INFO", logger="taslation.ocr.place"):
            place.settle(place.make_plan(_settings(tmp_path), facts=lambda _s: _card(EDGE + 404)))
        (line,) = [r for r in analysis.records() if r.get("type") == "gpu"]
    finally:
        analysis.stop()
    said = [r.getMessage() for r in caplog.records if r.getMessage().startswith("the GPU at the judgement")]
    assert said == [
        f"the GPU at the judgement: capacity {EDGE + 404} MiB; needs translator {PLAMO_WINDOW}, readers "
        f"{OCR + READERS_GRAPHS_MIB} (graphs {READERS_GRAPHS_MIB}), cpt {CPT_MIB}, lama {LAMA_MIB}, layout {LAYOUT_MIB}, "
        f"the context {CONTEXT_MIB}, the margin {MARGIN_MIB}; left 154 MiB at the peak, short by 336; short with each "
        f"part on the processor in turn: graphs 66, cpt 0, readers 0, lama 0, layout 0, translator 0; the plan: "
        f"translator, readers, lama, layout on the GPU, cpt on the processor (room, graphs kept, 624 MiB left)"]
    assert {k: v for k, v in line.items() if k not in ("v", "t")} == {
        "type": "gpu", "capacity": EDGE + 404, "context": CONTEXT_MIB, "margin": MARGIN_MIB, "choice": "ask",
        "needs": [["translator", PLAMO_WINDOW], ["readers", OCR + READERS_GRAPHS_MIB], ["cpt", CPT_MIB],
                  ["lama", LAMA_MIB], ["layout", LAYOUT_MIB]],
        "graphs_mib": READERS_GRAPHS_MIB, "fixed": [], "left": 154, "short": 336,
        "short_after": [["graphs", 66], ["cpt", 0], ["readers", 0], ["lama", 0], ["layout", 0], ["translator", 0]],
        "gpu": ["translator", "readers", "lama", "layout"], "cpu": ["cpt"], "why": "room", "graphs": True,
        "plan_short": 0, "plan_left": 624}
    assert json.dumps(line)  # (numbers and names only: what the log keeps)
    settled = [r.getMessage() for r in caplog.records if r.getMessage().startswith("the GPU for this session")]
    assert settled == ["the GPU for this session: translator, readers, lama, layout on the GPU, cpt on the processor "
                       "for the room (room); short by 0 MiB at the start, 624 MiB left at the peak"]


# ------------------------------------------------------------------ what the settings put on the GPU
@pytest.fixture
def page_models(monkeypatch):
    """LaMa and the layout model on the GPU by the pipeline's rules, a screen of 1080 px, PLaMo's need as measured."""
    monkeypatch.setattr(place, "page_models_on_gpu", lambda settings: (True, True))
    monkeypatch.setattr(place, "tall_screen", lambda: False)
    monkeypatch.setattr(place, "_translator_need", lambda s, cache=None: PLAMO_WINDOW)


def test_the_needs_follow_the_settings(tmp_path, monkeypatch, page_models):
    from taslation.ocr import graphs

    monkeypatch.setattr(readers, "missing_readers", lambda models_dir: [])  # (all three readers installed)
    s = _settings(tmp_path)
    g, c = READERS_GRAPHS_MIB, CPT_MIB  # (the readers' CUDA graphs with them, the need's extra; CPT a part of its own)
    assert place.needs(s, cuda=True) == _needs(graphs=g, cpt=c)
    assert place.needs(_settings(tmp_path, ocr_runs_on="cpu"), cuda=True) == _needs(ocr=0)  # (all three on the CPU)
    assert place.needs(_settings(tmp_path, ocr_runs_on="gpu"), cuda=True) == _needs(fixed=(READERS, CPT), graphs=g,
                                                                                    cpt=c)  # (all three fixed)
    assert place.needs(_settings(tmp_path, translator_device="cpu"), cuda=True) == _needs(translator=0, graphs=g, cpt=c)
    assert place.needs(_settings(tmp_path, translator_device="gpu"), cuda=True) == _needs(fixed=(TRANSLATOR,), graphs=g,
                                                                                      cpt=c)
    assert place.needs(s, cuda=False) == _needs(ocr=0, lama=0, layout=0)  # (torch without CUDA: the model alone)
    monkeypatch.setattr(place, "tall_screen", lambda: True)
    assert place.needs(s, cuda=True) == _needs(lama=LAMA_TALL_MIB, graphs=g, cpt=c)
    monkeypatch.setattr(place, "tall_screen", lambda: False)
    monkeypatch.setattr(readers, "missing_readers", lambda models_dir: ["nar"])
    assert place.needs(s, cuda=True) == _needs(ocr=CHARSPOT_MIB, graphs=g)  # (charspot alone: its graphs all of it)
    monkeypatch.setattr(graphs, "ENABLED", False)
    assert place.needs(s, cuda=True) == _needs(ocr=CHARSPOT_MIB)  # (no graphs captured, none counted)
    monkeypatch.setattr(readers, "missing_readers", lambda models_dir: ["manga-ocr-base-CPT"])
    assert place.needs(s, cuda=True) == _needs(ocr=CHARSPOT_MIB)  # (without CPT charspot reads alone too)


def test_a_screen_taller_than_1440_px_or_not_known_counts_lama_s_larger_windows(monkeypatch):
    for height, tall in ((1080, False), (1440, False), (1600, True), (2160, True), (None, True)):
        monkeypatch.setattr(devices, "screen_height_px", lambda height=height: height)
        assert place.tall_screen() is tall


def test_the_screen_s_height_is_read_without_a_window(monkeypatch):
    height = devices.screen_height_px()
    assert height is None or height >= 240  # (whatever this computer's screens are; None off Windows)
    monkeypatch.setattr(devices.sys, "platform", "linux")
    assert devices.screen_height_px() is None


def test_page_models_follow_the_pipeline_s_rules(tmp_path, monkeypatch):
    from taslation.detect import layout
    from taslation.render import artwork

    monkeypatch.setattr(artwork, "installed", lambda models_dir: True)
    monkeypatch.setattr(artwork, "available", lambda models_dir, setting="auto", cuda=None: setting != "off")
    monkeypatch.setattr(layout, "available", lambda models_dir: True)
    assert place.page_models_on_gpu(_settings(tmp_path)) == (True, True)  # (the defaults: both "auto")
    assert place.page_models_on_gpu(_settings(tmp_path, detect_model="off")) == (True, False)
    assert place.page_models_on_gpu(_settings(tmp_path, art_erase="off", detect_model="auto")) == (False, False)
    assert place.page_models_on_gpu(_settings(tmp_path, erase_mode="classic", detect_model="on")) == (False, True)


# ------------------------------------------------------------------ the translation model's need
def test_the_translator_s_need_is_what_its_launch_was_measured_to_add_and_nothing_is_asked(tmp_path, monkeypatch):
    """The need is the figure measured for the engine's launch (`KNOWN_TRANSLATORS` by `server_cache`: q8_0 without
    the window cache in the tests), the same before a start and after it: no engine is asked or started for it."""
    from taslation.translate import models

    monkeypatch.setattr(models, "engine_for", lambda settings: pytest.fail("an engine was made for the need"))
    monkeypatch.setattr(llama_server, "_spawn", lambda *a, **k: pytest.fail("an engine was started for the need"))
    s = _settings(tmp_path)
    assert place.needs(s, cuda=False) == [Need(TRANSLATOR, PLAMO)]  # (the server's cache, q8_0 here)
    assert place.translator_need(s) == PLAMO == 1940
    assert place.translator_need(_settings(tmp_path, target_language="Turkish")) == QWEN == 3130  # (the chat model)
    assert place.needs(_settings(tmp_path, translator_device="gpu"), cuda=False) == [Need(TRANSLATOR, PLAMO, True)]


def test_the_card_s_capacity_comes_from_nvml(monkeypatch):
    monkeypatch.setattr(devices, "nvml_usage_mib", lambda: (6144, 1325))
    assert place.card_total() == 6144 and devices.nvml_memory_mib() == 6144


def test_the_translator_needs_nothing_on_the_processor_or_with_a_gpu_the_engine_could_not_use(tmp_path):
    """``translator_device`` "cpu", or a GPU the engine found it could not use this session
    (`llama_server.gpu_unusable`: every later launch on the processor): the model needs nothing on the card, and the
    judgement counts none."""
    s = _settings(tmp_path)
    assert place._translator_need(_settings(tmp_path, translator_device="cpu")) == 0
    assert place.needs(_settings(tmp_path, translator_device="cpu"), cuda=False) == []
    assert place.translator_need(s) == PLAMO and not place.translator_on_processor()
    llama_server.mark_gpu_unusable("CUDA error: the provided PTX was compiled with an unsupported toolchain")
    assert place.translator_need(s) == 0 and place._translator_need(s, ("f16", True)) == 0
    assert place.needs(s, cuda=False) == [] and TRANSLATOR not in [n.part for n in place.needs(s, cuda=False)]
    assert place.needs(_settings(tmp_path, translator_device="gpu"), cuda=False) == []  # (the GPU asked for: none)
    assert place.translator_on_processor()  # (`translate.models.on_gpu` gives its launches the processor)
    llama_server.forget_gpu_unusable()
    assert place.translator_need(s) == PLAMO and not place.translator_on_processor()


def test_plamo_is_counted_as_measured_for_each_kv_cache_and_window_cache():
    """The figures measured with the engine (q8_0 and the full window: 1,967 MiB) and those kept from Ollama's loads
    until measured again, rounded up to 10 MiB; a KV type not measured counts as the model's largest."""
    table = KNOWN_TRANSLATORS[(PLAMO_NAME, 8192)]
    assert table == {("q8_0", True): 1970, ("q8_0", False): 1940, ("f16", False): 2010, ("f16", True): 2230}
    for cache, mib in table.items():
        assert place.known_translator(PLAMO_NAME, 8192, cache) == mib and mib % 10 == 0, cache
    assert place.known_translator(PLAMO_NAME, 8192, ("q4_0", True)) == 2230  # (a type not measured: the largest)
    assert place.known_translator(PLAMO_NAME, 4096, ("q8_0", False)) is None  # (another context: not measured)
    assert place.known_translator("someones-model:7b", 8192, ("q8_0", True)) is None
    for cache in table:
        assert place.known_translator("qwen3.5:4b", 16384, cache) == 3130  # (no windowed layers: the same)


@pytest.mark.parametrize("cache", list(KNOWN_TRANSLATORS[(PLAMO_NAME, 8192)]))
def test_plamo_needs_what_its_launch_adds_with_the_engine_s_caches(tmp_path, monkeypatch, cache):
    """The window cache counted once, at its real size: the launch's own (`server_cache`)."""
    monkeypatch.setattr(place, "server_cache", lambda settings: cache)
    s = _settings(tmp_path)
    assert place.translator_need(s) == place.known_translator(PLAMO_NAME, 8192, cache)
    assert place._translator_need(s, ("q8_0", False)) == PLAMO  # (a cache given: that one's)


def test_the_server_cache_is_the_engine_s_launch_on_the_gpu(tmp_path, monkeypatch):
    """q8_0 on a GPU of 6 GB or less, f16 above (`llama_server.default_kv_cache`), the full window unless
    ``translator_window_cache`` is "off" - as `llama_server.Launch.make` decides them (the CUDA build's, whatever
    program lies in this checkout)."""
    monkeypatch.setattr("taslation.translate.models.engine_kind", lambda _settings: llama_server.KIND_CUDA)
    for small, kv in ((True, "q8_0"), (False, "f16")):
        monkeypatch.setattr(llama_server, "small_gpu", lambda small=small: small)
        assert REAL_SERVER_CACHE(_settings(tmp_path)) == (kv, True)
        assert REAL_SERVER_CACHE(_settings(tmp_path, translator_window_cache="on")) == (kv, True)
        assert REAL_SERVER_CACHE(_settings(tmp_path, translator_window_cache="off")) == (kv, False)


def test_a_context_not_measured_is_counted_by_the_model_s_file(tmp_path):
    """The chat model at a context of the person's own (``translator_num_ctx``) was not measured: its file's size times
    `UNKNOWN_SHARE`; a model of the person's own is not served (the target language's model is counted)."""
    from taslation.translate.models import QWEN as CHAT

    s = _settings(tmp_path, target_language="Turkish", translator_num_ctx=32768)
    assert place.translator_need(s) == round(CHAT.size_bytes / place.MiB * place.UNKNOWN_SHARE)
    assert place.translator_need(_settings(tmp_path, target_language="Turkish", translator_num_ctx=16384)) == QWEN
    assert place.translator_need(_settings(tmp_path, translator_model="someones-model:7b")) == PLAMO
    for gone in ("_learnt", "known_for_size", "RUNNER_SHARE", "_file_mib"):
        assert not hasattr(place, gone), gone


# ------------------------------------------------------------------ the settings
def test_the_settings_and_their_values(tmp_path):
    assert Settings().ocr_runs_on == "auto" and Settings().gpu_short == "ask"
    for value in place.SETTING_VALUES:
        _settings(tmp_path, ocr_runs_on=value).validate()
    for value in place.SHORT_VALUES:
        _settings(tmp_path, gpu_short=value).validate()
    with pytest.raises(ConfigError):
        _settings(tmp_path, ocr_runs_on="cuda").validate()
    with pytest.raises(ConfigError):
        _settings(tmp_path, gpu_short="gpu").validate()


def test_an_old_file_with_the_old_ocr_device_neither_breaks_nor_forces_the_gpu(tmp_path):
    path = tmp_path / "taslation.toml"
    for old in ("cuda", "auto", "cpu", "gpu"):
        path.write_text(f'ocr_device = "{old}"\n', encoding="utf-8")
        s = Settings.from_toml(path)
        s.validate()
        assert s.ocr_runs_on == "auto" and not s.ignored_keys  # (dropped quietly, as before)


def test_the_example_file_has_the_settings():
    example = Settings.from_toml(Path(__file__).resolve().parent.parent / "taslation.toml.example")
    assert example.ocr_runs_on == "auto" and example.gpu_short == "ask"


# ------------------------------------------------------------------ the session's plan
def test_the_session_s_plan_says_what_may_run_on_the_gpu(tmp_path):
    assert place.session() is None and place.on_gpu(LAMA) and place.on_gpu(LAYOUT)  # (no plan: as the settings say)
    assert not place.translator_on_processor()
    place.settle(judge(_card(EDGE - 896), _needs(), "processor"))  # (short by 896: the readers and LaMa go)
    assert place.session().cpu == (READERS, LAMA)
    assert not place.on_gpu(LAMA) and place.on_gpu(LAYOUT) and not place.translator_on_processor()
    place.settle(judge(_card(512), _needs(), "processor"))
    assert place.translator_on_processor() and not place.on_gpu(LAYOUT)
    place.settle(Plan(why=place.NO_GPU))
    assert place.on_gpu(LAMA) and place.on_gpu(LAYOUT)  # (nothing judged: as the settings say)
    place.reset()
    assert place.session() is None


def test_the_one_net_is_one_way_for_the_rest_of_the_session():
    place.settle(judge(_card(), _needs()))
    place.failed(LAMA, "OutOfMemoryError")
    place.failed(LAMA, "RuntimeError")  # (the first failure is the one said)
    assert not place.on_gpu(LAMA) and place.failure(LAMA) == "OutOfMemoryError" and place.on_gpu(LAYOUT)
    place.settle(judge(_card(), _needs()))  # (a plan never brings a part back)
    assert not place.on_gpu(LAMA)
    place.reset()
    assert place.on_gpu(LAMA) and place.failure(LAMA) == ""


def test_a_command_takes_the_processor_s_way_without_asking_and_keeps_it(tmp_path, monkeypatch):
    """A command or a tool cannot ask: what does not fit goes to the processor, as "Start on the processor"; judged
    once, the first time it is wanted."""
    asked = []
    monkeypatch.setattr(place, "gather", lambda settings=None: asked.append(1) or _card(EDGE - 196))
    monkeypatch.setattr(place, "needs", lambda settings, cuda=None: _needs())
    plan = place.plan_for(_settings(tmp_path))
    assert plan.cpu == (READERS,) and plan.why == place.PROCESSOR and place.session() is plan
    assert place.plan_for(_settings(tmp_path)) is plan and asked == [1]


def test_a_plan_that_cannot_be_judged_is_as_the_settings_say(tmp_path, monkeypatch):
    monkeypatch.setattr(place, "gather", lambda settings=None: 1 / 0)
    assert place.plan_for(_settings(tmp_path)) == Plan(why=place.NO_GPU)


# ------------------------------------------------------------------ where the readers run
def test_the_readers_go_where_the_plan_has_them(tmp_path, monkeypatch):
    s = _settings(tmp_path)
    assert place.readers_placement(_settings(tmp_path, ocr_runs_on="cpu"), cuda=True) == Placement("cpu", place.SET)
    for value in place.SETTING_VALUES:
        assert place.readers_placement(_settings(tmp_path, ocr_runs_on=value), cuda=False).device == "cpu"
    assert place.readers_placement(_settings(tmp_path, ocr_runs_on="gpu"), cuda=True) == Placement("gpu", place.SET)
    place.settle(judge(_card(), _needs()))
    assert place.readers_placement(s, cuda=True) == Placement("gpu", place.ROOM, place.session().left)
    place.settle(judge(_card(EDGE - 196), _needs(), "processor"))
    assert place.readers_placement(s, cuda=True) == Placement("cpu", place.PROCESSOR, place.session().left)
    place.settle(judge(_card(), _needs(ocr=0)))  # (set to "cpu" at the start, "auto" since: not counted)
    assert place.readers_placement(s, cuda=True) == Placement("cpu", place.UNKNOWN)
    place.settle(Plan(why=place.NO_GPU))  # (CUDA, but no figures of the card: as before, the CPU)
    assert place.readers_placement(s, cuda=True) == Placement("cpu", place.UNKNOWN)
    place.failed(READERS, "CudaError")
    assert place.readers_placement(_settings(tmp_path, ocr_runs_on="gpu"), cuda=True) == Placement(
        "cpu", place.FAILED, error="CudaError")


def test_cpt_goes_where_the_plan_has_it_by_the_readers_setting_and_its_own_failure(tmp_path):
    """``ocr_runs_on`` decides for CPT as for the other two ("cpu" all three on the CPU, "gpu" all three fixed on the
    GPU); "auto" by the plan, which may leave CPT alone on the processor (unasked); its own failure is its own."""
    s = _settings(tmp_path)
    assert place.cpt_placement(_settings(tmp_path, ocr_runs_on="cpu"), cuda=True) == Placement("cpu", place.SET)
    assert place.cpt_placement(_settings(tmp_path, ocr_runs_on="gpu"), cuda=True) == Placement("gpu", place.SET)
    assert place.cpt_placement(_settings(tmp_path, ocr_runs_on="gpu"), cuda=False) == Placement("cpu", place.NO_CUDA)
    with_cpt = _needs(graphs=READERS_GRAPHS_MIB, cpt=CPT_MIB)
    place.settle(judge(_card(), with_cpt))
    assert place.cpt_placement(s, cuda=True) == Placement("gpu", place.ROOM, 1874)  # (the 6 GB card: all of it)
    place.settle(judge(_card(EDGE + 404), with_cpt))  # (a card of 4424 MiB: CPT on the processor, the graphs kept)
    assert place.cpt_placement(s, cuda=True) == Placement("cpu", place.PROCESSOR, 624)
    assert place.readers_placement(s, cuda=True) == Placement("gpu", place.ROOM, 624)
    place.settle(judge(_card(), _needs()))  # (not counted: CPT not installed at the start, or set by hand)
    assert place.cpt_placement(s, cuda=True) == Placement("cpu", place.UNKNOWN)
    place.settle(Plan(why=place.NO_GPU))
    assert place.cpt_placement(s, cuda=True) == Placement("cpu", place.UNKNOWN)
    place.settle(judge(_card(), with_cpt))
    place.failed(CPT, "CudaError")
    assert place.cpt_placement(_settings(tmp_path, ocr_runs_on="gpu"), cuda=True) == Placement(
        "cpu", place.FAILED, error="CudaError")
    assert place.readers_placement(s, cuda=True).device == "gpu" and place.failure(READERS) == ""


def test_the_suite_never_measures_this_machine(tmp_path):
    assert place.readers_placement(_settings(tmp_path), cuda=True) == Placement("cpu", place.UNKNOWN)
    assert place.session().why == place.NO_GPU


# ------------------------------------------------------------------ a reader's networks on a device
class FakeModels(DeviceModels):
    """A reader with networks that are names: "net@cpu", and a copy "net@<device>" that fails while *broken*."""

    def __init__(self, name="fake"):
        super().__init__()
        self.name = name
        self._cpu_models = ("net@cpu",)
        self.broken = False
        self.copy_fails = False
        self.error: type[RuntimeError] = MemoryError_  # what a broken GPU raises
        self.reads: list[str] = []

    def _copy_to(self, device):
        if self.copy_fails:
            raise RuntimeError("CUDA out of memory")
        return (f"net@{device}",)

    def read(self, value="x"):
        def on(device, models):
            self.reads.append(models[0])
            if device != "cpu" and self.broken:
                raise self.error("CUDA out of memory. Tried to allocate" if self.error is MemoryError_
                                 else "CUDA error: an illegal memory access was encountered")
            return f"{value} read with {models[0]}"

        return self.run(on)


class MemoryError_(RuntimeError):  # (torch.cuda.OutOfMemoryError is a RuntimeError)
    pass


class CudaError_(RuntimeError):  # (a CUDA error is a RuntimeError too)
    pass


@pytest.fixture
def given_back(monkeypatch):
    calls = []
    monkeypatch.setattr(place, "give_back", lambda: calls.append(1))
    return calls


def test_a_reader_reads_on_the_copy_in_force(given_back):
    m = FakeModels()
    assert m.device == "cpu" and m.read() == "x read with net@cpu"
    assert m.to("cuda") and m.device == "cuda" and m.read() == "x read with net@cuda"
    assert m.to("cpu") and m.device == "cpu" and m.read() == "x read with net@cpu" and given_back == [1]


@pytest.mark.parametrize("error", [MemoryError_, CudaError_])
def test_a_failure_on_the_gpu_reads_that_crop_on_the_cpu_and_stays_there_for_the_session(given_back, error):
    told = []
    m = FakeModels("nar")
    m.on_gpu_failure = lambda reader, why: told.append((reader, why))
    m.to("cuda")
    m.broken, m.error = True, error
    assert m.read("crop") == "crop read with net@cpu"  # the page is never failed
    assert m.reads == ["net@cuda", "net@cpu"] and m.device == "cpu"
    assert m.gpu_failed == error.__name__ and told == [("nar", error.__name__)]
    m.broken = False
    assert not m.to("cuda") and m.device == "cpu"  # (never again this session)


def test_only_the_memory_running_out_is_out_of_memory():
    class OutOfMemoryError(RuntimeError):  # (torch.cuda's, by its name)
        pass

    assert place.out_of_memory(OutOfMemoryError("Tried to allocate 20.00 MiB"))
    assert place.out_of_memory(RuntimeError("CUDA out of memory. Tried to allocate 2.00 GiB"))
    assert place.out_of_memory(RuntimeError("CUDA error: CUBLAS_STATUS_ALLOC_FAILED when calling `cublasCreate(handle)`"))
    assert not place.out_of_memory(RuntimeError("CUDA error: an illegal memory access was encountered"))


def _short_start() -> Plan:
    """The session's plan of a start short of room that went on all the same (a setting forced the readers onto the
    GPU): left at the peak under the margin."""
    return place.settle(judge(_card(EDGE - 196), _needs(fixed=(READERS,))))


def test_where_the_start_was_short_while_the_translator_computes_they_read_on_the_cpu_and_keep_the_gpu_s_copy(
        given_back):
    plan = _short_start()
    assert plan.why == place.SHORT and plan.left < MARGIN_MIB and not place.plain_beside_requests()
    m = FakeModels()
    m.to("cuda")
    with place.translating():
        with place.translating():  # (two requests at once)
            assert m.read() == "x read with net@cpu"
        assert m.read() == "x read with net@cpu" and m.device == "cuda"
    assert m.read() == "x read with net@cuda" and not given_back and place._translating == 0
    with pytest.raises(ValueError):
        with place.translating():
            raise ValueError("a request that failed")
    assert place._translating == 0 and m.read() == "x read with net@cuda"


def test_a_copy_without_graphs_reads_on_the_gpu_through_a_request_wherever_the_plan_has_room(given_back):
    """The plain pass on the GPU beside the translator's requests read a made-up unit of 44 crops in 3.2 s against
    21.0 on the processor (2026-11-28): it needs no memory beyond the copy's own, counted in the readers' need, so it
    stays on the GPU wherever the start's plan has room for what it put there - its graphs left off for the room or
    not -, and without a plan; only a start short of room that went on all the same (forced, or nothing could go)
    reads on the processor meanwhile, and so does every copy without graphs with the tool's switch off."""
    m = FakeModels()
    m.to("cuda")
    assert place.session() is None and place.plain_beside_requests()  # (no plan: a tool's readers, a test)
    with place.translating():
        assert m.read() == "x read with net@cuda"
    # (the graphs left off for the room)
    bare = place.settle(judge(_card(EDGE + 269), _needs(graphs=READERS_GRAPHS_MIB)))
    assert bare.why == place.ROOM and not bare.graphs and place.plain_beside_requests()
    with place.translating():
        assert m.read() == "x read with net@cuda" and m.device == "cuda"
    moved = place.settle(judge(_card(EDGE - 1), _needs(fixed=(READERS,)), "processor"))  # (LaMa sent there: room again)
    assert moved.why == place.PROCESSOR and moved.left >= MARGIN_MIB and place.plain_beside_requests()
    still = place.settle(judge(_card(768), _needs(fixed=(READERS,)), "processor"))  # (all that could go went: short)
    assert still.why == place.PROCESSOR and still.left < MARGIN_MIB and not place.plain_beside_requests()
    with place.translating():
        assert m.read() == "x read with net@cpu" and m.device == "cuda"
    place.settle(Plan(why=place.NO_GPU))  # (nothing judged)
    assert place.plain_beside_requests()
    place.settle(bare)
    try:
        place.PLAIN_BESIDE = False  # (the tool's switch: the rule before)
        assert not place.plain_beside_requests()
        with place.translating():
            assert m.read() == "x read with net@cpu"
    finally:
        place.PLAIN_BESIDE = True
    assert m.reads == ["net@cuda", "net@cuda", "net@cpu", "net@cpu"] and not given_back


def test_a_failure_on_the_gpu_through_a_request_reads_that_crop_on_the_cpu_and_stays_there(given_back):
    """What the person sees when the GPU fails under a plain pass beside a request (out of memory, a CUDA error):
    the crop read again on the CPU at once, the same reading, the page going on; the readers on the CPU for the rest
    of the session, said to the readers' owner (the System page)."""
    told = []
    m = FakeModels("charspot")
    m.on_gpu_failure = lambda reader, why: told.append((reader, why))
    m.to("cuda")
    m.broken = True
    with place.translating():
        assert m.read("crop") == "crop read with net@cpu"
    assert m.reads == ["net@cuda", "net@cpu"] and m.device == "cpu" and told == [("charspot", "MemoryError_")]
    m.broken = False
    assert m.read() == "x read with net@cpu" and not m.to("cuda")


class GraphedModels(FakeModels):
    """A fake reader whose GPU copy holds its CUDA graphs (one kept), as charspot's and nar's do."""

    def _copy_to(self, device):
        from taslation.ocr import graphs

        self.graphs = graphs.Graphs(self.name, None)
        self.graphs._graphs["pass"] = ("graph", (), (), lambda: ())
        return (f"net@{device}", self.graphs)


def test_a_copy_with_its_cuda_graphs_reads_on_the_gpu_while_the_translator_computes_even_where_the_start_was_short(
        given_back, tmp_path):
    """A graph's replay is one launch, which takes its turn on the GPU beside the translator's work: the copy with
    graphs stays on the GPU through a request, also where the start was short; there one whose graphs were dropped (a
    replay failed) or were never captured reads on the CPU meanwhile, as before - and on the GPU where the plan has
    room. The analysis log counts each read by device, those begun while a request was under way apart (on the GPU
    through it, on the CPU for it)."""
    from taslation import analysis

    _short_start()
    m = GraphedModels("charspot")
    m.to("cuda")
    assert place.graphed(m._gpu[1]) and not place.graphed(("net@cuda", None))
    analysis.start(tmp_path, "on")
    try:
        page = analysis.begin(None, None)
        with analysis.unit_span(1, beside=True):
            with place.translating():
                assert m.read() == "x read with net@cuda"
                m.graphs.drop()  # (a replay failed: the plain pass from now on)
                assert not place.graphed(m._gpu[1]) and m.read() == "x read with net@cpu"
            assert m.read() == "x read with net@cuda"
            place.settle(judge(_card(), _needs()))  # (a plan with room)
            with place.translating():
                assert m.read() == "x read with net@cuda"
        (unit,) = analysis.end(page, None)["read_units"]
        counted = unit["readers"]["charspot"]
        assert (counted["gpu"], counted["cpu"], counted["cpu_translating"], counted["gpu_translating"]) == (3, 1, 1, 2)
    finally:
        analysis.stop()
    _short_start()
    plain = FakeModels("nar")
    plain.to("cuda")
    with place.translating():
        assert plain.read() == "x read with net@cpu"  # (no graphs, the start short: on the CPU while it computes)


def test_a_copy_that_cannot_be_made_leaves_it_on_the_cpu_for_the_session(given_back):
    told = []
    m = FakeModels()
    m.on_gpu_failure = lambda reader, why: told.append(why)
    m.copy_fails = True
    assert not m.to("cuda") and m.device == "cpu" and m.gpu_failed == "RuntimeError" and told == ["RuntimeError"]


def test_a_copy_dropped_during_a_read_gives_its_memory_back_once_the_read_is_done(given_back):
    m = FakeModels()
    m.to("cuda")
    inside, go = threading.Event(), threading.Event()

    def slow(device, models):
        inside.set()
        go.wait(5)
        return models[0]

    out = []
    reader = threading.Thread(target=lambda: out.append(m.run(slow)))
    reader.start()
    inside.wait(5)
    m.to("cpu")
    assert m.device == "cpu" and given_back == []  # (the read still holds the copy)
    go.set()
    reader.join(5)
    assert out == ["net@cuda"] and given_back == [1]


def test_a_cpu_error_is_not_retried(given_back):
    m = FakeModels()

    def wrong(device, models):
        raise RuntimeError("a shape that does not fit")

    with pytest.raises(RuntimeError):
        m.run(wrong)
    assert not m.gpu_failed


def test_reads_that_are_slow_on_the_gpu_never_move_anything(given_back):
    """No look at the reads' times: a crawl on a card filled past its size took 1.5-1.9 times the CPU's, below any
    factor a wait behind this process's own page models does not reach."""
    m = FakeModels()
    m.to("cuda")

    def slow(device, models):
        time.sleep(0.002)
        return models[0]

    assert all(m.run(slow) == "net@cuda" for _ in range(20)) and m.device == "cuda" and not m.gpu_failed
    for gone in ("LOOK_S", "SLOW_READS", "RETURN_MIB", "STEP_MIB", "loading", "busy", "partly_loaded", "decide",
                 "keeps_through_loads", "full_window_placements"):
        assert not hasattr(place, gone), gone


# ------------------------------------------------------------------ the readers
class FakeEngine(FakeModels):
    def __init__(self, model_dir, threads=0):
        super().__init__(Path(model_dir).name)

    def read_chars(self, image):
        return readers.CharspotReading(self.read(), score=1.0)


@pytest.fixture
def fake_readers(monkeypatch, given_back):
    """`Readers` over stand-in engines (all three installed) and stand-in placements that record what they were
    asked: charspot's and nar's (*answer*), CPT's (*cpt*: on the processor, as the owner's card has it at idle)."""
    from taslation.ocr import cpt, nar

    monkeypatch.setattr(readers, "CharspotEngine", FakeEngine)
    monkeypatch.setattr(readers, "missing_readers", lambda models_dir: [])
    monkeypatch.setattr(nar, "NarEngine", FakeEngine)
    monkeypatch.setattr(cpt, "CptEngine", FakeEngine)
    rule = SimpleNamespace(answer=Placement("gpu", place.ROOM, 1500), asked=[],
                           cpt=Placement("cpu", place.PROCESSOR, 1500), cpt_asked=[])

    def placed(settings, cuda=None):
        rule.asked.append(settings.ocr_runs_on)
        return rule.answer

    def cpt_placed(settings, cuda=None):
        rule.cpt_asked.append(settings.ocr_runs_on)
        return rule.cpt

    monkeypatch.setattr(place, "readers_placement", placed)
    monkeypatch.setattr(place, "cpt_placement", cpt_placed)
    return rule


def test_the_readers_are_placed_where_they_load(tmp_path, fake_readers):
    ocr = readers.Readers(tmp_path, 0, settings=_settings(tmp_path))
    assert fake_readers.asked == ["auto"] and ocr.placement == Placement("gpu", place.ROOM, 1500)
    assert ocr.charspot.device == "cuda" and ocr._nar.device == "cuda" and ocr._cpt.device == "cpu"  # (CPT: the plan)
    assert fake_readers.cpt_asked == ["auto"] and ocr.cpt_placement == Placement("cpu", place.PROCESSOR, 1500)
    assert ocr.gpu_mib() == OCR + READERS_GRAPHS_MIB


def test_cpt_goes_to_the_gpu_on_its_own_where_the_plan_has_it(tmp_path, fake_readers, caplog):
    fake_readers.cpt = Placement("gpu", place.ROOM, 714)
    with caplog.at_level("INFO", logger="taslation.ocr.readers"):
        ocr = readers.Readers(tmp_path, 0, settings=_settings(tmp_path))
    assert ocr._cpt.device == "cuda" and ocr.cpt_placement == Placement("gpu", place.ROOM, 714)
    assert "the OCR reader CPT runs on the GPU (room, 714 MiB left at the peak)" in caplog.messages
    assert ocr._cpt_read("x") == "x read with net@cuda" and ocr.gpu_mib() == OCR + READERS_GRAPHS_MIB
    ocr.read_chars(None)
    assert ocr._cpt.device == "cuda" and len(fake_readers.cpt_asked) == 1  # (placed once: nothing moves it)


def test_a_failure_of_cpt_on_the_gpu_puts_it_alone_on_the_cpu_for_the_session(tmp_path, fake_readers):
    """CPT's failure reads that crop again on the CPU and leaves CPT there for the session, charspot and nar where
    they are; a failure of theirs leaves CPT where it is. Each net is said apart (`place.failure`)."""
    fake_readers.cpt = Placement("gpu", place.ROOM, 714)
    ocr = readers.Readers(tmp_path, 0, settings=_settings(tmp_path))
    ocr._cpt.broken = True
    assert ocr._cpt_read("x") == "x read with net@cpu"
    assert ocr.cpt_placement == Placement("cpu", place.FAILED, error="MemoryError_") and ocr._cpt.device == "cpu"
    assert place.failure(CPT) == "MemoryError_" and place.failure(READERS) == ""
    assert ocr.charspot.device == "cuda" and ocr._nar.device == "cuda" and ocr.placement.why == place.ROOM
    ocr._cpt.broken = False
    ocr.read_chars(None)
    assert len(fake_readers.cpt_asked) == 1 and ocr._cpt.device == "cpu"  # (never placed again this session)
    place.reset()
    fake_readers.cpt = Placement("gpu", place.ROOM, 714)
    again = readers.Readers(tmp_path, 0, settings=_settings(tmp_path))
    again._nar.broken = True
    assert again._nar.read("y") == "y read with net@cpu" and again.placement.why == place.FAILED
    assert again._cpt.device == "cuda" and again.cpt_placement.why == place.ROOM and place.failure(CPT) == ""


def test_readers_without_settings_stay_on_the_cpu_and_ask_nothing(tmp_path, fake_readers):
    ocr = readers.Readers(tmp_path, 0)
    ocr.read_chars(None)
    assert not fake_readers.asked and ocr.charspot.device == "cpu" and ocr.placement.why == place.NOT_ASKED


def test_readers_loaded_first_are_placed_once_they_are_given_the_settings(tmp_path, fake_readers):
    ocr = readers.Readers(tmp_path, 0)
    assert readers.place_with(ocr, _settings(tmp_path)) is ocr
    assert fake_readers.asked == ["auto"] and ocr.charspot.device == "cuda" and ocr._nar.device == "cuda"
    stand_in = SimpleNamespace(missing=[])
    assert readers.place_with(stand_in, _settings(tmp_path)) is stand_in and len(fake_readers.asked) == 1


def test_the_command_line_s_readers_are_placed_with_its_settings(tmp_path, fake_readers):
    from taslation import cli

    ocr = cli.build_ocr(_settings(tmp_path, ocr_runs_on="gpu"))
    assert fake_readers.asked == ["gpu"] and ocr.settings.ocr_runs_on == "gpu"


def test_nothing_moves_them_while_reading(tmp_path, fake_readers):
    ocr = readers.Readers(tmp_path, 0, settings=_settings(tmp_path))
    fake_readers.answer = Placement("cpu", place.PROCESSOR, 0)  # (were it asked again, it would move them)
    for _ in range(5):
        ocr.read_chars(None)
        ocr.settle(None, readers.CharspotReading("x", score=1.0))
    assert fake_readers.asked == ["auto"] and ocr.charspot.device == "cuda"


def test_a_setting_that_fixes_their_place_takes_them_there_from_the_next_read(tmp_path, fake_readers):
    from taslation.ui import app as app_mod

    s = _settings(tmp_path)
    ocr = readers.Readers(tmp_path, 0, settings=s)
    app_mod.App._settings_saved(SimpleNamespace(settings=s), {"ocr_runs_on": "cpu"})  # (Tools > System... > Save)
    fake_readers.answer = Placement("cpu", place.SET)
    ocr.read_chars(None)
    assert fake_readers.asked[-1] == "cpu" and ocr.charspot.device == "cpu" and ocr._nar.device == "cpu"
    s.target_language = "Turkish"  # (another language, another model: judged at the next start, nothing moves)
    ocr.read(None)
    assert len(fake_readers.asked) == 2


@pytest.mark.parametrize("error", [MemoryError_, CudaError_])
def test_a_failure_of_one_reader_puts_both_on_the_cpu_for_the_session(tmp_path, fake_readers, error):
    ocr = readers.Readers(tmp_path, 0, settings=_settings(tmp_path))
    ocr._nar.broken, ocr._nar.error = True, error
    assert ocr._nar.read("y") == "y read with net@cpu"  # that crop read on the CPU
    assert ocr.placement == Placement("cpu", place.FAILED, error=error.__name__)
    assert ocr.charspot.device == "cpu" and ocr._nar.device == "cpu" and place.failure(READERS) == error.__name__
    ocr.settings.ocr_runs_on = "gpu"
    ocr.read_chars(None)
    assert len(fake_readers.asked) == 1 and ocr.charspot.device == "cpu"  # never placed again this session


@pytest.fixture
def engine(monkeypatch):
    """A fake llama-server and the stand-in engine over it (tests/fake_engine.py): nothing is started; what it saw."""
    from fake_engine import FakeEngine
    from fake_llama_server import FakeLlamaServer

    monkeypatch.setattr(llama_server, "small_gpu", lambda: True)  # (no look at this computer's card)
    with FakeLlamaServer() as fake:
        yield FakeEngine(fake)


def _translator(tmp_path, engine, model: str):
    from taslation.translate.models import make_translator

    return make_translator(_settings(tmp_path, translator_device="gpu"), model, engine=engine)


def test_a_start_of_the_translation_model_lets_nothing_go(tmp_path, fake_readers, engine):
    """The model was counted whole beside the rest at the start, and the engine starts it whole there: nothing is let
    go before a start, nothing decided after it."""
    from taslation.pipeline import Pipeline

    ocr = readers.Readers(tmp_path, 0, settings=_settings(tmp_path))
    tr = _translator(tmp_path, engine, "qwen3.5:4b")
    p = Pipeline(_settings(tmp_path, cache_enabled=False, art_erase="off", detect_model="off"), ocr=ocr, translator=tr)
    assert p.translator is tr and not hasattr(tr, "before_load")
    tr.ensure_loaded()
    assert engine.starts == 1 and engine.launches[0].gpu
    assert ocr.charspot.device == "cuda" and ocr._nar.device == "cuda" and fake_readers.asked == ["auto"]


def test_a_streamed_request_is_a_request_to_its_end(tmp_path, engine):
    engine.fake.between = 0.02
    tr = _translator(tmp_path, engine, "qwen3.5:4b")
    seen = []
    tr.translate_page(["はい", "いいえ", "そう"], on_item=lambda i, text: seen.append(place._translating),
                      cancel=threading.Event())
    assert seen == [1, 1, 1] and place._translating == 0


def test_plamo_s_lines_are_requests_and_its_warm_up_none(tmp_path, engine):
    """Counted as the server computes them (`place.translating`): each of PLaMo's requests, in one piece or streamed;
    its warm-up starts the engine and sends nothing."""
    tr = _translator(tmp_path, engine, PLAMO_NAME)
    seen = []
    engine.fake.answer = lambda path, body: seen.append((path, place._translating)) or "EN"
    tr.warm_up()
    assert engine.starts == 1 and seen == []
    assert tr._generate("a prompt", 16) == "EN"
    assert tr._generate("a prompt", 16, cancel=threading.Event()) == "EN"
    assert seen == [("/completion", 1), ("/completion", 1)] and place._translating == 0


# ------------------------------------------------------------------ where it is said
def test_where_the_ocr_runs_is_the_settings_file_s_alone(hidden_root, tmp_path, monkeypatch):
    """``ocr_runs_on`` left the System page: a file that sets it loads, the readers go where it says, the OCR's row
    says so, and the dialog neither shows nor writes it."""
    from taslation.ui.dialogs import settings as dlg

    monkeypatch.setattr(dlg, "place_window", lambda win, parent=None: None)
    path = tmp_path / "taslation.toml"
    path.write_text('ocr_runs_on = "cpu"\n', encoding="utf-8")
    in_force = Settings.from_toml(path).with_overrides(state_dir=tmp_path / "state", models_dir=tmp_path / "models")
    assert in_force.ocr_runs_on == "cpu" and in_force.ignored_keys == ()
    assert set(place.SETTING_VALUES) == {"auto", "cpu", "gpu"}
    d = dlg.SettingsDialog(hidden_root, in_force)
    assert "ocr_runs_on" not in d.values() and not hasattr(d.system, "ocr_runs_on")
    row = _ocr_row(in_force)
    assert row.device == "cpu" and row.note == "As set in ocr_runs_on"


def test_the_system_page_shows_and_saves_what_a_short_start_does(hidden_root, tmp_path, monkeypatch):
    from taslation.ui.dialogs import settings as dlg

    monkeypatch.setattr(dlg, "place_window", lambda win, parent=None: None)
    in_force = Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models",
                        config_path=tmp_path / "taslation.toml")
    got = []
    d = dlg.SettingsDialog(hidden_root, in_force, on_saved=got.append)
    assert d.system.gpu_short.get() is False and d.values()["gpu_short"] == "ask"
    d.system.gpu_short.set(True)
    assert d.save() is True and got == [{"gpu_short": "processor"}]
    assert Settings.from_toml(in_force.config_path).gpu_short == "processor"
    d.destroy()
    in_force.gpu_short = "processor"
    d = dlg.SettingsDialog(hidden_root, in_force, on_saved=got.append)
    assert d.system.gpu_short.get() is True
    d.system.gpu_short.set(False)
    assert d.save() is True and got[-1] == {"gpu_short": "ask"}


def _ocr_row(settings, ocr=None, cuda=True):
    return stage_devices(settings, SimpleNamespace(model="m", _loaded=lambda model: None), cuda=cuda, gpu=GPU,
                         ocr=ocr)[1]


READER_NAMES = ("manga-ocr-charspot-small", "manga-ocr-nar-small", "manga-ocr-base-CPT")


def test_the_system_page_says_where_the_readers_are_and_why(tmp_path):
    """Each reader by its name, with where it reads when any of them is on the GPU (CPT by its own placement: a
    stand-in without one has it on the CPU); the note says why they are where they are - charspot's and nar's why,
    else CPT's -, nothing where the GPU had room for all three."""
    s = _settings(tmp_path)

    def row(*a, missing=(), cpt=None, **k):
        ocr = SimpleNamespace(placement=Placement(*a, **k), settings=s, missing=list(missing))
        if cpt is not None:
            ocr.cpt_placement = cpt
        return _ocr_row(s, ocr)

    on = row("gpu", place.ROOM, 1500)
    assert on.where() == f"GPU ({GPU})" and on.note == ""
    assert on.models == ("manga-ocr-charspot-small (GPU)", "manga-ocr-nar-small (GPU)", "manga-ocr-base-CPT (Processor)")
    every = row("gpu", place.ROOM, 714, cpt=Placement("gpu", place.ROOM, 714))
    assert every.where() == f"GPU ({GPU})" and every.note == ""
    assert every.models == tuple(f"{n} (GPU)" for n in READER_NAMES)
    unasked = row("gpu", place.ROOM, 624, cpt=Placement("cpu", place.PROCESSOR, 624))  # (a card of 4.4 GB)
    assert unasked.where() == f"GPU ({GPU})"
    assert unasked.note == "The GPU's memory is too small for all of TASlation's parts"
    assert unasked.models[2] == "manga-ocr-base-CPT (Processor)"
    cpt_failed = row("gpu", place.ROOM, 714, cpt=Placement("cpu", place.FAILED, error="CudaError"))
    assert cpt_failed.note == "On the processor since the GPU failed (CudaError)" and cpt_failed.models[0].endswith("(GPU)")
    others_failed = row("cpu", place.FAILED, error="CudaError", cpt=Placement("gpu", place.ROOM, 714))
    assert others_failed.where() == f"GPU ({GPU})" and others_failed.note == "On the processor since the GPU failed (CudaError)"
    assert others_failed.models == ("manga-ocr-charspot-small (Processor)", "manga-ocr-nar-small (Processor)",
                                    "manga-ocr-base-CPT (GPU)")
    assert row("cpu", place.SET, cpt=Placement("cpu", place.SET)).note == "As set in ocr_runs_on"
    alone = row("gpu", place.ROOM, 1500, missing=["manga-ocr-nar-small"])  # (an install from before the three)
    assert alone.models == ("manga-ocr-charspot-small (GPU)",)
    failed = row("cpu", place.FAILED, error="CudaError")
    assert failed.where() == "Processor" and failed.models == READER_NAMES
    assert failed.note == "On the processor since the GPU failed (CudaError)"
    short = row("cpu", place.PROCESSOR, 300)
    assert short.where() == "Processor" and short.note == "The GPU's memory is too small for all of TASlation's parts"
    assert row("cpu", place.UNKNOWN).note == "The room on the GPU is not known"
    assert row("cpu", place.NO_CUDA).note == "" and row("cpu", place.NO_CUDA).models == READER_NAMES
    earlier = SimpleNamespace(placement=Placement("gpu", place.ROOM, 714), settings=s, missing=[],
                              cpt_placement=Placement("gpu", place.ROOM, 714), third="manga-ocr-base-CPT-flex")
    assert _ocr_row(s, earlier).models == ("manga-ocr-charspot-small (GPU)", "manga-ocr-nar-small (GPU)",
                                           "manga-ocr-base-CPT-flex (GPU)")  # (the third reader the readers loaded)


def test_without_loaded_readers_the_third_reader_is_the_one_the_models_folder_holds(tmp_path):
    from taslation.config import OCR_CHARSPOT, OCR_CPT, OCR_CPT_FLEX, OCR_NAR

    s = _settings(tmp_path)
    for model in (OCR_CHARSPOT, OCR_NAR, OCR_CPT_FLEX):
        (tmp_path / "models" / model.dirname).mkdir(parents=True)
        for name in model.required:
            (tmp_path / "models" / model.dirname / name).write_text("{}")
    assert devices.ocr_readers(None, s) == (OCR_CHARSPOT.dirname, OCR_NAR.dirname, OCR_CPT_FLEX.dirname)
    (tmp_path / "models" / OCR_CPT.dirname).mkdir()
    for name in OCR_CPT.required:
        (tmp_path / "models" / OCR_CPT.dirname / name).write_text("{}")
    assert devices.ocr_readers(None, s) == (OCR_CHARSPOT.dirname, OCR_NAR.dirname, OCR_CPT.dirname)
    assert devices.ocr_readers(SimpleNamespace(missing=["manga-ocr-nar-small"]), s) == (OCR_CHARSPOT.dirname,)


def test_without_loaded_readers_the_plan_is_asked_now(tmp_path, monkeypatch):
    s = _settings(tmp_path)
    no_gpu = _ocr_row(s, cuda=False)  # no GPU: as ever (charspot alone in an empty models folder)
    assert no_gpu.models == ("manga-ocr-charspot-small",) and no_gpu.note == ""
    assert _ocr_row(_settings(tmp_path, ocr_runs_on="cpu")).note == "As set in ocr_runs_on"
    assert place.session().why == place.NO_GPU  # (made by the row above: the suite's facts are none)
    place.reset()
    monkeypatch.setattr(place, "gather", lambda settings=None: _card())
    monkeypatch.setattr(place, "needs", lambda settings, cuda=None: _needs())
    row = _ocr_row(s)
    assert row.device == "gpu" and row.gpu == GPU
    old = SimpleNamespace(settings=None)  # (readers loaded without settings, as a caller of before)
    assert _ocr_row(s, old).where() == "Processor" and _ocr_row(s, old).note == ""


def test_the_page_models_rows_follow_the_plan(tmp_path, monkeypatch):
    from taslation.detect import layout
    from taslation.render import artwork

    monkeypatch.setattr(artwork, "available", lambda models_dir, setting="auto", cuda=None: True)
    monkeypatch.setattr(layout, "available", lambda models_dir: True)
    s = _settings(tmp_path)
    place.settle(judge(_card(), _needs()))
    rows = stage_devices(s, SimpleNamespace(model="m", _loaded=lambda model: None), cuda=True, gpu=GPU)
    assert rows[0].device == "gpu" and rows[3].device == "gpu"
    place.settle(judge(_card(EDGE - 896), _needs(), "processor"))  # (the readers and LaMa to the processor)
    rows = stage_devices(s, SimpleNamespace(model="m", _loaded=lambda model: None), cuda=True, gpu=GPU)
    assert rows[0].device == "gpu" and rows[3].device == "cpu"
    place.failed(LAYOUT, "OutOfMemoryError")
    rows = stage_devices(s, SimpleNamespace(model="m", _loaded=lambda model: None), cuda=True, gpu=GPU)
    assert rows[0].device == "cpu"


def test_the_note_under_the_list_says_what_the_start_found_short_and_what_failed(tmp_path):
    from taslation.i18n import set_language

    assert devices.plan_text() == ""  # (no plan)
    place.settle(judge(_card(), _needs()))
    assert devices.plan_text() == ""  # (enough, nothing failed)
    place.settle(judge(_card(EDGE - 896), _needs(), "processor"))  # (short by 896 MiB: the readers and LaMa go)
    assert devices.plan_text() == devices.PLAN_SHORT.format(
        mb=900, parts="the OCR readers, the erase model on the art (LaMa)")
    place.settle(judge(_card(EDGE - 196), _needs(fixed=(TRANSLATOR, READERS, LAMA, LAYOUT))))
    assert devices.plan_text() == devices.PLAN_FIXED.format(mb=200)
    place.failed(LAYOUT, "OutOfMemoryError")
    assert devices.plan_text().splitlines()[-1] == devices.PLAN_FAILED.format(parts="the layout model")
    place.failed(CPT, "CudaError")
    assert devices.plan_text().splitlines()[-1] == devices.PLAN_FAILED.format(
        parts="manga-ocr-base-CPT, the layout model")
    place.settle(judge(_card(EDGE - 896), _needs(cpt=CPT_MIB), "processor"))  # (CPT unasked, then the readers and LaMa)
    assert place.session().cpu == (CPT, READERS, LAMA) and devices.plan_text().splitlines()[0] == (
        devices.PLAN_SHORT.format(mb=900, parts="the OCR readers, the erase model on the art (LaMa)"))
    place.reset()
    place.settle(judge(_card(4524), _needs(cpt=CPT_MIB, graphs=READERS_GRAPHS_MIB)))  # (CPT alone, unasked)
    assert devices.plan_text() == ""  # (nothing asked, nothing short: CPT's row says where it is)
    place.settle(judge(_card(EDGE - 196), _needs(cpt=CPT_MIB, fixed=(TRANSLATOR,))))  # (CPT unasked, short anyway)
    assert place.session().cpu == (CPT,) and devices.plan_text() == devices.PLAN_FIXED.format(mb=200)
    place.reset()
    place.settle(judge(_card(EDGE - 196), _needs(fixed=(TRANSLATOR, READERS, LAMA, LAYOUT))))
    place.failed(LAYOUT, "OutOfMemoryError")
    lines = devices.lines(_settings(tmp_path), translator=SimpleNamespace(model="m", _loaded=lambda model: None),
                          cuda=False, gpu="")  # (`taslation doctor`)
    assert lines[-2].strip() == devices.PLAN_FAILED.format(parts="the layout model")
    set_language("ja")
    try:
        assert "200 MB" in devices.plan_text() and "VRAM" in devices.plan_text()
    finally:
        set_language("en")
    assert devices.short_mb(1) == 10 and devices.short_mb(296) == 300 and devices.short_mb(300) == 300


def test_the_start_s_dialog_is_refused_in_a_test_that_does_not_ask_for_it():
    """(conftest's `no_gpu_dialog_unless_asked`: the window tests never meet it - their facts are none, as without an
    NVIDIA GPU - and one that would is refused; tests/test_gpu_short_dialog.py asks for it)"""
    from taslation.ui.dialogs import gpu_short

    assert gpu_short.GpuShortDialog.__init__.__name__ == "refused"


def test_the_new_lines_are_in_every_language():
    from taslation.i18n import FEATURE_LANGUAGES
    from taslation.locales.features import gpu_start, ocr_on_gpu
    from taslation.ui.dialogs import gpu_short, system_page
    from taslation.ui import status_slot

    assert sorted(ocr_on_gpu.TEXTS) == sorted(devices.OCR_NOTES.values())
    for key in devices.OCR_NOTES.values():
        assert sorted(ocr_on_gpu.TEXTS[key]) == sorted(FEATURE_LANGUAGES), key
    keys = (gpu_short.TEXT, gpu_short.ON_PROCESSOR, gpu_short.PROCESSOR, gpu_short.QUIT, gpu_short.REMEMBER,
            *devices.PART_NAMES.values(), ", ", status_slot.MODELS_KEY, devices.PLAN_SHORT,
            devices.PLAN_FIXED, devices.PLAN_FAILED, system_page.GPU_SHORT_LABEL, system_page.GPU_SHORT_TEXT)
    assert sorted(gpu_start.TEXTS) == sorted(keys)
    for key in keys:
        assert sorted(gpu_start.TEXTS[key]) == sorted(FEATURE_LANGUAGES), key
    assert gpu_start.TEXTS[gpu_short.TEXT]["ja"] == (
        "VRAM の容量が TASlation のすべての部分を載せるには {mb} MB 足りません。一部の処理を CPU で動かすことはできますが、"
        "遅くなります。")
    assert "Check again" not in gpu_start.TEXTS and not any("again" in key.lower() and "ask" not in key.lower()
                                                            for key in gpu_start.TEXTS)
    assert gpu_start.TEXTS[status_slot.MODELS_KEY]["ja"] == "モデルを読み込んでいます..."


# ------------------------------------------------------------------ CPT on a device (the meta device for the GPU)
def _cpt_weights(device: str = "meta") -> dict:
    """Tensors of the shapes of manga-ocr-base-CPT-flex's model.safetensors (on the meta device: nothing allocated)."""
    import torch

    d, ff, shapes = 768, 3072, {"enc.cls": (768,), "enc.pos": (197, 768), "dec.word": (6822, 768),
                                 "dec.pos": (512, 768), "dec.type0": (768,), "dec.out_bias": (6822,)}

    def pair(name, *shape):
        shapes[name + ".weight"], shapes[name + ".bias"] = shape, shape[:1]

    for name in ("enc.ln", "dec.ln", "dec.head_ln"):
        pair(name, d)
    pair("enc.patch", d, d)
    pair("dec.head", d, d)
    for i in range(12):
        for n in "q k v o".split():
            pair(f"enc.{i}.{n}", d, d)
        for n in "ln1 ln2".split():
            pair(f"enc.{i}.{n}", d)
        pair(f"enc.{i}.f1", ff, d)
        pair(f"enc.{i}.f2", d, ff)
    for i in range(2):
        for n in "q k v o cq ck cv co".split():
            pair(f"dec.{i}.{n}", d, d)
        for n in "ln1 ln2 ln3".split():
            pair(f"dec.{i}.{n}", d)
        pair(f"dec.{i}.f1", ff, d)
        pair(f"dec.{i}.f2", d, ff)
    return {name: torch.empty(shape, device=device) for name, shape in shapes.items()}


def _ved_weights(vocab: int = 6822) -> dict:
    """Tensors of the names and shapes of manga-ocr-base-CPT's model.safetensors, as transformers'
    VisionEncoderDecoderModel names them (on the meta device), the pooler and the second output bias among them."""
    import torch

    d, ff, e, b, head = 768, 3072, "encoder.", "decoder.bert.", "decoder.cls.predictions."
    shapes = {e + "embeddings.cls_token": (1, 1, d), e + "embeddings.position_embeddings": (1, 197, d),
              e + "embeddings.patch_embeddings.projection.weight": (d, 3, 16, 16),
              e + "embeddings.patch_embeddings.projection.bias": (d,),
              b + "embeddings.word_embeddings.weight": (vocab, d),
              b + "embeddings.position_embeddings.weight": (512, d),
              b + "embeddings.token_type_embeddings.weight": (2, d), head + "bias": (vocab,),
              head + "decoder.bias": (vocab,), head + "transform.dense.weight": (d, d)}

    def pair(name, *shape):
        shapes[name + ".weight"], shapes[name + ".bias"] = shape, shape[:1]

    for name in (e + "layernorm", b + "embeddings.LayerNorm", head + "transform.LayerNorm"):
        pair(name, d)
    shapes[head + "transform.dense.bias"] = (d,)
    pair(e + "pooler.dense", d, d)
    for i in range(12):
        for n in "query key value".split():
            pair(f"{e}encoder.layer.{i}.attention.attention.{n}", d, d)
        pair(f"{e}encoder.layer.{i}.attention.output.dense", d, d)
        for n in "layernorm_before layernorm_after".split():
            pair(f"{e}encoder.layer.{i}.{n}", d)
        pair(f"{e}encoder.layer.{i}.intermediate.dense", ff, d)
        pair(f"{e}encoder.layer.{i}.output.dense", d, ff)
    for i in range(2):
        for att in "attention crossattention".split():
            for n in "query key value".split():
                pair(f"{b}encoder.layer.{i}.{att}.self.{n}", d, d)
            pair(f"{b}encoder.layer.{i}.{att}.output.dense", d, d)
            pair(f"{b}encoder.layer.{i}.{att}.output.LayerNorm", d)
        pair(f"{b}encoder.layer.{i}.intermediate.dense", ff, d)
        pair(f"{b}encoder.layer.{i}.output.dense", d, ff)
        pair(f"{b}encoder.layer.{i}.output.LayerNorm", d)
    return {name: torch.empty(shape, device="meta") for name, shape in shapes.items()}


def test_manga_ocr_base_cpt_s_tensors_are_cpt_flex_s_network_under_transformers_names():
    """manga-ocr-base-CPT's file (263 tensors, 111,534,156 parameters with the pooler, the second output bias and token
    type 1, none of them read) is CPT-flex's network: the same 260 tensors of the same shapes once `from_ved` has named
    them, the output layer's bias the output layer's own (cls.predictions.decoder.bias, as transformers reads it);
    `kind_of` tells the two files apart, and a file of neither or with a tensor missing is refused."""
    from taslation.ocr import cpt

    ved, flex = _ved_weights(), _cpt_weights()
    assert len(ved) == 263 and sum(t.numel() for t in ved.values()) == 111_534_156
    assert cpt.kind_of(ved) == cpt.SQUARE and cpt.kind_of(flex) == cpt.FLEX
    w = cpt.from_ved(ved)
    assert {k: tuple(t.shape) for k, t in w.items()} == {k: tuple(t.shape) for k, t in flex.items()}
    assert sum(t.numel() for t in w.values()) == 110_935_974
    assert w["dec.out_bias"] is ved["decoder.cls.predictions.decoder.bias"]
    assert w["dec.word"] is ved["decoder.bert.embeddings.word_embeddings.weight"]
    with pytest.raises(ValueError):
        cpt.kind_of({"something.else": None})
    del ved["decoder.cls.predictions.decoder.bias"]
    with pytest.raises(ValueError, match="decoder.bias"):
        cpt.from_ved(ved)


def test_the_square_input_through_the_patch_weights_is_the_encoder_s_convolution():
    """`square` squeezes the crop to 224 x 224 in grey and flattens each 16 x 16 patch as the encoder's convolution
    weights are laid out (channel, row, column), patches row by row: the linear map of `from_ved`'s reshaped weights
    over them is that convolution over the squeezed image."""
    import numpy as np
    import torch
    from PIL import Image

    from taslation.ocr import cpt

    image = Image.fromarray(np.random.default_rng(7).integers(0, 256, (90, 30, 3), dtype=np.uint8))
    patches, valid, gh, gw = cpt.square(image)
    assert patches.shape == (196, 768) and valid.shape == (196,) and valid.all() and (gh, gw) == (14, 14)
    rgb = image.convert("L").convert("RGB").resize((224, 224), Image.Resampling.BILINEAR)
    pixels = torch.from_numpy((np.asarray(rgb, np.float32) / 255 - 0.5) / 0.5).permute(2, 0, 1)[None]
    conv = torch.randn(768, 3, 16, 16, generator=torch.Generator().manual_seed(7))
    want = torch.nn.functional.conv2d(pixels, conv, stride=16).flatten(2).transpose(1, 2)[0]
    assert torch.allclose(torch.from_numpy(patches) @ conv.reshape(768, -1).T, want, atol=1e-3)
    assert float(patches.min()) >= -1 and float(patches.max()) <= 1


def test_manga_ocr_base_cpt_s_characters_come_from_its_vocab_txt(tmp_path):
    from taslation.ocr import cpt

    path = tmp_path / cpt.VED_VOCAB
    path.write_text("\n".join([*cpt.VED_SPECIAL, "あ", "##い", "う"]) + "\n", encoding="utf-8")
    assert cpt.ved_characters(path, 7) == ["あ", "い"] and cpt.ved_characters(path, 8) == ["あ", "い", "う"]
    with pytest.raises(ValueError):
        cpt.ved_characters(path, 10)  # (fewer tokens than the model's output rows)
    path.write_text("\n".join(["[UNK]", "[PAD]", *cpt.VED_SPECIAL[2:], "あ", "い"]) + "\n", encoding="utf-8")
    with pytest.raises(ValueError):
        cpt.ved_characters(path, 7)  # (the special tokens not where the model has them)


def test_cpt_reads_manga_ocr_base_cpt_from_the_squeezed_crop_with_its_own_characters_and_longest_line(tmp_path,
                                                                                                   monkeypatch):
    import torch
    from PIL import Image

    from taslation.ocr import cpt

    seen, made = [], []

    class Net:
        def pe(self, gh, gw):
            seen.append(("rows", gh, gw))
            return torch.zeros(196, 768)

        def greedy(self, P, V, pe):
            seen.append((tuple(P.shape), int(V.sum())))
            return [cpt.NSPEC + 1, cpt.NSPEC, cpt.END, cpt.NSPEC]

    (tmp_path / cpt.VED_VOCAB).write_text("\n".join([*cpt.VED_SPECIAL, "あ", "い"]) + "\n", encoding="utf-8")
    monkeypatch.setattr(cpt, "load_file", lambda path: _ved_weights(vocab=7))
    monkeypatch.setattr(cpt, "CptNet", lambda weights, max_new: made.append((len(weights), max_new)) or Net())
    engine = cpt.CptEngine(tmp_path)
    assert engine.kind == cpt.SQUARE and made == [(260, cpt.VED_MAX_NEW)] and cpt.VED_MAX_NEW == 299
    assert engine.read(Image.new("L", (40, 120), 255)) == "いあ" and seen == [("rows", 14, 14), ((1, 196, 768), 196)]


def test_cpt_s_figure_stands_on_its_weights_and_its_copy_moves_each_tensor_once():
    """CPT_MIB is the weights' fp32 bytes (110,935,974 parameters, the model's own count) and a quarter more; the
    copy to a device holds every tensor there, the tied embedding as one tensor, the CPU's left as they are, and no
    position rows of its own (a read takes the CPU's)."""
    import torch

    from taslation.ocr import cpt

    weights = _cpt_weights()
    assert sum(t.numel() for t in weights.values()) == 110_935_974 and len(weights) == 260
    net = object.__new__(cpt.CptNet)
    word, bias = torch.arange(6.0).view(3, 2), torch.zeros(3)
    net.__dict__.update(word=word, out=(word, bias), dec=[{"q": (torch.ones(2, 2), torch.zeros(2))}],
                        cls=torch.ones(2), _pe={(1, 1): torch.ones(1)})
    copy = net.to("meta")
    assert copy.out[0] is copy.word and copy.word.device.type == "meta" and copy.out[1].device.type == "meta"
    assert copy.dec[0]["q"][0].device.type == "meta" and copy.cls.device.type == "meta" and copy._pe == {}
    assert net.out[0] is net.word is word and word.device.type == "cpu"
    assert torch.equal(word, torch.arange(6.0).view(3, 2))
    assert list(net._pe) == [(1, 1)] and isinstance(copy, cpt.CptNet)


def test_cpt_s_decoding_makes_every_tensor_on_its_network_s_device():
    """The whole network on the meta device (a stand-in for the GPU on a computer without one): the encoder and the
    first decoder step run there without a tensor of the CPU's mixed in - the first thing to fail is the step's token
    taken to Python, which a GPU gives and the meta device cannot."""
    import torch

    from taslation.ocr import cpt

    net = cpt.CptNet(_cpt_weights())
    inputs = (torch.empty(1, 196, 768, device="meta"), torch.ones(1, 196, dtype=torch.bool, device="meta"),
              torch.empty(1, 196, 768, device="meta"))
    with pytest.raises(RuntimeError) as raised, torch.inference_mode():
        net.greedy(*inputs)
    assert "item()" in str(raised.value) and "device" not in str(raised.value)


def test_cpt_reads_on_its_copy_with_the_cpu_s_position_rows_and_on_the_cpu_after_a_failure(tmp_path, monkeypatch,
                                                                                            given_back):
    import json

    import torch
    from PIL import Image

    from taslation.ocr import cpt

    class Net:
        def __init__(self, device="cpu"):
            self.device, self.seen, self.rows, self.copies, self.broken = device, [], [], [], False

        def to(self, device):
            self.copies.append(Net(device))
            return self.copies[-1]

        def pe(self, gh, gw):
            self.rows.append((gh, gw))
            return torch.zeros(196, 768)

        def greedy(self, P, V, pe):
            self.seen.append((P.device.type, V.device.type, pe.device.type, tuple(P.shape), tuple(V.shape)))
            if self.broken:
                raise RuntimeError("CUDA error: an illegal memory access was encountered")
            return [cpt.NSPEC + 1, cpt.NSPEC, cpt.END, cpt.NSPEC]

    (tmp_path / cpt.VOCAB).write_text(json.dumps({"characters": ["あ", "い"]}), encoding="utf-8")
    monkeypatch.setattr(cpt, "load_file", lambda path: {"enc.patch.weight": None})  # (CPT-flex's tensors)
    made = []
    monkeypatch.setattr(cpt, "CptNet", lambda weights, max_new: made.append(max_new) or Net())
    engine = cpt.CptEngine(tmp_path)
    assert engine.kind == cpt.FLEX and made == [cpt.MAX_NEW] and cpt.MAX_NEW == 65
    crop = Image.new("L", (40, 120), 255)
    assert engine.read(crop) == "いあ" and engine.device == "cpu" and engine.name == "cpt"
    assert engine.to("meta") and engine.device == "meta"
    copy = engine._net.copies[0]
    assert engine.read(crop) == "いあ"
    assert copy.seen == [("meta", "meta", "meta", (1, 196, 768), (1, 196))] and copy.rows == []
    assert len(engine._net.rows) == 2 and len(engine._net.seen) == 1  # (the CPU's rows; the CPU read once, before)
    told = []
    engine.on_gpu_failure = lambda reader, why: told.append((reader, why))
    copy.broken = True
    assert engine.read(crop) == "いあ" and engine.device == "cpu" and told == [("cpt", "RuntimeError")]
    assert len(copy.seen) == 2 and len(engine._net.seen) == 2 and not engine.to("meta")


# ------------------------------------------------------------------ the real networks on either device
def _has_cuda() -> bool:
    try:
        import torch

        return bool(torch.cuda.is_available())
    except Exception:  # noqa: BLE001 - no torch, no CUDA
        return False


requires_cuda = pytest.mark.skipif(not _has_cuda(), reason="no CUDA GPU")
DEVICES = ["cpu", pytest.param("cuda", marks=requires_cuda)]


@requires_cuda
def test_a_device_copy_has_the_same_bits_and_leaves_the_cpu_s_alone():
    import torch

    net = torch.nn.Sequential(torch.nn.Conv2d(3, 4, 3), torch.nn.BatchNorm2d(4), torch.nn.Linear(2, 2))
    net.kept = [torch.arange(6.0)]  # (a tensor beside the module's own, as `NarNet.prepare` keeps them)
    copy = place.device_copy(net, "cuda", torch.channels_last)
    assert all(p.device.type == "cpu" for p in net.parameters()) and net.kept[0].device.type == "cpu"
    assert all(p.device.type == "cuda" for p in copy.parameters()) and copy.kept[0].device.type == "cuda"
    assert copy[1].running_mean.device.type == "cuda"
    assert copy[0].weight.is_contiguous(memory_format=torch.channels_last)
    for a, b in zip(net.parameters(), copy.parameters()):
        assert torch.equal(a, b.cpu())


@pytest.fixture(scope="module")
def real_readers():
    return readers.Readers(Settings().models_dir, 0)


def _sample_crops(sample_page, sample_truth):
    out = []
    for bubble in sample_truth:
        x0, y0, x1, y1 = bubble["text_box"]
        out.append(sample_page.crop((x0 - 4, y0 - 4, x1 + 4, y1 + 4)))
    return out


@requires_ocr
@pytest.mark.parametrize("device", DEVICES)
def test_the_readers_read_the_same_on_either_device(device, real_readers, sample_page, sample_truth, given_back):
    """The CPU's readings are the reference; on *device* the texts, the characters' order, every threshold that decides
    something and the boxes come out the same (the floats within rounding), and CPT's lines are the same."""
    if real_readers._nar is None:
        pytest.skip("manga-ocr-nar-small not installed")
    crops = _sample_crops(sample_page, sample_truth)
    engines = [*real_readers._movable(), real_readers._cpt]
    for e in engines:
        e.to("cpu")
    want = [(real_readers.charspot.read_chars(c), real_readers._nar.read(c), real_readers._cpt.read(c)) for c in crops]
    try:
        assert all(e.to(device) for e in engines)
        charspot = real_readers.charspot
        took = time.perf_counter()
        got = [(charspot.read_chars(c), real_readers._nar.read(c)) for c in crops]
        took = (time.perf_counter() - took) / len(crops)
        if device != "cpu":  # (the depthwise convolutions without cuDNN: no second a new size of crop)
            assert took < 0.5, took
        cpt_got = [real_readers._cpt.read(c) for c in crops]
        assert all(e.device == ("cpu" if device == "cpu" else "cuda") for e in engines)  # (nothing failed)
    finally:
        for e in engines:
            e.to("cpu")
    assert [w[2] for w in want] == cpt_got
    thresholds = (0.65, 0.7, 0.75, 0.8, 0.9, 0.95)
    for (a, nar_a, _cpt), (b, nar_b) in zip(want, got):
        assert a.text == b.text and nar_a == nar_b
        assert [c.char for c in a.chars] == [c.char for c in b.chars]
        assert all((a.score >= t) == (b.score >= t) for t in thresholds)
        assert abs(a.score - b.score) < 1e-4
        for ca, cb in zip(a.chars, b.chars):
            assert max(abs(x - y) for x, y in zip(ca.box, cb.box)) < 1e-2
            assert abs(ca.score - cb.score) < 1e-4


# ------------------------------------------------------------------ the window cache of the engine TASlation starts
def test_the_window_cache_is_the_settings_file_s_alone_and_the_report_says_what_the_server_got(hidden_root, tmp_path,
                                                                                               monkeypatch):
    """``translator_window_cache`` left the System page: a file that sets it loads and the dialog neither shows nor writes
    it; what the server TASlation started got is in Copy a report's server line (`ui.report`), not on the page."""
    from fake_engine import FakeEngine

    from taslation.translate import models
    from taslation.ui import report
    from taslation.ui.dialogs import settings as dlg

    monkeypatch.setattr(dlg, "place_window", lambda win, parent=None: None)
    monkeypatch.setattr(llama_server, "small_gpu", lambda: True)  # (no look at this computer's card)
    path = tmp_path / "taslation.toml"
    path.write_text('translator_window_cache = "off"\n', encoding="utf-8")
    in_force = Settings.from_toml(path).with_overrides(state_dir=tmp_path / "state", models_dir=tmp_path / "models")
    assert in_force.translator_window_cache == "off" and in_force.ignored_keys == ()
    d = dlg.SettingsDialog(hidden_root, in_force)
    assert "translator_window_cache" not in d.values() and not hasattr(d.system, "window_cache")
    for window, said in (("auto", "full window on"), ("on", "full window on"), ("off", "full window off")):
        s = _settings(tmp_path / window, translator_window_cache=window, translator_device="gpu")
        engine = FakeEngine(SimpleNamespace(url="http://127.0.0.1:52011", port=52011))
        monkeypatch.setattr(models, "engines", lambda engine=engine: [engine])
        translator = models.make_translator(s, PLAMO_NAME, engine=engine)
        engine.serve(translator.launch)  # (served: nothing is started)
        row = devices._translator_device(s, translator, GPU)
        assert row.models == (devices.translator_name(PLAMO_NAME),) and row.device == "gpu"  # (the model alone)
        server = next(line for line in report.program_lines(SimpleNamespace(settings=s, pipeline=None))
                      if line.startswith("server = "))
        assert f" on the GPU, context 8192, KV cache q8_0, {said}" in server, server


def test_the_window_cache_is_the_setting_s_alone_and_counted_at_its_real_size(tmp_path, monkeypatch):
    """The server's window cache is never dropped for the room: it is as ``translator_window_cache`` says, in the
    engine's launch and in the judgement at the start, which counts the model with it."""
    from taslation.translate.models import PLAMO as MODEL, launch_for

    monkeypatch.setattr(place, "gather", lambda *a, **k: pytest.fail("the room was asked for the window cache"))
    monkeypatch.setattr(llama_server, "small_gpu", lambda: True)  # (a card of 6 GB or less: q8_0)
    monkeypatch.setattr(place, "server_cache", REAL_SERVER_CACHE)
    for window, full, need in (("auto", True, PLAMO_WINDOW), ("on", True, PLAMO_WINDOW), ("off", False, PLAMO)):
        s = _settings(tmp_path, translator_window_cache=window)
        assert launch_for(s, MODEL, gpu=True).full_window is full
        assert launch_for(s, MODEL, gpu=True).cache_ram_mib == (llama_server.CACHE_RAM_WITH_WINDOW if full
                                                                 else llama_server.CACHE_RAM_OFF)
        assert place.translator_need(s) == need
