"""Each region of a page finished for good as soon as its translation is final and what its pixels hang on is there
(`pipeline.PageFill.final_text`, `FINISH_PER_REGION`): its final patch (``translated`` with ``final``) comes before the
lines after it are answered, regions whose parts written meet wait for each other alone, and the page's end does what
is left - the finished page the very pixels the page's one render makes (`Pipeline._render`), or that render where what
was finished cannot stand."""
from __future__ import annotations

import copy
import threading

import numpy as np
import pytest
from helpers import EN_TEXTS, FakeOcr

from taslation import pipeline as pl
from taslation.messages import Cancelled
from taslation.pipeline import PageFill, Pipeline
from taslation.regions import TextRegion
from taslation.render import find_font
from taslation.translate import DictTranslator

TEXTS = ["Hello there, how are you?", "Thank you very much.", "Where are you going now?", "It isn't over yet."]


class Events:
    def __init__(self):
        self.events: list[tuple[str, dict]] = []

    def __call__(self, kind, data):
        self.events.append((kind, dict(data)))

    def finals(self):
        return [d["index"] for k, d in self.events if k == "translated" and d.get("final")]

    def drafts(self):
        return [d["index"] for k, d in self.events if k == "translated" and not d.get("final")]


def _font():
    if not find_font().path:
        pytest.skip("no font file on this computer")


def _page(xs, w=150, h=150):
    """Regions of *w* x *h* at the lefts *xs* on a white page, each with dark strokes in it for its erase to take."""
    width = max(xs) + w + 20
    page = np.full((h + 40, width, 3), 255, np.uint8)
    regions = []
    for x in xs:
        for k in range(4):  # (strokes of lettering)
            page[30 + 25 * k:40 + 25 * k, x + 30:x + w - 30] = 20
        regions.append(TextRegion(x, 20, x + w, 20 + h, np.full((h, w), 255, np.uint8),
                                  (x + 20, 30, x + w - 20, 20 + h - 10), status="untranslated",
                                  source_text="こんにちは", glyph=20.0))
    return page, regions


def _fill(p, page, regions, events, ready=True):
    fill = PageFill(p, page, events)
    fill.announce(regions)
    fill.page_plan([((0, 0, page.shape[1], page.shape[0]), regions)], [ready])
    return fill


def _translated(regions, texts):
    for r, t in zip(regions, texts):
        r.translated_text, r.status = t, "translated"


def test_a_region_is_finished_before_the_lines_after_it_are_answered(settings):
    _font()
    p = Pipeline(settings, ocr=None, translator=None)
    page, regions = _page([10, 300, 590])  # (far apart: none hangs on another)
    events = Events()
    fill = _fill(p, page, regions, events)
    assert fill.finishing
    fill.final_text(regions[0], TEXTS[0])
    fill.wait()
    assert events.finals() == [0] and not events.drafts()  # finished at once, the others not answered yet
    fill.final_text(regions[1], TEXTS[1])
    fill.wait()
    assert events.finals() == [0, 1]
    patch = [d for k, d in events.events if k == "translated"][0]
    x0, y0, x1, y1 = patch["box"]
    assert np.array_equal(np.asarray(patch["patch"]), fill.fin_page[y0:y1, x0:x1])


def test_regions_that_meet_wait_for_each_other_alone(settings):
    _font()
    p = Pipeline(settings, ocr=None, translator=None)
    page, regions = _page([10, 170, 520])  # the first two side by side (their parts written meet), the third apart
    events = Events()
    fill = _fill(p, page, regions, events)
    fill.final_text(regions[0], TEXTS[0])
    fill.wait()
    assert events.finals() == [] and events.drafts() == [0]  # (its neighbour not answered: a draft meanwhile)
    fill.final_text(regions[2], TEXTS[2])
    fill.wait()
    assert events.finals() == [2]  # the one apart finishes while the first waits for its neighbour
    fill.final_text(regions[1], TEXTS[1])
    fill.wait()
    assert events.finals() == [2, 0, 1]  # the two together, in the page's order
    assert fill.done[id(regions[0])].seq == fill.done[id(regions[1])].seq


def test_a_unit_not_read_yet_holds_back_what_meets_it(settings):
    _font()
    p = Pipeline(settings, ocr=None, translator=None)
    page, regions = _page([10, 330])  # (their parts written apart, but the second's unit may still change near it)
    events = Events()
    fill = PageFill(p, page, events)
    fill.announce(regions)
    near, far = regions[:1], regions[1:]  # (a unit of the first region, ready; one of the second, not read yet)
    fill.page_plan([((0, 0, 300, 190), near), ((300, 0, page.shape[1], 190), far)], [True, False])
    fill.final_text(regions[0], TEXTS[0])
    fill.wait()
    assert events.finals() == []  # the other unit may still change next to it
    fill.ready(far)
    fill.wait()
    assert events.finals() == [0]  # (the second not answered yet: nothing of it reaches the first)


@pytest.mark.parametrize("order", [(0, 1, 2, 3), (3, 1, 0, 2)])
def test_the_finished_page_is_the_page_s_render_where_regions_hang_on_none_other(settings, order):
    _font()
    p = Pipeline(settings, ocr=None, translator=None)
    page, regions = _page([10, 300, 590, 880])
    before = copy.deepcopy(regions)
    _translated(before, TEXTS)
    want = page.copy()
    Pipeline(settings, ocr=None, translator=None)._render(want, before)
    events = Events()
    fill = _fill(p, page.copy(), regions, events)
    for i in order:
        fill.final_text(regions[i], TEXTS[i])
    fill.wait()
    assert sorted(events.finals()) == [0, 1, 2, 3] and not events.drafts()
    _translated(regions, TEXTS)
    fill.settle(regions)
    out = page.copy()
    assert fill.complete(out, regions)  # nothing left: the regions finished one by one stand for the render
    assert np.array_equal(out, want)
    assert [r.font_size for r in regions] == [r.font_size for r in before]
    assert [r.size_cap for r in regions] == [r.size_cap for r in before]
    for k, d in events.events:
        if k == "translated":
            x0, y0, x1, y1 = d["box"]
            assert np.array_equal(np.asarray(d["patch"]), want[y0:y1, x0:x1])  # each patch as on the finished page


def test_regions_that_meet_come_out_as_the_page_s_render(settings):
    _font()
    p = Pipeline(settings, ocr=None, translator=None)
    page, regions = _page([10, 170, 520])
    before = copy.deepcopy(regions)
    _translated(before, TEXTS)
    want = page.copy()
    Pipeline(settings, ocr=None, translator=None)._render(want, before)
    fill = _fill(p, page.copy(), regions, Events())
    for i in (2, 1, 0):
        fill.final_text(regions[i], TEXTS[i])
    fill.wait()
    _translated(regions, TEXTS)
    fill.settle(regions)
    out = page.copy()
    assert fill.complete(out, regions) and np.array_equal(out, want)


def test_what_cannot_stand_is_rendered_whole(settings):
    _font()
    p = Pipeline(settings, ocr=None, translator=None)
    page, regions = _page([10, 300, 590])
    fill = _fill(p, page.copy(), regions, Events())
    for r, t in zip(regions, TEXTS):
        fill.final_text(r, t)
    fill.wait()
    _translated(regions, ["Another line altogether.", *TEXTS[1:3]])  # (the first one's final text is another)
    fill.settle(regions)
    assert fill.spoiled == "text"
    assert not fill.complete(page.copy(), regions)


def test_with_the_caps_of_the_page_or_off_nothing_is_finished_on_its_own(settings, monkeypatch):
    p = Pipeline(settings, ocr=None, translator=None)
    page, regions = _page([10, 300])
    settings.size_caps = "page"
    assert not _fill(Pipeline(settings, ocr=None, translator=None), page, regions, Events()).finishing
    settings.size_caps = "original"
    monkeypatch.setattr(pl, "FINISH_PER_REGION", False)
    assert not _fill(p, page, regions, Events()).finishing


def test_a_page_stopped_while_a_region_is_finished_stops_there(sample_page, settings):
    # (the reader turns the page while the first region is erased for good on the drafts' thread: that erase is whole,
    # and kept; nothing more of the page is erased, lettered or sent, and the page job stops where it looks at its
    # cancel - `PageFill._halt`)
    cancel = threading.Event()
    p = Pipeline(settings, ocr=FakeOcr(), translator=DictTranslator(EN_TEXTS))
    real = p._erase_kept

    def erase_then_stop(out, region, key):
        background = real(out, region, key)
        cancel.set()
        return background

    p._erase_kept = erase_then_stop
    events = Events()
    with pytest.raises(Cancelled):
        p.process(sample_page, use_cache=False, cancel=cancel, events=events)
    pl._drafts_pool().submit(lambda: None).result()  # (whatever the drafts' thread held of the page, done)
    assert len(p.erased_regions) == 1
    assert events.finals() == [] and "page" not in [k for k, _d in events.events]


def test_a_page_read_and_translated_finishes_its_regions_as_they_come(sample_page, settings):
    events = Events()
    res = Pipeline(settings, ocr=FakeOcr(), translator=DictTranslator(EN_TEXTS)).process(sample_page, use_cache=False,
                                                                                       events=events)
    plain = Pipeline(settings, ocr=FakeOcr(), translator=DictTranslator(EN_TEXTS)).process(sample_page,
                                                                                          use_cache=False)
    final = np.asarray(res.image)
    assert np.array_equal(final, np.asarray(plain.image))  # the very page the one render makes
    assert sorted(events.finals()) == list(range(len(res.regions)))  # every one finished as it came
    kinds = [k for k, _d in events.events]
    first_final = next(i for i, (k, d) in enumerate(events.events) if k == "translated" and d.get("final"))
    assert first_final < kinds.index("page")
    for k, d in events.events:
        if k == "translated" and d.get("final"):
            x0, y0, x1, y1 = d["box"]
            assert np.array_equal(np.asarray(d["patch"]), final[y0:y1, x0:x1])
