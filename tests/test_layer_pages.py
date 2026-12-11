"""A line's layers made on the writer's page and drawn on the reader's (`render.layerdraw`, `Pipeline._keep_layers`,
`_layer_erase`, `_layer_lettering`): a tone the program's own erase redrew kept as its tile, the calls that drew the
lettering of a region the person styled kept, and both written to a translation file (the lettering as outlines, made
at the export); the page's render and an edit make no lettering layer; on the reader's page a line of such a file
shown where its mask lies though the reading finds nothing there, erased by its mask and lettered from its layer; a
line edited since lettered by the program; and nothing of it on a page without lines from a file."""

from __future__ import annotations

import numpy as np
import pytest
from helpers import FakeOcr
from PIL import Image
from test_page_units import StandInDetector
from test_tone import halftone, rgb

from taslation import fingerprint, layers, mangamod as mm, packs, svglayer
from taslation.annotations import AnnotationStore, BookAnnotations, GlossaryStore, RegionStyle
from taslation.cache import CacheStore, CachedBubble, CachedPage, seal_of
from taslation.fingerprint import PageUnit
from taslation.pipeline import Pipeline
from taslation.render import layerdraw
from taslation.render.effects import vector
from taslation.rename import Stores
from taslation.svglayer import curves
from taslation.translate import DictTranslator

H, W = 500, 400
UNIT = PageUnit((0, 0, W, H), "5c" * 40, 0)
BOX = (120, 180, 280, 300)
EFFECTS = {"v": 1, "strokes": [{"colour": "#ffffff", "width": 0.12}], "glow": {"size": 0.1, "colour": "#ff0000"}}


def _page() -> np.ndarray:
    """A dot screentone (pitch 6) with dark lettering bars in its middle."""
    page = rgb(halftone(6.0, 30.0, h=H, w=W))
    for i, x in enumerate(range(150, 250, 20)):
        page[205 + 3 * i:275 - 2 * i, x:x + 7] = 15
    return page


def _pipeline(settings, cache, ann) -> Pipeline:
    return Pipeline(settings, ocr=FakeOcr(), translator=DictTranslator({}, default="Hello there"), cache=cache,
                    annotations=ann, detector=StandInDetector(()))


def _setup(settings, monkeypatch):
    settings.detect_dark_bubbles = settings.detect_text_blocks = False
    monkeypatch.setattr(fingerprint, "analyze", lambda rgb_, margins=(0, 0, 0, 0), **_k: [
        PageUnit(UNIT.box, UNIT.fingerprint, UNIT.index)])


def _written(settings, monkeypatch, style: RegionStyle):
    """The writer's page processed with one region drawn by hand and styled: its cache, the result."""
    _setup(settings, monkeypatch)
    cache = CacheStore(settings.cache_dir).open("Book", "m", "English")
    ann = BookAnnotations(settings.state_dir / "annotations" / "Book.json", "Book")
    nbox = UNIT.normalize(BOX)
    ann.add_box(UNIT.fingerprint, UNIT.aspect, nbox, "add")
    ann.page(UNIT.fingerprint, UNIT.aspect).set_note(nbox, style=style)
    ann.save()
    p = _pipeline(settings, cache, ann)
    result = p.process(Image.fromarray(_page()), complete=True)
    return cache, result


def test_a_tone_redrawn_and_drawn_lettering_are_kept_with_the_line_and_written_to_a_file(settings, monkeypatch,
                                                                                          tmp_path):
    style = RegionStyle.make(erase="inpaint", effects=EFFECTS)
    cache, _result = _written(settings, monkeypatch, style)
    (line,) = cache.pages[0].bubbles
    assert line.text == "Hello there" and set(line.layers) == {"mask", "lock", "svg", layers.DRAWN}
    erase = layers.layer(line.layers, "erase")
    assert layers.layer(line.layers, "lettering") is None  # (made at the export, from the calls kept)
    drawn = line.layers[layers.DRAWN]
    assert drawn["for"] == layers.made_for("Hello there", style) and drawn["content"] == list(UNIT.box)
    lettering, approx = layerdraw.lettering_layer(drawn)
    for item in (erase, lettering):
        svglayer.check(item["svg"].encode("utf-8"))  # (each through the profile)
    tile, v_u, _c, width, height = layerdraw.stored_tile(erase)
    assert tile.shape == (16, 16) and abs(np.linalg.norm(v_u, axis=1).min() / 10_000 * H - 6.0) < 0.15
    assert "<path" in lettering["svg"] and " C" in lettering["svg"] and "<image" not in lettering["svg"]
    assert lettering["for"] == layers.made_for("Hello there", style) and approx == ["glow"]
    # written to a file: the erase, the lettering (one plain glow counted), the mask
    stores = Stores(CacheStore(settings.cache_dir), AnnotationStore(settings.state_dir / "annotations"),
                    GlossaryStore(tmp_path / "glossary"))
    done = packs.export_translations(stores, "Book", "English", tmp_path / "book.mangamod")
    assert (done.masks, done.layers, done.approximated, done.lettering_fonts_missing) == (1, 2, 1, 0)
    pack = mm.read_bytes(done.path.read_bytes())
    assert pack.layers == 2 and pack.layers_left_out == 0
    (got,) = [r.bubble for p in pack.pages for r in p.regions]
    assert layers.DRAWN not in got.layers and layers.layer(got.layers, "lettering")["svg"] == lettering["svg"]
    assert CacheStore(settings.cache_dir).open("Book", "m", "English").pages[0].bubbles[0].layers == line.layers


@pytest.mark.parametrize("which", layers.MASK_CHOICES)
def test_the_lines_a_file_holds_a_mask_for(settings, monkeypatch, tmp_path, which):
    """`layers.MASK_LINES`: "every" line read with this version gets its mask, lock and erase layer in the file;
    "styled" only a line formatted as drawn lettering or framed by hand. The cache keeps them for every line."""
    monkeypatch.setattr(layers, "MASK_LINES", which)
    cache, _result = _written(settings, monkeypatch, RegionStyle.make(erase="inpaint", effects=EFFECTS))
    (framed_styled,) = cache.pages[0].bubbles
    record = {**framed_styled.layers, "svg": [{k: v for k, v in i.items() if k != "for"}
                                              for i in framed_styled.layers["svg"] if i["role"] == "erase"]}
    record.pop(layers.DRAWN)
    boxes = {"plain": (10, 10, 60, 60), "styled": (300, 20, 380, 80), "framed": (20, 380, 100, 460)}
    for text, box in boxes.items():
        cache.pages[0].bubbles.append(CachedBubble(box=UNIT.normalize(box), text=text, layers=dict(record)))
    cache.save()
    ann = BookAnnotations.load(settings.state_dir / "annotations" / "Book.json")
    ann.page(UNIT.fingerprint, UNIT.aspect).set_note(UNIT.normalize(boxes["styled"]),
                                                      style=RegionStyle.make(effects=EFFECTS))
    ann.add_box(UNIT.fingerprint, UNIT.aspect, UNIT.normalize(boxes["framed"]), "add")
    ann.save()
    stores = Stores(CacheStore(settings.cache_dir), AnnotationStore(settings.state_dir / "annotations"),
                    GlossaryStore(tmp_path / "glossary"))
    done = packs.export_translations(stores, "Book", "English", tmp_path / "book.mangamod")
    got = {r.bubble.text: r.bubble.layers or {} for p in mm.read_bytes(done.path.read_bytes()).pages
           for r in p.regions}
    masked = {text for text, lay in got.items() if "mask" in lay}
    with_lock = {text for text, lay in got.items() if "lock" in lay}
    with_erase = {text for text, lay in got.items() if layers.layer(lay, "erase") is not None}
    expected = {"Hello there", "plain", "styled", "framed"} - ({"plain"} if which == "styled" else set())
    assert masked == with_lock == with_erase == expected and done.masks == len(expected)
    kept = CacheStore(settings.cache_dir).open("Book", "m", "English").pages[0].bubbles
    assert all("mask" in b.layers and layers.layer(b.layers, "erase") for b in kept)  # (the cache: every line)
    assert layers.for_file(None, False, False) is None


def test_the_render_and_an_edit_make_no_lettering_layer(settings, monkeypatch, tmp_path):
    """Lettering a page and editing a line only keep the calls that draw it: nothing traced, fitted or written as a
    layer until the export."""

    def never(*_a, **_k):
        raise AssertionError("a lettering layer was made on the page's path")

    for module, name in ((layerdraw, "lettering_item"), (layerdraw, "lettering_layer"), (vector, "outline_polygons"),
                         (curves, "ring_curves"), (curves, "fit_closed")):
        monkeypatch.setattr(module, name, never)
    style = RegionStyle.make(erase="inpaint", effects=EFFECTS)
    cache, result = _written(settings, monkeypatch, style)
    (line,) = cache.pages[0].bubbles
    assert line.layers[layers.DRAWN]["for"] == layers.made_for("Hello there", style)
    assert layers.layer(line.layers, "lettering") is None
    p = _pipeline(settings, cache, BookAnnotations(settings.state_dir / "annotations" / "Book.json", "Book"))
    (r,) = result.regions
    assert p.set_translation(result, r, "Goodbye now")
    (line,) = cache.pages[0].bubbles
    assert line.text == "Goodbye now" and layers.layer(line.layers, "lettering") is None
    assert line.layers[layers.DRAWN]["for"] == layers.made_for("Goodbye now", style)
    monkeypatch.undo()
    item, _approx = layerdraw.lettering_layer(line.layers[layers.DRAWN])  # (the export's, from the calls kept)
    assert item is not None and item["for"] == layers.made_for("Goodbye now", style)


def _reader(settings, monkeypatch, record: dict, text: str = "Hello there", intact: bool = True):
    """The reader's page with one line a file brought (its layers *record*), the reading finding nothing there."""
    _setup(settings, monkeypatch)
    cache = CacheStore(settings.cache_dir).open("Book", "m", "English")
    line = CachedBubble(box=UNIT.normalize(BOX), text=text, layers=record, origin="import:0123456789ab")
    line.seal = seal_of(line)
    if not intact:
        line.text = "Hello, edited"
    cache.add(CachedPage(UNIT.fingerprint, UNIT.aspect, [line], seq=0))
    ann = BookAnnotations(settings.state_dir / "annotations" / "Book.json", "Book")
    p = _pipeline(settings, cache, ann)
    return p.process(Image.fromarray(_page()), complete=True)


def test_a_line_of_a_file_is_shown_where_its_mask_lies_erased_and_lettered_from_its_layer(settings, monkeypatch,
                                                                                          tmp_path):
    style = RegionStyle.make(erase="inpaint", effects=EFFECTS)
    cache, written = _written(settings, monkeypatch, style)
    record = cache.pages[0].bubbles[0].layers
    mine = np.asarray(written.image)
    reader = tmp_path / "reader"
    settings.state_dir = reader
    lettering, _approx = layerdraw.lettering_layer(record[layers.DRAWN])  # (as the export makes it)
    shown = _reader(settings, monkeypatch, {"mask": record["mask"], "lock": record["lock"], "svg": [lettering]})
    (r,) = shown.regions
    assert r.kind == "cached" and r.translated_text == "Hello there" and r.layers is not None
    out = np.asarray(shown.image)
    page = _page()
    hole = r.layers.frame_hole(out.shape)
    bars = page.max(axis=2) < 40
    assert (out[bars & hole].max(axis=1) > 60).mean() > 0.6  # the lettering's bars are gone ...
    lettered = np.abs(out.astype(int) - page.astype(int)).max(axis=2) > 60
    drawn = np.abs(mine.astype(int) - page.astype(int)).max(axis=2) > 60
    both, either = (lettered & drawn).sum(), (lettered | drawn).sum()
    assert both / either > 0.7  # ... and the lettering is the writer's, from its layer


def test_a_line_edited_since_is_lettered_by_the_program(settings, monkeypatch, tmp_path):
    style = RegionStyle.make(erase="inpaint", effects=EFFECTS)
    cache, _written_page = _written(settings, monkeypatch, style)
    record = cache.pages[0].bubbles[0].layers
    lettering, _approx = layerdraw.lettering_layer(record[layers.DRAWN])
    record = layers.with_layer(layers.with_drawn(record, None), lettering, "lettering")
    reader = tmp_path / "reader"
    settings.state_dir = reader
    calls = []
    monkeypatch.setattr(layerdraw, "draw_item", lambda *a, **k: calls.append(a) or False)
    shown = _reader(settings, monkeypatch, record, intact=False)
    (r,) = shown.regions
    assert r.translated_text == "Hello, edited" and not r.layers.intact
    assert not calls  # (its own lettering, and its erase from its own page's tone)


def test_nothing_of_the_layers_runs_on_a_page_without_lines_from_a_file(settings, monkeypatch):
    _setup(settings, monkeypatch)
    cache = CacheStore(settings.cache_dir).open("Book", "m", "English")
    cache.add(CachedPage(UNIT.fingerprint, UNIT.aspect, [CachedBubble(box=UNIT.normalize(BOX), text="Mine")], seq=0))
    ann = BookAnnotations(settings.state_dir / "annotations" / "Book.json", "Book")
    ann.add_box(UNIT.fingerprint, UNIT.aspect, UNIT.normalize(BOX), "add")

    def never(*_a, **_k):
        raise AssertionError("a layer's code ran")

    for name in ("placed", "placement", "draw_item", "refit_tile", "grown_hole", "flat_colour", "erase_item",
                 "lettering_item", "lettering_layer"):
        monkeypatch.setattr(layerdraw, name, never)
    monkeypatch.setattr(Pipeline, "_layer_erase", never)
    monkeypatch.setattr(Pipeline, "_layer_lettering", never)
    shown = _pipeline(settings, cache, ann).process(Image.fromarray(_page()), complete=True)
    assert [r.translated_text for r in shown.regions] == ["Mine"] and shown.regions[0].layers is None


def test_a_stored_tile_is_refitted_to_the_readers_page_shifted_and_scaled():
    from test_tone import lettering

    from taslation.render import tone

    truth = halftone(6.0, 30.0)
    hole = lettering()
    page = rgb(truth)
    page[hole] = 20
    assert tone.fill(page, hole)
    found = tone.last()
    ys, xs = np.nonzero(hole)
    content = (0, 0, page.shape[1], page.shape[0])
    item = layerdraw.erase_item(found, (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1), content)
    svglayer.check(item["svg"].encode("utf-8"))
    # the reader's page: the same tone 1 % larger and shifted by a third of a dot; the hole filled from the stored tile
    shifted = halftone(6.0, 30.0, shift=(2.1, 1.3), zoom=1.01)
    reader = rgb(shifted)
    reader[hole] = 20
    assert layerdraw.refit_tile(reader, hole, item, layerdraw.box_px(item["box"], content), 1.0)
    taken = hole
    err = np.abs(reader[taken][:, 0].astype(float) - shifted[taken]).mean()
    plain = np.abs(np.median(shifted[~hole]) - shifted[taken]).mean()
    assert err < 0.6 * plain  # (closer to the tone than its mean grey)
