"""A line's layers (`taslation.layers`): the tight lettering mask and its lock, the hole the erase took, and the SVG
layers, kept with the line in the cache, written to a translation file (``erase.mask``, ``erase.hole`` and
``layers/...`` entries) and read back from it, each layer checked against the SVG profile on the way in; and the mask,
lock and hole recorded when a page's lines are stored (`render.layerdraw.mask_record`)."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from taslation import fingerprint, layers, mangamod as mm, packs, svglayer
from taslation.annotations import AnnotationStore, BookAnnotations, GlossaryStore, RegionStyle
from taslation.cache import CacheStore, CachedBubble, CachedPage, TextEdit, seal_of
from taslation.fingerprint import PageUnit
from helpers import FakeOcr
from taslation.pipeline import Pipeline, manual_region
from taslation.render import layerdraw, own_erase, register
from taslation.rename import Stores
from taslation.translate import DictTranslator
from taslation.translate.models import PLAMO

BOOK = "Lantern Quay 1"
FP_A, FP_B = "a" * 80, "b" * 80
BOX_1, BOX_2 = (0.1, 0.1, 0.3, 0.2), (0.4, 0.1, 0.6, 0.2)


def _svg(colour: str = "#000000") -> str:
    square = ((0.0, 0.0), (100.0, 0.0), (100.0, 100.0), (0.0, 100.0))
    return svglayer.to_svg(200, 100, [svglayer.Outline(contours=(square,), paint=colour)]).decode("utf-8")


MASK = [[[1000, 1000], [3000, 1000], [3000, 2000], [1000, 2000]], [[1200, 1200], [1500, 1200], [1500, 1500]]]
LOCK = {"shift": [3, -2], "scale": 1.0, "sure": True, "height": 1170}
HOLE = [[[950, 950], [3050, 950], [3050, 2050], [950, 2050]]]


def _record(text: str = "Hello", style: RegionStyle | None = None, erase: bool = True) -> dict:
    items = [{"role": "lettering", "box": [1000, 1000, 3000, 2000], "svg": _svg(),
              "for": layers.made_for(text, style)}]
    if erase:
        items.insert(0, {"role": "erase", "box": [900, 900, 3100, 2100], "svg": _svg("#808080")})
    return {"mask": MASK, "lock": LOCK, "hole": HOLE, "svg": items}


# --- the record ---------------------------------------------------------------------------------------------------

def test_a_record_is_kept_as_it_is_and_one_of_another_shape_is_dropped_whole():
    assert layers.checked(_record()) == _record()
    assert layers.checked({"lock": LOCK}) is None  # (a lock alone places nothing)
    assert layers.checked({"hole": HOLE, "lock": LOCK}) == {"hole": HOLE}  # (a hole alone: placed by the box)
    assert layers.checked({"mask": MASK, "hole": [[[0, 0], [1, 1]]]}) == {"mask": MASK}
    assert layers.checked({"mask": [[[0, 0], [1, 1]]]}) is None  # (an outline of two points is none)
    too_many = [[[i, 0], [i, 1], [i + 1, 1]] for i in range(layers.MAX_MASK_POINTS // 3 + 1)]
    assert layers.checked({"mask": too_many}) is None
    assert layers.checked({"mask": MASK, "lock": {**LOCK, "scale": 1.5}}) is None
    assert layers.checked({"svg": [{"role": "filter", "box": [0, 0, 1, 1], "svg": _svg()}]}) is None
    twice = layers.checked({"svg": [{"role": "erase", "box": [0, 0, 5, 5], "svg": "a"},
                                    {"role": "erase", "box": [0, 0, 9, 9], "svg": "b"}]})
    assert twice == {"svg": [{"role": "erase", "box": [0, 0, 5, 5], "svg": "a"}]}


def test_a_line_keeps_its_layers_through_the_cache_and_its_seal_covers_them():
    line = CachedBubble(box=BOX_1, text="Hello", layers=_record())
    again = CachedBubble.from_json(line.to_json())
    assert again.layers == _record() and again == line
    assert seal_of(line) != seal_of(CachedBubble(box=BOX_1, text="Hello"))
    assert CachedBubble.from_json({**line.to_json(), "layers": {"mask": "x"}}).layers is None
    assert "layers" not in CachedBubble(box=BOX_1, text="Hello").to_json()


# --- the file -----------------------------------------------------------------------------------------------------

def _stores(root: Path) -> Stores:
    return Stores(CacheStore(root / "cache"), AnnotationStore(root / "annotations"), GlossaryStore(root / "glossary"))


def _state(root: Path, record: dict | None = None) -> Stores:
    a = _stores(root)
    cache = a.cache.open(BOOK, PLAMO.id, "English")
    cache.add(CachedPage(FP_A, 0.71, [CachedBubble(box=BOX_1, text="Hello", layers=record or _record()),
                                      CachedBubble(box=BOX_2, text="Plain")], seq=0))
    cache.save()
    return a


def _export(tmp_path: Path, record: dict | None = None) -> tuple[Stores, packs.Exported]:
    a = _state(tmp_path / "a", record)
    return a, packs.export_translations(a, BOOK, "English", tmp_path / "book.mangamod")


def test_an_export_holds_the_mask_its_lock_and_one_entry_a_layer(tmp_path):
    _a, done = _export(tmp_path)
    assert (done.masks, done.layers, done.layers_left_out) == (1, 2, 0)
    with zipfile.ZipFile(done.path) as archive:
        names = archive.namelist()
        page = mm.json.loads(archive.read("pages/0001.json"))
        assert archive.read("layers/0001/r1-lettering.svg").decode("utf-8") == _svg()
    assert names == ["mimetype", "manifest.json", "pages/0001.json", "layers/0001/r1-erase.svg",
                     "layers/0001/r1-lettering.svg"]
    first = next(r for r in page["regions"] if r["id"] == "r1")
    assert first["erase"]["mask"] == {"shapes": MASK, "lock": LOCK} and first["erase"]["hole"] == {"shapes": HOLE}
    assert first["layers"] == [{"role": "erase", "box": [900, 900, 3100, 2100], "src": "layers/0001/r1-erase.svg"},
                               {"role": "lettering", "box": [1000, 1000, 3000, 2000],
                                "src": "layers/0001/r1-lettering.svg"}]
    assert "layers" not in str(first.get(mm.X, {}))  # (never in TASlation's own member)
    second = next(r for r in page["regions"] if r["id"] == "r2")
    assert "layers" not in second and not {"mask", "hole"} & set(second.get("erase", {}))


def test_an_import_takes_the_layers_with_the_line_and_taking_it_back_takes_them_away(tmp_path):
    _a, done = _export(tmp_path)
    pack = packs.open_pack(done.path)
    info = packs.summary(pack, check_fonts=False)
    assert (info.layers, info.layers_left_out) == (2, 0)
    b = _stores(tmp_path / "b")
    mine = b.cache.open(BOOK, PLAMO.id, "English")
    mine.add(CachedPage(FP_A, 0.71, [CachedBubble(box=BOX_1, text="Mine")], seq=0))
    mine.save()
    before = [mm.line_json(x) for x in b.cache.open(BOOK, "", "English").pages[0].bubbles]
    packs.apply_translations(b, pack, BOOK)
    line = next(x for x in b.cache.open(BOOK, "", "English").pages[0].bubbles if tuple(x.box) == BOX_1)
    assert line.layers == _record() and line.origin.startswith("import:") and line.seal == seal_of(line)
    packs.take_back(b, BOOK, "English", pack.id)
    after = [mm.line_json(x) for x in b.cache.open(BOOK, "", "English").pages[0].bubbles]
    assert after == before and all(x.layers is None for x in b.cache.open(BOOK, "", "English").pages[0].bubbles)


def test_a_layer_drawn_for_another_text_is_left_out_of_a_file_made_after_an_edit(tmp_path):
    a = _state(tmp_path / "a")
    cache = a.cache.open(BOOK, "", "English")
    assert cache.put_texts([TextEdit(FP_A, BOX_1, "Hello", "Hello there")])
    cache.save()
    done = packs.export_translations(a, BOOK, "English", tmp_path / "book.mangamod")
    assert done.layers == 1  # the erase stays: it is of the page, not of the line
    with zipfile.ZipFile(done.path) as archive:
        assert "layers/0001/r1-lettering.svg" not in archive.namelist()


def _rewritten(data: bytes, change: dict[str, bytes | None]) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(out, "w") as dst:
        for info in src.infolist():
            raw = change.get(info.filename, src.read(info.filename))
            if raw is not None:
                dst.writestr(info, raw, compress_type=info.compress_type)
    return out.getvalue()


@pytest.mark.parametrize("bad", [
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><script>alert(1)</script></svg>',
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><image href="https://example.com/a.png"/></svg>',
    b"\xff\xfe<\x00s\x00",
    None,  # (no such entry)
])
def test_a_layer_the_profile_refuses_is_left_out_and_counted_and_the_rest_taken(tmp_path, bad):
    _a, done = _export(tmp_path)
    data = _rewritten(done.path.read_bytes(), {"layers/0001/r1-erase.svg": bad})
    pack = mm.read_bytes(data)
    assert pack.layers_left_out == 1 and pack.layers == 1
    line = pack.pages[0].regions[0].bubble
    assert line.text == "Hello" and [i["role"] for i in line.layers["svg"]] == ["lettering"]
    assert line.layers["mask"] == MASK


def test_a_reference_of_another_shape_leaves_out_the_layer_and_keeps_the_region(tmp_path):
    _a, done = _export(tmp_path)
    data = done.path.read_bytes()
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        page = mm.json.loads(archive.read("pages/0001.json"))
    page["regions"][0]["layers"][0]["src"] = "../../evil.svg"
    page["regions"][0]["layers"][1]["role"] = "filter"
    pack = mm.read_bytes(_rewritten(data, {"pages/0001.json": mm.json.dumps(page).encode()}))
    assert pack.layers_left_out == 2 and pack.layers == 0 and pack.lines == 2
    assert pack.pages[0].regions[0].bubble.layers == {"mask": MASK, "lock": LOCK, "hole": HOLE}


def test_a_mask_past_the_caps_only_bounds_its_region(tmp_path):
    big = [[[i, 0], [i + 1, 0], [i + 1, 1]] for i in range(layers.MAX_MASK_POINTS // 3 + 1)]
    _a, done = _export(tmp_path)
    data = done.path.read_bytes()
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        page = mm.json.loads(archive.read("pages/0001.json"))
    page["regions"][0]["erase"]["mask"] = {"shapes": big[:1000], "lock": LOCK}
    page["regions"][0].pop(mm.X, None)
    pack = mm.read_bytes(_rewritten(data, {"pages/0001.json": mm.json.dumps(page).encode()}))
    line = pack.pages[0].regions[0].bubble
    assert line.layers is not None and line.layers["mask"] == big[:1000]  # (3000 points: within the cap)
    page["regions"][0]["erase"]["mask"]["shapes"] = [[[0, 0], [1, 0], [1, 1]] * 7] * 1000
    pack = mm.read_bytes(_rewritten(data, {"pages/0001.json": mm.json.dumps(page).encode()}))
    assert "mask" not in (pack.pages[0].regions[0].bubble.layers or {})  # (21,000 points: left out)
    page["regions"][0]["erase"]["hole"] = {"shapes": [[[0, 0], [1, 0], [1, 1]] * 7] * 1000}
    page["regions"][0]["erase"]["mask"]["shapes"] = big[:1000]
    pack = mm.read_bytes(_rewritten(data, {"pages/0001.json": mm.json.dumps(page).encode()}))
    got = pack.pages[0].regions[0].bubble.layers
    assert got["mask"] == big[:1000] and "hole" not in got  # (a hole past the caps: left out, the mask kept)
    page["regions"][0]["erase"]["mask"]["shapes"] = [[[0, 0], [1, 0], [1, 1]]] * 1001
    with pytest.raises(mm.PackError):  # (more outlines than the format takes: damaged, as before)
        mm.read_bytes(_rewritten(data, {"pages/0001.json": mm.json.dumps(page).encode()}))


def test_layers_past_the_entry_cap_are_left_out_of_an_export_and_counted(tmp_path, monkeypatch):
    monkeypatch.setattr(mm, "MAX_ENTRIES", 5)  # (mimetype, manifest, one page: room for two layers)
    a = _stores(tmp_path / "a")
    cache = a.cache.open(BOOK, PLAMO.id, "English")
    cache.add(CachedPage(FP_A, 0.71, [CachedBubble(box=BOX_1, text="Hello", layers=_record()),
                                      CachedBubble(box=BOX_2, text="Hello", layers=_record())], seq=0))
    cache.save()
    done = packs.export_translations(a, BOOK, "English", tmp_path / "book.mangamod")
    assert (done.layers, done.layers_left_out) == (2, 2)
    assert mm.read_bytes(done.path.read_bytes()).layers == 2


# --- the mask recorded when a page's lines are stored -------------------------------------------------------------

def _lettered(h: int = 500, w: int = 400) -> np.ndarray:
    page = np.full((h, w, 3), 255, np.uint8)
    for i, x in enumerate(range(150, 250, 20)):
        page[200 + 4 * i:280 - 3 * i, x:x + 8] = 0
        page[230:238, x - 4:x + 12] = 0
    return page


def _iou(a: np.ndarray, b: np.ndarray) -> float:
    return float((a & b).sum() / (a | b).sum())


def test_the_mask_is_the_lettering_s_ink_and_the_hole_the_erase_s_in_page_units_with_the_writers_lock():
    """The mask: the lettering's ink, tight (its lock made on it); the hole: the outline of what the program's erase
    takes, wider; both in the file's units, within their tolerance. Light lettering in a dark region: its light ink.
    Lettering lighter than the ink's level: the mask is the hole."""
    page = _lettered()
    r = manual_region(page, (130, 180, 280, 300))
    record = layerdraw.mask_record(page, r, (0, 0, 400, 500))
    assert record is not None and set(record) == {"mask", "lock", "hole"} and record["lock"]["height"] == 500
    whole = (0, 0, 400, 500)
    cov = layerdraw.placed_mask(record["mask"], whole, whole)
    ink = page.max(axis=2) < 128
    assert cov[ink].min() > 0.4 and _iou(cov > 0.5, ink) > 0.95  # every stroke inside, tight round them ...
    hole = own_erase.lettering_hole(page, r)
    erased = layerdraw.placed_mask(record["hole"], whole, whole) > 0.5
    assert _iou(erased, hole) > 0.97 and erased.sum() > 1.2 * ink.sum()  # ... the hole the program's erase takes
    assert not (cov[:170] > 0).any() and not (cov[:, :130] > 0).any()
    # placed on the page as it was, the reader's registration changes nothing
    placed, _cov, _crop = layerdraw.placement(layerdraw.grey(page), record, r_box(r, page))
    assert not placed.used and np.allclose(placed.matrix, register.IDENTITY)
    negative = 255 - page
    light = layerdraw.mask_record(negative, manual_region(negative, (130, 180, 280, 300)), whole, dark=True)
    assert light is not None and _iou(layerdraw.placed_mask(light["mask"], whole, whole) > 0.5, ink) > 0.95
    grey = np.where(page < 128, 150, 255).astype(np.uint8)
    pale = layerdraw.mask_record(grey, manual_region(grey, (130, 180, 280, 300)), whole, dark_threshold=180)
    assert pale is not None and pale["mask"] == pale["hole"]


def r_box(r, page) -> tuple[float, float, float, float]:
    h, w = page.shape[:2]
    return r.x0 / w, r.y0 / h, r.x1 / w, r.y1 / h


def test_a_page_s_lines_are_stored_with_their_mask(settings, monkeypatch):
    settings.detect_dark_bubbles = settings.detect_text_blocks = False
    unit = PageUnit((0, 0, 400, 500), "5b" * 40, 0)
    monkeypatch.setattr(fingerprint, "analyze", lambda rgb, margins=(0, 0, 0, 0), **_k: [
        PageUnit(unit.box, unit.fingerprint, unit.index)])
    cache = CacheStore(settings.cache_dir).open("Book", "m")
    ann = BookAnnotations(settings.state_dir / "annotations" / "Book.json", "Book")
    p = Pipeline(settings, ocr=FakeOcr(), translator=DictTranslator({}, default="ok"), cache=cache, annotations=ann)
    ann.add_box(unit.fingerprint, unit.aspect, unit.normalize((130, 180, 280, 300)), "add")
    p.process(Image.fromarray(_lettered()), complete=True)
    (line,) = cache.pages[0].bubbles
    assert line.text == "ok" and line.layers is not None
    assert set(line.layers) == {"mask", "lock", "hole"} and line.layers["lock"]["height"] == 500
    xs = [x for s in line.layers["mask"] for x, _y in s]
    assert 130 / 400 * 10_000 <= min(xs) and max(xs) <= 280 / 400 * 10_000
