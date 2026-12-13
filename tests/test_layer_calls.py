"""The calls that draw a line's drawn lettering (`layers.DRAWN`, `Pipeline._set_text`, `Pipeline._keep_layers`) kept
whenever the page letters the line and the calls kept are missing or were drawn for another text or formatting, not
only right after the region editor: a page shown from the cache with a formatting set in an earlier session, the
formatting pasted on the page on show (Format > Paste format) or on every region of a kind on pages not shown, a line
kept by a version before the layers, calls kept for another text or formatting, a paragraph the page draws from its
cached box (no detection's: given its formatting as a detection is, `Pipeline._note_at`); nothing saved where the calls
kept fit; and the export counts a line formatted as drawn that has none for its text and formatting
(`packs.Exported.lettering_not_kept`, said in the window: `pack_dialogs.LETTERING_NOT_KEPT`)."""

from __future__ import annotations

import numpy as np
import pytest
from helpers import FakeOcr
from PIL import Image
from test_layer_pages import BOX, EFFECTS, UNIT, _page, _pipeline, _setup
from test_page_units import StandInDetector

from taslation import layers, mangamod as mm, packs
from taslation.annotations import AnnotationStore, BookAnnotations, GlossaryStore, RegionStyle
from taslation.cache import CacheStore, CachedBubble, CachedPage
from taslation.pipeline import Pipeline
from taslation.rename import Stores
from taslation.translate import DictTranslator
from taslation.ui import formats
from taslation.ui.dialogs import pack_dialogs

STYLE = RegionStyle.make(effects=EFFECTS)
OTHER = RegionStyle.make(effects={"v": 1, "strokes": [{"colour": "#000000", "width": 0.2}]})


def _plain_page(settings, monkeypatch) -> None:
    """The page read once with its one region drawn by hand, no formatting: its line kept without calls."""
    _setup(settings, monkeypatch)
    cache = CacheStore(settings.cache_dir).open("Book", "m", "English")
    ann = BookAnnotations(settings.state_dir / "annotations" / "Book.json", "Book")
    ann.add_box(UNIT.fingerprint, UNIT.aspect, UNIT.normalize(BOX), "add")
    ann.save()
    _pipeline(settings, cache, ann).process(Image.fromarray(_page()), complete=True)
    assert layers.DRAWN not in (_line(settings).layers or {})


def _styled_later(settings, style: RegionStyle = STYLE) -> None:
    """The region formatted in the annotations file, as the region editor of another session saves it."""
    ann = BookAnnotations.load(settings.state_dir / "annotations" / "Book.json")
    ann.page(UNIT.fingerprint, UNIT.aspect).set_style(UNIT.normalize(BOX), style)
    ann.save()


def _session(settings) -> tuple[Pipeline, object]:
    """A new session on the stores as they are on disk: its pipeline, its cache."""
    cache = CacheStore(settings.cache_dir).open("Book", "m", "English")
    return _pipeline(settings, cache, BookAnnotations.load(settings.state_dir / "annotations" / "Book.json")), cache


def _line(settings) -> CachedBubble:
    """The page's one line as the cache file on disk has it."""
    (line,) = CacheStore(settings.cache_dir).open("Book", "m", "English").pages[0].bubbles
    return line


def _export(settings, tmp_path) -> packs.Exported:
    stores = Stores(CacheStore(settings.cache_dir), AnnotationStore(settings.state_dir / "annotations"),
                    GlossaryStore(tmp_path / "glossary"))
    return packs.export_translations(stores, "Book", "English", tmp_path / "book.mangamod")


def _lettering_layers(done: packs.Exported) -> int:
    pack = mm.read_bytes(done.path.read_bytes())
    return sum(1 for p in pack.pages for r in p.regions if r.bubble is not None
               and layers.layer(r.bubble.layers, "lettering") is not None)


def _kept_for(settings, style: RegionStyle = STYLE) -> bool:
    line = _line(settings)
    drawn = (line.layers or {}).get(layers.DRAWN)
    return drawn is not None and drawn["for"] == layers.made_for(line.text, style)


def test_a_formatting_set_in_an_earlier_session_gets_its_calls_when_the_page_is_shown_from_the_cache(
        settings, monkeypatch, tmp_path):
    _plain_page(settings, monkeypatch)
    _styled_later(settings)
    done = _export(settings, tmp_path)  # (the page not shown since: no lettering layer, and the export says why)
    assert done.lettering_not_kept == 1 and _lettering_layers(done) == 0
    p, _cache = _session(settings)
    result = p.process(Image.fromarray(_page()))  # (a reader's showing, every line from the cache)
    assert [r.from_cache for r in result.regions] == [True] and result.regions[0].style == STYLE
    assert _kept_for(settings)
    done = _export(settings, tmp_path)
    assert done.lettering_not_kept == 0 and _lettering_layers(done) == 1


@pytest.mark.parametrize("kept", ["a version before layers", "no calls", "another text", "another formatting"])
def test_calls_missing_or_drawn_for_another_line_are_kept_anew_when_the_page_letters_it(settings, monkeypatch,
                                                                                         tmp_path, kept):
    _plain_page(settings, monkeypatch)
    _styled_later(settings)
    p, cache = _session(settings)
    p.process(Image.fromarray(_page()))
    (line,) = cache.pages[0].bubbles
    if kept == "a version before layers":
        line.layers = None
    elif kept == "no calls":
        line.layers = layers.with_drawn(line.layers, None)
    else:
        made = layers.made_for("Another line", STYLE) if kept == "another text" else layers.made_for(line.text, OTHER)
        line.layers = {**line.layers, layers.DRAWN: {**line.layers[layers.DRAWN], "for": made}}
    cache.save()
    assert not _kept_for(settings) and _export(settings, tmp_path).lettering_not_kept == 1
    p, _cache = _session(settings)
    p.process(Image.fromarray(_page()))
    assert _kept_for(settings) and _export(settings, tmp_path).lettering_not_kept == 0


def test_paste_format_keeps_the_calls_of_the_page_on_show(settings, monkeypatch):
    """Format > Paste format: the style set on the region on show and the page lettered again
    (`ui.formats._paste_styles`' job)."""
    _plain_page(settings, monkeypatch)
    p, _cache = _session(settings)
    result = p.process(Image.fromarray(_page()))
    (r,) = result.regions
    assert p.set_region_style(result, r, STYLE)
    p.rerender(result)
    assert _kept_for(settings)


def test_a_formatting_pasted_on_every_region_of_a_kind_gets_its_calls_when_a_page_not_shown_is_shown(
        settings, monkeypatch, tmp_path):
    """Format > Paste format on every region of this kind...: a page not on show then gets the style in the
    annotations alone; its next showing keeps the calls."""
    _plain_page(settings, monkeypatch)
    p, cache = _session(settings)
    spots = formats.book_spots(p.annotations, cache, [""], STYLE, {}, settings.match_min_iou)
    assert [len(boxes) for _f, _a, boxes in spots] == [1]
    formats.style_spots(p.annotations, spots, STYLE, settings.match_min_iou)
    p.annotations.save()
    assert not _kept_for(settings) and _export(settings, tmp_path).lettering_not_kept == 1
    p, _cache = _session(settings)
    p.process(Image.fromarray(_page()))
    assert _kept_for(settings) and _export(settings, tmp_path).lettering_not_kept == 0


def test_a_paragraph_drawn_from_its_cached_box_gets_its_formatting_and_its_calls(settings, monkeypatch):
    """A paragraph the reading joined is drawn from its cached box, never a detection's: it takes the person's facts and
    formatting at that box (as a detection does), so its lettering is formatted and its calls kept."""
    _setup(settings, monkeypatch)
    cache = CacheStore(settings.cache_dir).open("Book", "m", "English")
    box = UNIT.normalize((100, 100, 300, 220))
    cache.add(CachedPage(fingerprint=UNIT.fingerprint, aspect=UNIT.aspect, seq=-1,
                         bubbles=[CachedBubble(box=box, text="A paragraph of prose", joined=True)]))
    cache.save()
    ann = BookAnnotations(settings.state_dir / "annotations" / "Book.json", "Book")
    ann.page(UNIT.fingerprint, UNIT.aspect).set_note(box, kind="thought", style=STYLE)
    ann.save()
    p = Pipeline(settings, ocr=FakeOcr(), translator=DictTranslator({}, default="x"), cache=cache, annotations=ann,
                 detector=StandInDetector(()))
    (r,) = p.process(Image.fromarray(np.full((500, 400, 3), 255, np.uint8))).regions
    assert r.joined and r.style == STYLE and r.tag == "thought"
    (line,) = CacheStore(settings.cache_dir).open("Book", "m", "English").pages[0].bubbles
    assert line.layers[layers.DRAWN]["for"] == layers.made_for("A paragraph of prose", STYLE)


def test_a_showing_whose_calls_fit_saves_nothing(settings, monkeypatch):
    _plain_page(settings, monkeypatch)
    _styled_later(settings)
    p, _cache = _session(settings)
    p.process(Image.fromarray(_page()))
    kept = _line(settings).layers
    saves = []
    p, _cache = _session(settings)
    real = p._save_page
    monkeypatch.setattr(p, "_save_page", lambda *a, **k: (saves.append(a), real(*a, **k)))
    p.process(Image.fromarray(_page()))
    assert saves == [] and _line(settings).layers == kept


def test_the_export_takes_calls_drawn_with_a_font_named_by_a_path(settings, monkeypatch, tmp_path):
    """A font the person named by a file's path is written by its family alone (`packs._plain_note`); the calls kept
    are those of the formatting as the person has it, and go into the file."""
    style = RegionStyle.make(effects=EFFECTS, font="C:/nowhere/Lettering Face.ttf")
    _plain_page(settings, monkeypatch)
    _styled_later(settings, style)
    p, _cache = _session(settings)
    p.process(Image.fromarray(_page()))
    assert _kept_for(settings, style)
    done = _export(settings, tmp_path)
    assert done.fonts_left_out == 1 and done.lettering_not_kept == 0 and _lettering_layers(done) == 1


def test_the_window_says_how_many_lines_went_without_their_lettering(settings, monkeypatch, tmp_path):
    from taslation import i18n

    _plain_page(settings, monkeypatch)
    _styled_later(settings)
    done = _export(settings, tmp_path)
    said = pack_dialogs.exported_lines(done, "Book", "English", "book.mangamod")
    assert said[1] == pack_dialogs.LETTERING_NOT_KEPT.format(n=1)
    i18n.set_language("ja")
    try:
        assert "1 行" in pack_dialogs.exported_lines(done, "Book", "English", "book.mangamod")[1]
    finally:
        i18n.set_language("en")
    done.lettering_not_kept = 0
    assert len(pack_dialogs.exported_lines(done, "Book", "English", "book.mangamod")) == 1
