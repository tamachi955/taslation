"""A line's layers made on the writer's page and drawn on the reader's (`render.layerdraw`, `Pipeline._keep_layers`,
`_layer_erase`, `_layer_lines`, `_layer_lettering`): a tone the program's own erase redrew kept as its tile, with the
lines the inpainting drew in the hole over it, the calls that drew the lettering of a region the person styled kept,
and both written to a translation file (the lettering as outlines, made at the export); the page's render and an edit
make no lettering layer; on the reader's page a line of such a file shown where its mask lies though the reading finds
nothing there, erased by the file's hole placed as the mask was (nothing of a white ring round lettering on a tone or
on line art left; without the hole, the mask grown, which leaves the ring), the file's lines drawn over the tile where
its placement is trusted, and lettered from its layer; a line edited since lettered by the program; and nothing of it
on a page without lines from a file."""

from __future__ import annotations

import cv2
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
from taslation.pipeline import Pipeline, manual_region
from taslation.render import artwork, layerdraw, tone
from taslation.render.effects import vector
from taslation.rename import Stores
from taslation.svglayer import curves
from taslation.translate import DictTranslator

H, W = 500, 400
UNIT = PageUnit((0, 0, W, H), "5c" * 40, 0)
BOX = (120, 180, 280, 300)
EFFECTS = {"v": 1, "strokes": [{"colour": "#ffffff", "width": 0.12}], "shadow": {"dx": 0.06, "dy": 0.06}}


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
    assert line.text == "Hello there" and set(line.layers) == {"mask", "lock", "hole", "svg", layers.DRAWN}
    erase = layers.layer(line.layers, "erase")
    assert layers.layer(line.layers, "lettering") is None  # (made at the export, from the calls kept)
    drawn = line.layers[layers.DRAWN]
    assert drawn["for"] == layers.made_for("Hello there", style) and drawn["content"] == list(UNIT.box)
    lettering = layerdraw.lettering_layer(drawn)
    for item in (erase, lettering):
        svglayer.check(item["svg"].encode("utf-8"))  # (each through the profile)
    tile, v_u, _c, width, height = layerdraw.stored_tile(erase)
    assert tile.shape == (16, 16) and abs(np.linalg.norm(v_u, axis=1).min() / 10_000 * H - 6.0) < 0.15
    assert "<path" in lettering["svg"] and " C" in lettering["svg"] and "<image" not in lettering["svg"]
    assert lettering["for"] == layers.made_for("Hello there", style)
    # written to a file: the erase, the lettering, the mask
    stores = Stores(CacheStore(settings.cache_dir), AnnotationStore(settings.state_dir / "annotations"),
                    GlossaryStore(tmp_path / "glossary"))
    done = packs.export_translations(stores, "Book", "English", tmp_path / "book.mangamod")
    assert (done.masks, done.layers, done.lettering_fonts_missing) == (1, 2, 0)
    pack = mm.read_bytes(done.path.read_bytes())
    assert pack.layers == 2 and pack.layers_left_out == 0
    (got,) = [r.bubble for p in pack.pages for r in p.regions]
    assert layers.DRAWN not in got.layers and layers.layer(got.layers, "lettering")["svg"] == lettering["svg"]
    assert CacheStore(settings.cache_dir).open("Book", "m", "English").pages[0].bubbles[0].layers == line.layers


def test_every_line_holds_its_mask_in_a_file(settings, monkeypatch, tmp_path):
    """Every line read with this version gets its mask, lock and erase layer in the file, styled or not, framed by hand
    or found; the cache keeps them."""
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
    expected = {"Hello there", "plain", "styled", "framed"}
    assert masked == with_lock == with_erase == expected and done.masks == len(expected)
    kept = CacheStore(settings.cache_dir).open("Book", "m", "English").pages[0].bubbles
    assert all("mask" in b.layers and layers.layer(b.layers, "erase") for b in kept)  # (the cache: every line)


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
    item = layerdraw.lettering_layer(line.layers[layers.DRAWN])  # (the export's, from the calls kept)
    assert item is not None and item["for"] == layers.made_for("Goodbye now", style)


def _reader(settings, monkeypatch, record: dict, text: str = "Hello there", intact: bool = True,
            page: np.ndarray | None = None):
    """The reader's page (*page*, else `_page`) with one line a file brought (its layers *record*), the reading finding
    nothing there."""
    _setup(settings, monkeypatch)
    cache = CacheStore(settings.cache_dir).open("Book", "m", "English")
    line = CachedBubble(box=UNIT.normalize(BOX), text=text, layers=record, origin="import:0123456789ab")
    line.seal = seal_of(line)
    if not intact:
        line.text = "Hello, edited"
    cache.add(CachedPage(UNIT.fingerprint, UNIT.aspect, [line], seq=0))
    ann = BookAnnotations(settings.state_dir / "annotations" / "Book.json", "Book")
    p = _pipeline(settings, cache, ann)
    return p.process(Image.fromarray(_page() if page is None else page), complete=True)


def test_a_line_of_a_file_is_shown_where_its_mask_lies_erased_and_lettered_from_its_layer(settings, monkeypatch,
                                                                                          tmp_path):
    style = RegionStyle.make(erase="inpaint", effects=EFFECTS)
    cache, written = _written(settings, monkeypatch, style)
    record = cache.pages[0].bubbles[0].layers
    mine = np.asarray(written.image)
    reader = tmp_path / "reader"
    settings.state_dir = reader
    lettering = layerdraw.lettering_layer(record[layers.DRAWN])  # (as the export makes it)
    shown = _reader(settings, monkeypatch, {"mask": record["mask"], "lock": record["lock"], "hole": record["hole"],
                                            "svg": [lettering]})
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
    lettering = layerdraw.lettering_layer(record[layers.DRAWN])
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
                 "lettering_item", "lettering_layer", "stored_lines", "tone_lines"):
        monkeypatch.setattr(layerdraw, name, never)
    monkeypatch.setattr(Pipeline, "_layer_erase", never)
    monkeypatch.setattr(Pipeline, "_layer_lettering", never)
    shown = _pipeline(settings, cache, ann).process(Image.fromarray(_page()), complete=True)
    assert [r.translated_text for r in shown.regions] == ["Mine"] and shown.regions[0].layers is None


def test_a_stored_tile_is_refitted_to_the_readers_page_shifted_and_scaled():
    from test_tone import lettering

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


RIM_H, RIM_W = 600, 500
RIM_BOX = (150, 170, 350, 430)


def _rimmed(ground: str, dx: int = 0, dy: int = 0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Black lettering ringed 6 px white on a fine dot tone or on line art, its edges softened, the page moved by
    (*dx*, *dy*): the page, the ring and the strokes (bool)."""
    strokes = np.zeros((RIM_H, RIM_W), np.uint8)
    for i, (word, y) in enumerate((("TASU", 230), ("KEDO", 300), ("NANI", 370))):
        cv2.putText(strokes, word, (175 + 6 * i, y), cv2.FONT_HERSHEY_SIMPLEX, 1.6, 1, 5, cv2.LINE_8)
    ring = cv2.dilate(strokes, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))) > 0
    if ground == "tone":
        page = rgb(halftone(3.0, 30.0, h=RIM_H, w=RIM_W))
    else:
        page = np.full((RIM_H, RIM_W, 3), 245, np.uint8)
        rng = np.random.default_rng(3)
        for _ in range(70):  # (hatching and loose lines)
            a = tuple(int(v) for v in rng.integers(0, [RIM_W, RIM_H]))
            b = (a[0] + int(rng.integers(-200, 200)), a[1] + int(rng.integers(-200, 200)))
            cv2.line(page, a, b, (20, 20, 20), int(rng.integers(1, 3)), cv2.LINE_AA)
    page[ring] = 255
    page[strokes > 0] = 10
    page = cv2.GaussianBlur(page, (3, 3), 0.7)
    m = np.float32([[1, 0, dx], [0, 1, dy]])
    moved = [cv2.warpAffine(x.astype(np.uint8), m, (RIM_W, RIM_H)) > 0 for x in (ring & (strokes == 0), strokes)]
    return cv2.warpAffine(page, m, (RIM_W, RIM_H), borderValue=(255, 255, 255)), moved[0], moved[1]


@pytest.mark.parametrize("ground", ["tone", "art"])
def test_the_file_s_hole_placed_as_its_mask_leaves_nothing_of_a_white_ring(ground):
    """White-ringed lettering on a tone and on line art: the writer's record holds the tight ink as its mask (its
    lock sure) and the hole its erase took, the ring with it; on a reader's page moved by (4, -3) px the mask's
    placement is trusted and moves the hole with it, which leaves nothing of the ring nor of the strokes. Without the
    hole the reader grows the mask into the ground, stopping before lines: the strokes go, part of the ring stays."""
    page, ring, strokes = _rimmed(ground)
    whole = (0, 0, RIM_W, RIM_H)
    record = layerdraw.mask_record(page, manual_region(page, RIM_BOX), whole)
    assert record is not None and record["lock"]["sure"] and record["mask"] != record["hole"]
    mask = layerdraw.placed_mask(record["mask"], whole, whole) > 0.5
    written = layerdraw.placed_mask(record["hole"], whole, whole) > 0.5
    assert not (ring & ~written).any()  # (the hole: the ring with it)
    assert (mask & strokes).sum() > 0.9 * strokes.sum() and mask.sum() < 0.6 * written.sum()  # (the mask: the ink)
    reader, ring, strokes = _rimmed(ground, 4, -3)
    nbox = (RIM_BOX[0] / RIM_W, RIM_BOX[1] / RIM_H, RIM_BOX[2] / RIM_W, RIM_BOX[3] / RIM_H)
    lay = layerdraw.placed(layerdraw.grey(reader), record, nbox, whole, True, "x")
    assert lay.place.trusted and lay.place.used and not lay.grow
    hole = lay.frame_hole(reader.shape)
    assert not (ring & ~hole).any() and not (strokes & ~hole).any()
    moved = np.roll(written, (-3, 4), axis=(0, 1))
    assert (hole & moved).sum() / (hole | moved).sum() > 0.95  # (the writer's hole, moved as the page was)
    bare = layerdraw.placed(layerdraw.grey(reader), {k: v for k, v in record.items() if k != "hole"}, nbox, whole,
                            True, "x")
    assert bare.grow and bare.place.used
    grown = layerdraw.grown_hole(reader, bare.frame_hole(reader.shape), 1.0)
    assert not (strokes & ~grown).any() and (ring & ~grown).sum() > 100


LINES = (((60, 120), (340, 380), 10, 2), ((330, 90), (90, 420), 25, 1))  # (from, to, grey, width) across the tone
HOLE = (140, 180, 260, 310)


def _lined() -> np.ndarray:
    """The dot screentone with two lines drawn across it, through `HOLE` and `BOX`."""
    page = rgb(halftone(6.0, 30.0, h=H, w=W))
    for a, b, g, width in LINES:
        cv2.line(page, a, b, (g, g, g), width, cv2.LINE_AA)
    return page


def _on_lines(hole: np.ndarray) -> np.ndarray:
    m = np.zeros((H, W), np.uint8)
    for a, b, _g, width in LINES:
        cv2.line(m, a, b, 1, width)
    return (m > 0) & hole


def test_lines_an_erase_drew_on_a_tone_ride_over_the_tile_and_hold_nothing_outside_the_hole():
    """Round 3's lines over a tone: the lines inside a hole the erase drew again are kept as outlines over the tile's
    pattern in the erase layer, nothing of them outside the hole; the reader's tile with them drawn over it is dark on
    the lines and unchanged off them; a tone without lines through the hole keeps the tile alone."""
    page = _lined()
    hole = np.zeros((H, W), bool)
    hole[HOLE[1]:HOLE[3], HOLE[0]:HOLE[2]] = True
    got = tone.ring_tile(page, hole, 1.0)
    assert got is not None
    local, (x0, y0, _x1, _y1), _taken = got
    found = tone.Tile(local.tile, local.v, local.c + np.array([x0, y0], np.float64), local.conf, local.r2_out)
    lines = layerdraw.tone_lines(page, hole, found, 1.0)  # (as if the inpainting drew the page again)
    assert lines is not None
    content = (0, 0, W, H)
    item = layerdraw.erase_item(found, HOLE, content, lines)
    svglayer.check(item["svg"].encode("utf-8"))
    assert layerdraw.stored_tile(item) is not None  # (the tile, as before)
    only = layerdraw.stored_lines(item)
    assert only is not None and "url(#p0)" not in only["svg"] and "<path" in only["svg"]
    box = layerdraw.box_px(only["box"], content)
    blank = np.full((H, W, 3), 255, np.uint8)
    assert layerdraw.draw_item(blank, only, box)
    ink = blank.min(axis=2) < 200
    assert ink.any() and not (ink & ~tone.grow(hole, 1)).any()  # (nothing of the page round the hole)
    # the reader: its own tile in the hole, then the file's lines over it
    reader = page.copy()
    reader[hole] = 15
    assert tone.fill(reader, hole, 1.0)
    tiled = reader.copy()
    assert layerdraw.draw_item(reader, only, box, hole)
    on = _on_lines(hole)
    assert reader[on].mean() < tiled[on].mean() - 80 and reader[on].mean() < page[on].mean() + 40
    off = hole & ~tone.grow(on, 3)
    assert np.abs(reader[off].astype(int) - tiled[off]).mean() < 1.0
    assert (reader[~hole] == tiled[~hole]).all()
    assert layerdraw.tone_lines(rgb(halftone(6.0, 30.0, h=H, w=W)), hole, found, 1.0) is None
    assert layerdraw.stored_lines(layerdraw.erase_item(found, HOLE, content)) is None


class _Redraw(artwork.ArtEraser):
    """The model's fill stood in for: the hole drawn again as the page was before its lettering (`_lined`)."""

    def __init__(self, models_dir):
        super().__init__(models_dir, "on")
        self.drawn = 0

    def fill_hole(self, image, region, hole):
        image[hole] = _lined()[hole]
        self.drawn += 1
        return "filled"


@pytest.mark.parametrize("trusted", [True, False])
def test_the_persons_inpainting_on_a_tone_keeps_its_lines_and_the_reader_draws_them_over_its_tile(settings,
                                                                                                    monkeypatch,
                                                                                                    tmp_path, trusted):
    """The person's own erase "inpaint" on a sure tone: the erase layer keeps the tile from the ground round the hole
    and the lines the inpainting drew in it (`Pipeline._keep_redrawn_tone`); on the reader's page the file's lines are
    drawn over the reader's own tile where the mask's placement is trusted (`_layer_lines`), else the tile alone."""
    _setup(settings, monkeypatch)
    page = _lined()
    for x in (165, 195, 225):
        page[205:275, x:x + 6] = 15  # (lettering over the lines)
    cache = CacheStore(settings.cache_dir).open("Book", "m", "English")
    ann = BookAnnotations(settings.state_dir / "annotations" / "Book.json", "Book")
    nbox = UNIT.normalize(BOX)
    ann.add_box(UNIT.fingerprint, UNIT.aspect, nbox, "add")
    ann.page(UNIT.fingerprint, UNIT.aspect).set_note(nbox, style=RegionStyle.make(erase="inpaint"))
    ann.save()
    p = _pipeline(settings, cache, ann)
    p.art_eraser = _Redraw(tmp_path / "models")
    p.process(Image.fromarray(page), complete=True)
    assert p.art_eraser.drawn == 1
    (line,) = cache.pages[0].bubbles
    erase = layers.layer(line.layers, "erase")
    assert layerdraw.stored_tile(erase) is not None and layerdraw.stored_lines(erase) is not None
    record = {"mask": line.layers["mask"], "lock": line.layers["lock"], "hole": line.layers["hole"], "svg": [erase]}
    real_placement, real_draw = layerdraw.placement, layerdraw.draw_item

    def placement(*a, **k):
        got = real_placement(*a, **k)
        got[0].trusted = trusted
        return got

    drawn: list[dict] = []
    monkeypatch.setattr(layerdraw, "placement", placement)
    monkeypatch.setattr(layerdraw, "draw_item", lambda *a, **k: drawn.append(a[1]) or real_draw(*a, **k))
    settings.state_dir = tmp_path / "reader"
    shown = _reader(settings, monkeypatch, record, text=".", page=page)  # (its lettering, whatever font this computer
    (r,) = shown.regions  # has, covers next to nothing of the lines measured below)
    assert r.kind == "cached" and r.layers.place.trusted is trusted
    assert any("url(#p0)" not in i["svg"] and i["role"] == "erase" for i in drawn) is trusted
    out = np.asarray(shown.image)
    on = _on_lines(r.layers.frame_hole(out.shape)) & ~tone.grow(page.min(axis=2) < 20, 2)
    assert on.sum() > 20
    assert bool(out[on].mean() < 120) is trusted  # (the lines over the tile: about 100; the tile alone: about 140)
