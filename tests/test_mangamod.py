"""The mangamod format (`taslation/mangamod.py`): a region as TASlation keeps it goes into the format's own fields and
comes back exactly through ``x-taslation``; a file another program wrote, with the format's fields alone, reads into
what they say; unknown kinds and fields are ignored; and every file the reader refuses is refused with a sentence,
before anything is built from it. Invented names and lines only; no page of a book."""
from __future__ import annotations

import io
import json
import zipfile

import pytest

from taslation import mangamod as mm
from taslation.annotations import (
    ERASE_ONLY, CharacterSheet, Glossary, LetteringStyle, RegionNote, RegionStyle, effects_of,
)
from taslation.cache import CachedBubble
from taslation.render.effects import PRESETS

FP_A, FP_B = "a" * 80, "b" * 80
MANIFEST = {"format": "mangamod", "version": "1.0", "kind": "translation",
            "work": {"series": "Lantern Quay", "volume": "1"}, "translation": {"language": "en"}}


def _zip(entries, *, mime: bytes = mm.MIMETYPE.encode(), first: str = "mimetype", mime_stored: bool = True) -> bytes:
    """An archive with *entries* (name -> bytes or JSON), its mimetype entry first unless told otherwise."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        items = list(entries.items())
        if first == "mimetype":
            info = zipfile.ZipInfo("mimetype")
            info.compress_type = zipfile.ZIP_STORED if mime_stored else zipfile.ZIP_DEFLATED
            archive.writestr(info, mime)
        for name, value in items:
            data = value if isinstance(value, bytes) else json.dumps(value).encode()
            archive.writestr(zipfile.ZipInfo(name), data, compress_type=zipfile.ZIP_DEFLATED)
        if first != "mimetype":
            archive.writestr(zipfile.ZipInfo("mimetype"), mime, compress_type=zipfile.ZIP_STORED)
    return buffer.getvalue()


def _page(*regions, fp: str = FP_A, **more):
    return {"fingerprints": [fp], "aspect": 0.71, "regions": list(regions), **more}


def _region(text="Hello", box=(1000, 1000, 3000, 2000), **more):
    return {"id": "r1", "text": [{"t": text}] if isinstance(text, str) else text, "placement": {"box": list(box)},
            **more}


def _file(*pages, manifest=None, extra=None) -> bytes:
    entries = {"manifest.json": manifest or MANIFEST}
    entries.update({f"pages/{i:04d}.json": p for i, p in enumerate(pages, 1)})
    entries.update(extra or {})
    return _zip(entries)


# --- one region, both ways ----------------------------------------------------------------------------------------

REGIONS = [
    mm.Region(box=(0.1, 0.1, 0.3, 0.2), bubble=CachedBubble(
        box=(0.1, 0.1, 0.3, 0.2), text="I said *no*!", poly=[(0.1, 0.1), (0.3, 0.1), (0.3, 0.2)], edited=True,
        flags=["rendering"], note="a pun", angle=3.5, large=(7, 11, 1.5))),
    mm.Region(box=(0.4, 0.1, 0.6, 0.2), bubble=CachedBubble(box=(0.4, 0.1, 0.6, 0.2), text="BOOM", sfx=True,
                                                            kept="colour", hand=True),
              note=RegionNote(box=(0.4, 0.1, 0.6, 0.21), speaker="\ue000woman", kind="shout", continues=True,
                              note="angry", subject="you",
                              style=RegionStyle(align="left", font="Comic Neue", size=30, bold=True, italic=False,
                                                letter_spacing=2, slant=-12.0, direction="stacked", colour="#123456",
                                                outline=True))),
    mm.Region(box=(0.7, 0.7, 0.8, 0.8), note=RegionNote(box=(0.7, 0.7, 0.8, 0.8), kind=ERASE_ONLY),
              added=(0.7, 0.7, 0.8, 0.8)),
    mm.Region(box=(0.2, 0.5, 0.4, 0.6), added=(0.2, 0.5, 0.4, 0.6)),  # a region drawn by hand, not read yet
    mm.Region(box=(0.5, 0.5, 0.6, 0.7), note=RegionNote(box=(0.5, 0.5, 0.6, 0.7), speaker="Hanako", kind="thought",
                                                         style=RegionStyle(italic=True, line_spacing=1.4,
                                                                           direction="down", valign="bottom",
                                                                           outline=False))),
    mm.Region(box=(0.0, 0.9, 0.2, 1.0), bubble=CachedBubble(box=(0.0, 0.9, 0.2, 1.0), text="Line\nbreak", reused=True,
                                                            joined=True, kept="display")),
    mm.Region(box=(0.3, 0.3, 0.5, 0.4), bubble=CachedBubble(box=(0.3, 0.3, 0.5, 0.4), text="2 * 3 is *six*")),
    # drawn lettering re-lettered: redrawn under it, the hole widened, effects, a size set on a page 1170 px high
    mm.Region(box=(0.6, 0.2, 0.8, 0.5), bubble=CachedBubble(box=(0.6, 0.2, 0.8, 0.5), text="WHAM", sfx=True),
              note=RegionNote(box=(0.6, 0.2, 0.8, 0.5), kind="sfx", style=RegionStyle.make(
                  size=60, letter_spacing=3, page_height=1170, erase="inpaint", erase_grow=0.06,
                  effects=PRESETS["shadow"].to_json()))),
    # a flat colour of the person's over lettering the erase kept, the hole narrowed
    mm.Region(box=(0.1, 0.6, 0.3, 0.7), bubble=CachedBubble(box=(0.1, 0.6, 0.3, 0.7), text="Psst", kept="display"),
              note=RegionNote(box=(0.1, 0.6, 0.3, 0.7), style=RegionStyle.make(erase="fill", erase_colour="#ffeedd",
                                                                                erase_grow=-0.04))),
    # left as drawn by the person; a size of before, with no page height
    mm.Region(box=(0.4, 0.8, 0.6, 0.9), bubble=CachedBubble(box=(0.4, 0.8, 0.6, 0.9), text="Sign"),
              note=RegionNote(box=(0.4, 0.8, 0.6, 0.9), style=RegionStyle.make(erase="none", size=20))),
]


@pytest.mark.parametrize("region", REGIONS, ids=range(len(REGIONS)))
def test_a_region_comes_back_exactly(region):
    fonts = mm.Fonts(growing=True)
    content, x = mm.region_out(region, fonts)
    assert mm.region_in(content, x, mm.Fonts(fonts.roles), [0]) == region


def test_the_format_fields_say_what_they_can_without_x():
    fonts = mm.Fonts(growing=True)
    content, _x = mm.region_out(REGIONS[1], fonts)
    assert content["kind"] == "shout" and content["subject"] == "you" and content["context"] == "angry"
    assert content["style"]["font"] == "Comic Neue" and fonts.roles["Comic Neue"].families == ["Comic Neue"]
    assert content["style"]["weight"] == 700 and content["placement"]["writing_mode"] == "vertical-rl"
    assert content["placement"]["orientation"] == "upright" and content["placement"]["rotate"] == 12.0  # clockwise
    assert content["erase"] == {"method": "none"} and "speaker" not in content  # (an unnamed woman: no name)
    plain = mm.region_in(content, {}, mm.Fonts(fonts.roles), [0])  # another program's file: the fields alone
    assert plain.bubble.text == "BOOM" and plain.note.kind == "shout" and plain.bubble.kept == "display"
    assert plain.bubble.angle == -12.0  # (the lettering's turn, counter-clockwise as TASlation keeps it)
    assert plain.note.style.font == "Comic Neue" and plain.note.style.bold and plain.note.style.direction == "stacked"


def test_the_familiar_you_travels_as_its_value_and_a_subject_not_known_is_left_out():
    region = mm.Region(box=(0.1, 0.1, 0.3, 0.2), bubble=CachedBubble(box=(0.1, 0.1, 0.3, 0.2), text="Come here."),
                       note=RegionNote(box=(0.1, 0.1, 0.3, 0.2), subject="you-familiar"))
    fonts = mm.Fonts(growing=True)
    content, x = mm.region_out(region, fonts)
    assert content["subject"] == "you-familiar" and "subject" not in x.get("note", {})  # (the format's own field)
    assert mm.region_in(content, {}, mm.Fonts(fonts.roles), [0]).note.subject == "you-familiar"
    subjects = {}
    for value in ("you-familiar", "you", "she", "you-plural", "thou", "You"):  # (a file another program wrote)
        page = mm.read_bytes(_file(_page(_region(subject=value, speaker="Hanako")))).pages[0]
        note = page.regions[0].note
        subjects[value] = (note.subject, note.speaker)
    assert subjects == {"you-familiar": ("you-familiar", "Hanako"), "you": ("you", "Hanako"), "she": ("she", "Hanako"),
                        "you-plural": ("", "Hanako"), "thou": ("", "Hanako"), "You": ("", "Hanako")}
    # a file TASlation wrote whose subject was changed by hand to a value not known: the fields alone, no subject
    content["subject"] = "you-plural"
    assert mm.region_in(content, x, mm.Fonts(fonts.roles), [0]).note is None


def test_the_erase_sizes_and_effects_travel_in_the_format_s_own_fields():
    fonts = mm.Fonts(growing=True)
    content, x = mm.region_out(REGIONS[7], fonts)
    assert content["erase"] == {"method": "inpaint", "grow": 180}  # (0.06 of a box 0.3 of the page high)
    assert content["style"]["size"] == 513 and content["style"]["tracking"] == 26  # (60 px, 3 px of 1170)
    assert content["style"]["effects"] == PRESETS["shadow"].to_json()
    plain = mm.region_in(content, {}, mm.Fonts(fonts.roles), [0]).note.style  # the fields alone
    assert (plain.erase, plain.erase_grow, plain.effects) == ("inpaint", 0.06, REGIONS[7].note.style.effects)
    assert plain.at_height(1170).size == 60 and plain.at_height(2340).size == 120  # (the right size on any page)
    assert "style" in x["note"] and x["note"]["style"]["page_height"] == 1170  # (the exact pixels in x-taslation)
    content, _x = mm.region_out(REGIONS[8], fonts)
    assert content["erase"] == {"method": "fill", "color": "#ffeedd", "grow": -40}  # (before the kept lettering)
    plain = mm.region_in(content, {}, mm.Fonts(fonts.roles), [0])
    assert (plain.note.style.erase, plain.note.style.erase_colour, plain.note.style.erase_grow) == \
        ("fill", "#ffeedd", -0.04)
    content, _x = mm.region_out(REGIONS[9], fonts)
    assert content["erase"] == {"method": "none"} and "size" not in content["style"]  # (no height: pixels in x only)
    plain = mm.region_in(content, {}, mm.Fonts(fonts.roles), [0])
    assert plain.bubble.kept == "display" and plain.note is None  # ("none" read as the erase kept lettering)


def test_another_programs_page_relative_sizes_letter_at_the_size_of_this_page():
    region = _region("BOOM", box=(1000, 1000, 3000, 4000), kind="sfx",
                     erase={"method": "inpaint", "grow": 1e9, "color": "#000000"},
                     style={"font": "speech", "size": 900, "tracking": 40, "effects": {
                         "seed": 1e30, "strokes": [{"colour": "white", "width": 7}] * 9, "nonsense": [1, 2],
                         "warp": {"arc": "very", "wave": 0.2}}})
    style = mm.read_bytes(_file(_page(region))).pages[0].regions[0].note.style
    assert style.erase == "inpaint" and style.erase_grow == 0.2 and style.erase_colour == ""  # (within bounds)
    assert style.at_height(1170).size == 105 and style.at_height(1170).letter_spacing == 5  # (9 % and 0.4 %)
    assert style.at_height(800).size == 72
    e = effects_of(style)
    assert len(e.strokes) == 3 and e.strokes[0].width == 0.5 and e.warp.arc == 0.0 and e.warp.wave == 0.2
    assert 0 <= e.seed < 2 ** 31


def test_effects_a_development_build_wrote_are_imported_without_the_ones_no_longer_offered():
    """A file from a development build of 2.6.0 may hold effects it no longer offers (a glow, an extrude, a jitter, a
    path, speed lines, a shake): imported, they are left out without an error, the rest kept as written."""
    region = _region("BOOM", box=(1000, 1000, 3000, 4000), kind="sfx", style={"effects": {
        "seed": 5, "paint": {"colour": "black"}, "strokes": [{"colour": "white", "width": 0.08}],
        "shadow": {"dx": 0.07, "dy": 0.07, "blur": 0.2}, "glow": {"size": 0.1}, "extrude": {"depth": 0.1},
        "jitter": {"shift": 0.05}, "baseline": 0.1, "warp": {"arc": 30, "path": [0, 1, 0.3, 0, 0.7, 0, 1, 1]},
        "filters": [{"kind": "speed", "strength": 0.5}, {"kind": "shake"}, {"kind": "cracks", "strength": 0.4}]}})
    style = mm.read_bytes(_file(_page(region))).pages[0].regions[0].note.style
    e = effects_of(style)
    assert e is not None and e.seed == 5 and e.strokes[0].width == 0.08 and (e.shadow.dx, e.shadow.dy) == (0.07, 0.07)
    assert e.warp.arc == 30.0 and [f.kind for f in e.filters] == ["cracks"]
    assert set(json.loads(style.effects)) <= {"v", "seed", "paint", "strokes", "shadow", "warp", "filters"}


def test_an_x_that_no_longer_fits_the_fields_is_left_aside():
    fonts = mm.Fonts(growing=True)
    content, x = mm.region_out(REGIONS[0], fonts)
    content["text"] = [{"t": "Changed by hand"}]
    back = mm.region_in(content, x, mm.Fonts(fonts.roles), [0])
    assert back.bubble.text == "Changed by hand" and back.bubble.flags == []  # (the x was for the other text)


@pytest.mark.parametrize("text", ["I said *no*!", "a * b", "*all of it*", "two *bold* and *more*", "x*y *z*", "**",
                                  "trailing *", "*  spaced  *"])
def test_stress_marks_travel_as_runs(text):
    from taslation.render.lettering import split_runs

    back, _large = mm.markup_of(mm.runs_of(text))
    stressed = [(t.replace(mm.LITERAL_ASTERISK, "*"), on) for t, on in split_runs(back)]
    assert mm._stress_only(stressed) == mm._stress_only(split_runs(text))  # (the same words stressed, the same text)


def test_a_literal_asterisk_beside_stress_stays_a_star():
    text, _large = mm.markup_of([{"t": "a*b "}, {"t": "c", "em": True}])
    assert text == f"a{mm.LITERAL_ASTERISK}b *c*"


def test_a_larger_part_travels_as_a_scale():
    runs = mm.runs_of("Big words here", (0, 3, 1.6))
    assert runs == [{"t": "Big", "scale": 1.6}, {"t": " words here"}]
    assert mm.markup_of(runs) == ("Big words here", (0, 3, 1.6))


# --- a whole file -------------------------------------------------------------------------------------------------

def _written(pages=None):
    fonts = mm.Fonts(growing=True)
    page = mm.Page(FP_A, 0.71, list(REGIONS), skip=False, ignore=[(0.8, 0.8, 0.9, 0.9)],
                   order=[REGIONS[1].box, REGIONS[0].box], seq=0)
    entries = [mm.page_out(p, i, fonts)[0] for i, p in enumerate(pages or [page], 1)]
    manifest = mm.manifest_json(mm.TRANSLATION, created="2026-12-11", work={"series": "Lantern Quay", "volume": "1"},
                                language="English", fonts=fonts.roles,
                                required=mm.required_fonts(fonts.roles, mm.styles_used(entries, fonts.roles)))
    return page, mm.write_translation(manifest, entries)


def test_a_file_reads_back_into_what_was_written():
    page, data = _written()
    pack = mm.read_bytes(data)
    assert pack.kinds == ["translation"] and pack.manifest.language == "English" and len(pack.pages) == 1
    back = pack.pages[0]
    assert back.regions == page.regions and back.ignore == page.ignore and back.order == page.order
    assert (back.fingerprint, back.aspect, back.seq, back.skip) == (FP_A, 0.71, 0, False)
    assert pack.id == mm.hashlib.sha256(data).hexdigest()[:12]
    assert [f.family for f in pack.manifest.required_fonts] == ["Comic Neue"]


def test_the_same_content_makes_the_same_bytes():
    assert _written()[1] == _written()[1]


def test_a_file_starts_with_its_mimetype_stored():
    data = _written()[1]
    assert data[:4] == b"PK\x03\x04" and data[30:38] == b"mimetype" and data[38:38 + len(mm.MIMETYPE)] == \
        mm.MIMETYPE.encode()
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        assert archive.namelist() == ["mimetype", "manifest.json", "pages/0001.json"]
        page = json.loads(archive.read("pages/0001.json"))
    assert page["regions"][0]["placement"]["box"] == [1000, 1000, 3000, 2000]
    assert page["notes"] == [{"region": "r1", "text": "a pun"}]


def test_another_programs_file_with_the_format_fields_alone():
    page = _page(
        {"id": "a", "order": 2, "kind": "caption", "by": "person",
         "text": [{"t": "Meanwhile,", "break": "hard"}, {"t": "far away", "strong": True, "ruby": "x"}],
         "container": {"shape": [[100, 100], [900, 100], [900, 600]], "type": "box"},
         "erase": {"method": "fill", "color": "#ffffff", "mask": {"shapes": [[[0, 0], [10, 10], [0, 10]]]}},
         "style": {"font": "speech", "size": 210, "tracking": 3, "strokes": [{"color": "#FFFFFF", "width": 30}]},
         "placement": {"box": [100, 100, 900, 600], "writing_mode": "horizontal-tb", "fit": "shrink", "align": "end"},
         "lines": [{"box": [1, 2, 3, 4]}]},
        {"id": "b", "order": 1, "text": [{"t": "Hey"}], "container": {"shape": [[5000, 5000], [6000, 5000],
                                                                                [6000, 7000]]}},
        {"id": "c", "kind": "sfx", "erase": {"mask": {"shapes": [[[0, 0], [100, 0], [100, 100]]]}}},
        {"id": "nowhere", "text": [{"t": "no place"}]},
        panels=[{"shape": [[0, 0], [1, 1]]}], notes=[{"region": "a", "text": "a remark"}])
    manifest = {**MANIFEST, "kinds": ["base", "translation"], "base": {"anything": True}, "x-other": {"a": 1}}
    pack = mm.read_bytes(_file(page, manifest=manifest, extra={"layers/0001.png": b"\x89PNG", "other.json": b"{"}))
    assert pack.has_translations and pack.regions_left_out == 1  # ("nowhere": no box, no outline, no mask)
    regions = pack.pages[0].regions
    first, second, third = regions
    assert first.bubble.text == "Meanwhile,\n*far away*" and first.bubble.edited and first.bubble.note == "a remark"
    assert first.note.kind == "narration" and first.note.style.align == "right"
    assert first.note.style.outline is True and first.note.style.outline_colour == "white"
    assert second.box == (0.5, 0.5, 0.6, 0.7) and second.bubble.text == "Hey" and not second.bubble.edited
    assert third.bubble is None and third.note.kind == "sfx" and third.box == (0.0, 0.0, 0.01, 0.01)
    assert pack.pages[0].order == [second.box, first.box, third.box]


def test_a_kind_it_does_not_know_opens_with_nothing_to_import():
    pack = mm.read_bytes(_file(_page(_region()), manifest={**MANIFEST, "kind": "base"}))
    assert pack.kinds == ["base"] and not pack.has_translations and pack.pages == [] and pack.sheet is None


def test_a_later_minor_version_opens():
    assert mm.read_bytes(_file(_page(_region()), manifest={**MANIFEST, "version": "1.7"})).lines == 1


def test_fingerprints_of_another_kind_leave_the_page_out():
    page = _page(_region(), fp=FP_B)
    page["fingerprints"] = [{"kind": "phash64", "value": "ff" * 8}]
    pack = mm.read_bytes(_file(page, _page(_region())))
    assert pack.pages_left_out == 1 and len(pack.pages) == 1


# --- what the reader refuses --------------------------------------------------------------------------------------

def _refused(data: bytes, error=mm.PackError, match: str | None = None):
    with pytest.raises(error, match=match):
        mm.read_bytes(data)


def test_a_wrong_mimetype_is_refused():
    _refused(_zip({"manifest.json": MANIFEST}, mime=b"application/zip"), match="mimetype")
    _refused(_zip({"manifest.json": MANIFEST}, first="manifest.json"), match="mimetype")
    _refused(_zip({"manifest.json": MANIFEST}, mime_stored=False), match="mimetype")
    _refused(b"not a zip at all", match="mimetype")


def test_a_file_without_a_manifest_is_refused():
    _refused(_zip({"pages/0001.json": _page(_region())}), match="no manifest")
    _refused(_file(manifest={**MANIFEST, "format": "other"}), match="another format")


def test_a_newer_major_version_is_refused():
    _refused(_file(_page(_region()), manifest={**MANIFEST, "version": "2.0"}), mm.NewerFormat, "newer program")
    _refused(_file(manifest={**MANIFEST, "version": "one"}), match="version")


@pytest.mark.parametrize("raw", [b'{"a": NaN}', b'{"a": Infinity}', b'{"a": -Infinity}', b'{"a": 1e999}',
                                 b'{"a": 1, "a": 2}', b"\xff\xfe", b"[1, 2"])
def test_json_that_is_no_json_is_refused(raw):
    _refused(_zip({"manifest.json": MANIFEST, "pages/0001.json": raw}), match="damaged")


@pytest.mark.parametrize("name", ["../evil.json", "/abs.json", "C:/x.json", "pages/../../x.json", "a\\..\\b.json"])
def test_entry_names_that_are_paths_are_refused(name):
    _refused(_zip({"manifest.json": MANIFEST, name: b"{}"}), match="path")


def test_two_entries_of_one_name_are_refused():
    buffer = io.BytesIO(_zip({"manifest.json": MANIFEST}))
    with pytest.warns(UserWarning), zipfile.ZipFile(buffer, "a") as archive:
        archive.writestr("manifest.json", json.dumps(MANIFEST))
    _refused(buffer.getvalue(), match="two entries")


def test_an_entry_that_unpacks_beyond_its_cap_is_refused(monkeypatch):
    bomb = b'{"x": "' + b" " * (mm.MAX_ENTRY + 10) + b'"}'  # some kilobytes packed
    data = _zip({"manifest.json": MANIFEST, "pages/0001.json": bomb})
    assert len(data) < 100_000
    _refused(data, mm.TooLarge)
    monkeypatch.setattr(mm, "MAX_INFLATED", 1000)  # all of them together
    _refused(_file(_page(_region("x" * 600)), _page(_region("y" * 600))), mm.TooLarge)


def test_a_file_larger_than_the_cap_is_refused(monkeypatch, tmp_path):
    data = _file(_page(_region()))
    monkeypatch.setattr(mm, "MAX_FILE", len(data) - 1)
    _refused(data, mm.TooLarge)
    (tmp_path / "big.mangamod").write_bytes(data)
    with pytest.raises(mm.TooLarge):
        mm.open_file(tmp_path / "big.mangamod")


def test_too_many_pages_or_entries_are_refused():
    page = json.dumps(_page(_region())).encode()
    _refused(_zip({"manifest.json": MANIFEST, **{f"pages/{i:04d}.json": page for i in range(1, mm.MAX_PAGES + 2)}}),
             mm.TooLarge, "pages")
    _refused(_zip({"manifest.json": MANIFEST, **{f"pages/{i:04d}.json": b"{}" for i in range(1, 10_000)},
                   "pages/x.json": b"{}", "y": b""}), mm.TooLarge, "entries")


def test_each_cap_of_a_page_is_refused():
    _refused(_file(_page(*[_region() for _ in range(mm.MAX_REGIONS + 1)])), mm.TooLarge)
    _refused(_file(_page(_region("x" * (mm.MAX_TEXT + 1)))), mm.TooLarge)
    _refused(_file(_page(_region([{"t": "x" * 6000}, {"t": "y" * 6000}]))), mm.TooLarge)
    shape = [[i % 9000, i % 7000] for i in range(mm.MAX_POINTS + 1)]
    _refused(_file(_page(_region(container={"shape": shape}))), mm.TooLarge)
    _refused(_file(_page(_region(**{mm.X: {"bubble": {"note": "n" * (mm.MAX_TEXT + 1)}}}))), mm.TooLarge)


@pytest.mark.parametrize("region", [
    _region(box=(0, 0, "a", 1)), _region(box=(0, 0, 1)), _region(box=(5, 5, 1, 1)), _region(box=(0, 0, 1e9, 1)),
    _region(text=[{"t": 5}]), _region(kind=["speech"]), {"id": "x", "placement": []}])
def test_a_region_of_another_shape_is_damaged(region):
    _refused(_file(_page(region)), match="damaged")


# --- names, fonts, languages --------------------------------------------------------------------------------------

def test_font_names_that_are_paths_are_left_out_and_counted():
    manifest = {**MANIFEST, "fonts": {"speech": {"families": ["\\\\host\\share\\evil.ttf", "Comic Neue"]},
                                      "C:/fonts/x.ttf": {"families": ["x.otf"]}},
                "required_fonts": [{"family": "\\\\host\\share\\a.ttf"},
                                   {"family": "Bangers", "source": "https://a.b/c", "needed": "exact"}]}
    pack = mm.read_bytes(_file(_page(_region(style={"font": "C:/fonts/x.ttf"})), manifest=manifest))
    assert pack.manifest.fonts["speech"].families == ["Comic Neue"] and pack.fonts_left_out == 3
    assert [(f.family, f.source, f.needed) for f in pack.manifest.required_fonts] == \
        [("Bangers", "https://a.b/c", "exact")]  # (the source is text, never fetched)
    assert pack.pages[0].regions[0].note is None  # (the role has no family: the automatic font)


def test_bidi_and_control_characters_are_cleaned():
    pack = mm.read_bytes(_file(_page(_region("Hi\u202ethere\u0007 \u200dok", speaker="Ha\u202dnako"))))
    region = pack.pages[0].regions[0]
    assert region.bubble.text == "Hithere \u200dok" and region.note.speaker == "Hanako"


def test_every_target_language_has_a_tag_and_back():
    from taslation.ui.constants import LANGUAGES

    assert set(mm.LANGUAGE_TAGS) == set(LANGUAGES)
    for name, tag in mm.LANGUAGE_TAGS.items():
        assert mm.language_tag(name) == tag and mm.language_name(tag) == name and mm.language_name(tag.upper()) == name
    assert mm.language_name("pt-PT") == "Portuguese (Brazil)" and mm.language_name("zh-TW") == "Chinese (Traditional)"
    assert mm.language_name("und") == "" and mm.language_tag("Klingon") == "und"


def test_a_plamo_translation_carries_its_licence_sentence():
    from taslation.translate.models import PLAMO, QWEN

    assert "PLaMo Community License" in mm.license_notice(PLAMO.id) and mm.license_notice(QWEN.id) == ""
    assert mm.engine_name(PLAMO.id) == PLAMO.display_name


def test_required_fonts_follow_the_styles_used():
    fonts = {"speech": mm.FontRole(["Comic Neue"], "comic"), "shout": mm.FontRole(["Bangers"], "comic", 700),
             "Hand Face": mm.FontRole(["Hand Face"], "comic")}
    pages = [{"regions": [{"style": {"font": "speech"}, "text": [{"t": "a"}, {"t": "b", "em": True}]},
                          {"style": {"font": "shout"}}, {"style": {"font": "Hand Face", "italic": True}}]}]
    required = mm.required_fonts(fonts, mm.styles_used(pages, fonts))
    assert [(f.family, f.styles, f.roles, f.needed) for f in required] == [
        ("Comic Neue", ["regular", "bold italic"], ["speech"], "preferred"),
        ("Bangers", ["bold"], ["shout"], "preferred"),
        ("Hand Face", ["italic"], ["Hand Face"], "preferred")]


def test_the_sheet_s_lettering_names_the_roles_fonts():
    sheet = Glossary(mm.Path(), "Lantern Quay")
    sheet.style.font = "Comic Neue"
    sheet.style.lettering["shout"] = LetteringStyle(font="Bangers", bold=True)
    sheet.style.lettering["thought"] = LetteringStyle(font="C:/x/evil.ttf", italic=True)
    roles = mm.role_fonts(sheet, {"speech": mm.FontRole(), "shout": mm.FontRole(), "thought": mm.FontRole(),
                                  "Own": mm.FontRole(["Own"])})
    assert roles["speech"].families == ["Comic Neue"] and roles["shout"].families == ["Bangers", "Comic Neue"]
    assert roles["shout"].weight == 700 and roles["thought"].families == ["Comic Neue"] and roles["thought"].italic
    assert roles["Own"].families == ["Own"]


def test_a_dictionary_comes_back_exactly():
    sheet = Glossary(mm.Path(), "Lantern Quay", "English")
    sheet.set("花子", "Hanako", "the heroine")
    sheet.set_character(CharacterSheet(name="灯台守", rendering="the Keeper", gender="male", age="elderly",
                                       pronoun="わし", style="gruff", role="mentor", addresses={"花子": "girl"}))
    sheet.style.honorifics, sheet.style.tone, sheet.style.rules = "keep", "light comedy", ["Keep the puns"]
    sheet.style.font = "Comic Neue"
    sheet.style.lettering["shout"] = LetteringStyle(font="Bangers", bold=True, outline=True, outline_colour="white")
    sheet.style.lettering["thought"] = LetteringStyle(italic=True, colour="#202020")
    sheet.style.lettering["sfx"] = LetteringStyle(outline=False)
    sheet.decline("海")
    body, fonts = mm.dictionary_out(sheet)
    manifest = mm.manifest_json(mm.DICTIONARY, created="2026-12-11", work={"series": "Lantern Quay", "volume": ""},
                                language="English", fonts=fonts, required=mm.required_fonts(fonts))
    pack = mm.read_bytes(mm.write_dictionary(manifest, body))
    assert pack.kinds == ["dictionary"] and pack.sheet is not None
    mine, back = sheet.to_json(), pack.sheet.to_json()
    assert {k: v for k, v in back.items() if k != "updated"} == {k: v for k, v in mine.items() if k != "updated"}
    assert body["cast"][0] == {"source": "灯台守", "name": "the Keeper", "sex": "male", "age": "elderly",
                               "pronoun": "わし", "speech": "gruff", "role": "mentor",
                               "addresses": [{"to": "花子", "as": "girl"}]}


def test_sniff_tells_the_two_kinds_of_file(tmp_path):
    from taslation import backup

    (tmp_path / "a.mangamod").write_bytes(_written()[1])
    (tmp_path / "b.stcache").write_bytes(backup.MAGIC + b"rest")
    (tmp_path / "c.txt").write_text("hello")
    assert [mm.sniff(tmp_path / n) for n in ("a.mangamod", "b.stcache", "c.txt")] == ["mangamod", "stcache", ""]
