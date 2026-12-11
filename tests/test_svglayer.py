"""The mangamod SVG layers (`taslation.svglayer`): a layer file is hostile input - every way it could run something,
load something, point outside the file, name a font in a way something would follow, or make the reader work without
end is refused with a reason, inert editor metadata is dropped - and what the profile takes is drawn as SVG defines it:
coverage, fill rules, strokes with their joins, caps and dashes, arcs, transforms, gradients, patterns that stay crisp
at any size, clip paths, masks, group opacity, pictures; the erase layer never outside its mask; the writer's files
pass the check, byte for byte the same every time."""

from __future__ import annotations

import base64
import math
import re
import struct
import time
import zlib

import cv2
import numpy as np
import pytest

from taslation import svglayer as sl
from taslation.svglayer import raster, scene

HEAD = '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {w} {h}">'


def svg(body: str, w: float = 100, h: float = 100) -> bytes:
    return (HEAD.format(w=w, h=h) + body + "</svg>").encode("utf-8")


def draw(body: str, size=(100, 100), w: float = 100, h: float = 100, **kw) -> np.ndarray:
    return sl.render(sl.check(svg(body, w, h)), size[0], size[1], **kw)


def alpha(img: np.ndarray) -> np.ndarray:
    return img[..., 3].astype(np.float64) / 255.0


def png(rgba: np.ndarray) -> bytes:
    ok, data = cv2.imencode(".png", cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGRA))
    assert ok
    return data.tobytes()


def data_png(data: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


def refused(data: bytes) -> str:
    with pytest.raises(sl.Refused) as info:
        sl.check(data)
    return info.value.reason


# --- refusals ---------------------------------------------------------------------------------------------------------

BILLION_LAUGHS = ('<?xml version="1.0"?><!DOCTYPE svg [<!ENTITY a "lol"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;">'
                  '<!ENTITY c "&b;&b;&b;&b;&b;&b;&b;&b;">]><svg xmlns="http://www.w3.org/2000/svg" '
                  'viewBox="0 0 10 10"><desc>&c;</desc></svg>').encode()


@pytest.mark.parametrize("data, word", [
    (svg("<script>alert(1)</script>"), "script"),
    (svg('<rect width="5" height="5" onclick="alert(1)"/>'), "event"),
    (b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" onload="alert(1)"/>', "event"),
    (svg('<use href="http://example.invalid/a.svg#x"/>'), "outside"),
    (svg('<use xlink:href="file:///C:/a.svg#x"/>'), "outside"),
    (svg('<use href="\\\\host\\share\\a.svg#x"/>'), "outside"),
    (svg('<image href="C:\\pictures\\a.png" width="5" height="5"/>'), "drive"),
    (svg('<image href="\\\\host\\share\\a.png" width="5" height="5"/>'), "UNC"),
    (svg('<image href="http://example.invalid/a.png" width="5" height="5"/>'), "network"),
    (svg('<image href="a.png" width="5" height="5"/>'), "outside"),
    (svg('<image href="data:image/svg+xml;base64,PHN2Zy8+" width="5" height="5"/>'), "not a PNG"),
    (BILLION_LAUGHS, "DOCTYPE"),
    (b'<?xml version="1.0"?><?xml-stylesheet href="s.css" type="text/css"?>'
     b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"/>', "processing instruction"),
    (b'<?xml version="1.0" encoding="ISO-8859-1"?><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"/>',
     "processing instruction"),
    (svg("<style>rect { fill: red }</style>"), "style sheet"),
    (svg("<defs><style><![CDATA[rect{}]]></style></defs>"), "CDATA"),
    (svg('<text x="5" y="5">Hi</text>'), "text"),
    (svg('<foreignObject width="5" height="5"><div xmlns="http://www.w3.org/1999/xhtml">x</div></foreignObject>'),
     "foreignObject"),
    (svg('<filter id="f"><feGaussianBlur stdDeviation="2"/></filter>'), "filter"),
    (svg('<rect width="5" height="5"><animate attributeName="x" to="10" dur="1s"/></rect>'), "animation"),
    (svg('<set attributeName="fill" to="red"/>'), "animation"),
    (svg('<a href="http://example.invalid"><rect width="5" height="5"/></a>'), "link"),
    (svg('<switch><rect width="5" height="5"/></switch>'), "switch"),
    (svg('<html:script xmlns:html="http://www.w3.org/1999/xhtml">alert(1)</html:script>'), "HTML"),
    (svg('<rect width="5" height="5" fill="url(http://example.invalid/p.svg#g)"/>'), "outside"),
    (svg('<rect width="5" height="5" style="fill:url(file:///p.svg#g)"/>'), "outside"),
    (svg('<rect width="5" height="5" style="fill:\\75 rl(#g)"/>'), "CSS"),
    (svg('<rect width="5" height="5" style="@import url(x.css)"/>'), "CSS"),
    (svg('<rect width="5" height="5" filter="url(#f)"/>'), "filter"),
    (svg('<rect width="5" height="5" marker-end="url(#m)"/>'), "marker"),
    (svg('<rect width="5" height="5" mix-blend-mode="multiply"/>'), "mix-blend-mode"),
    (svg('<g xml:base="http://example.invalid/"><use href="#a"/></g><rect id="a" width="1" height="1"/>'),
     "xml:base"),
    (svg('<rect width="5" height="5" systemLanguage="en"/>'), "conditional"),
    (svg('<rect width="5" height="5" fill="url(#missing)"/>'), "not a paint"),
    (svg('<rect id="a" width="5" height="5"/><circle id="a" r="2"/>'), "two elements"),
    (svg('<rect width="5" height="5" bogus="1"/>'), "not in the profile"),
    (svg('<rect width="1em" height="5"/>'), "font"),
    (svg('<path d="M 0 0 L 5 5 Q"/>'), "path data"),
    (svg('<path d="L 5 5"/>'), "moveto"),
    (svg('<rect width="5" height="5" stroke-linejoin="arcs" stroke="red"/>'), "linejoin"),
    (svg('<clipPath id="c"><g><rect width="5" height="5"/></g></clipPath><rect width="5" height="5" '
         'clip-path="url(#c)"/>'), "clip path"),
    (svg('<rect width="5" height="5" fill="hsl(0, 100%, 50%)"/>'), "colour"),
    (svg('<rect width="5" height="5" fill="context-fill"/>'), "context"),
    (svg('<linearGradient id="g" href="#g"/><rect width="5" height="5" fill="url(#g)"/>'), "loop"),
])
def test_what_can_run_load_or_point_outside_is_refused(data, word):
    assert word.lower() in refused(data).lower()


def test_a_reference_loop_through_use_is_refused():
    assert "loop" in refused(svg('<defs><g id="a"><use href="#b"/></g><g id="b"><use href="#a"/></g></defs>'))
    assert "loop" in refused(svg('<g id="a"><use href="#a"/></g>'))
    assert "loop" in refused(svg('<pattern id="p" width="5" height="5" patternUnits="userSpaceOnUse">'
                                 '<rect width="5" height="5" fill="url(#p)"/></pattern>'))


def test_a_use_bomb_is_refused_before_drawing():
    # ten levels of ten uses each: 10^10 elements once followed, in a file of a hundred
    body = ['<defs><rect id="l0" width="1" height="1"/>']
    for k in range(1, 11):
        body.append(f'<g id="l{k}">' + f'<use href="#l{k - 1}"/>' * 10 + "</g>")
    body.append('</defs><use href="#l10"/>')
    assert "elements to draw" in refused(svg("".join(body)))


def test_too_many_elements_and_too_many_bytes_are_refused():
    assert "elements" in refused(svg('<rect width="1" height="1"/>' * 30_000))
    big = svg("<desc>" + "x" * (3 * 1024 * 1024) + "</desc>")
    assert "MiB" in refused(big)
    assert "nested" in refused(svg("<g>" * 70 + "</g>" * 70))


def test_text_that_is_not_utf8_is_refused():
    assert "UTF-8" in refused(svg('<rect width="5" height="5"/>').decode().encode("utf-16"))
    assert "UTF-8" in refused(b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"><desc>\xff</desc></svg>')


def test_numbers_that_are_not_finite_or_far_too_large_are_refused():
    for d in ("M NaN 0 L 5 5", "M 0 0 L 1e400 5", "M 0 0 L inf 5", "M 0 0 L 1e9 5"):
        assert refused(svg(f'<path d="{d}"/>'))
    assert refused(svg('<rect x="1e400" width="5" height="5"/>'))
    assert refused(svg('<g transform="scale(1e8) scale(1e8)"><rect width="5" height="5"/></g>'))


def _png_header(w: int, h: int) -> bytes:
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    chunk = struct.pack(">I", 13) + b"IHDR" + ihdr + struct.pack(">I", zlib.crc32(b"IHDR" + ihdr))
    return b"\x89PNG\r\n\x1a\n" + chunk + struct.pack(">I", 0) + b"IEND" + struct.pack(">I", zlib.crc32(b"IEND"))


def test_a_png_too_large_by_its_header_is_refused_before_decoding():
    reason = refused(svg(f'<image href="{data_png(_png_header(20000, 20000))}" width="5" height="5"/>'))
    assert "20000 x 20000" in reason


def test_a_jpeg_under_a_png_address_is_refused():
    ok, jpg = cv2.imencode(".jpg", np.zeros((8, 8, 3), np.uint8))
    assert "not a PNG" in refused(svg(f'<image href="{data_png(jpg.tobytes())}" width="5" height="5"/>'))
    assert "broken" in refused(svg('<image href="data:image/png;base64,@@@@" width="5" height="5"/>'))


def test_a_picture_may_begin_left_of_and_above_the_origin_but_not_be_negative_in_size():
    red = np.zeros((4, 4, 4), np.uint8)
    red[..., 0], red[..., 3] = 255, 255
    href = data_png(png(red))
    img = draw(f'<image href="{href}" x="-50" y="-50" width="100" height="100" preserveAspectRatio="none"/>')
    assert img[10, 10, 0] == 255 and img[10, 10, 3] == 255  # (the picture's lower right quarter covers 0-50)
    assert img[80, 80, 3] == 0
    assert "negative width" in refused(svg(f'<image href="{href}" width="-5" height="5"/>'))
    assert "negative height" in refused(svg(f'<image href="{href}" width="5" height="-5"/>'))


def test_a_pattern_with_a_vanishing_tile_is_refused():
    reason = refused(svg('<pattern id="p" width="1e-9" height="1e-9" patternUnits="userSpaceOnUse">'
                         '<rect width="1e-9" height="1e-9"/></pattern><rect width="50" height="50" fill="url(#p)"/>'))
    assert "tile" in reason


# --- what is dropped --------------------------------------------------------------------------------------------------

INKSCAPE = """<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<!-- Created with an editor -->
<svg width="100mm" height="100mm" viewBox="0 0 100 100" version="1.1" id="svg1"
   inkscape:version="1.3" sodipodi:docname="layer.svg"
   xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"
   xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"
   xmlns="http://www.w3.org/2000/svg" xmlns:svg="http://www.w3.org/2000/svg"
   xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns:cc="http://creativecommons.org/ns#"
   xmlns:dc="http://purl.org/dc/elements/1.1/">
  <sodipodi:namedview id="namedview1" pagecolor="#ffffff" bordercolor="#000000" borderopacity="0.25"
     inkscape:showpageshadow="2" inkscape:document-units="mm"><inkscape:page x="0" y="0" width="100"
     height="100" id="page2"/></sodipodi:namedview>
  <defs id="defs1"/>
  <metadata id="metadata1"><rdf:RDF><cc:Work rdf:about=""><dc:format>image/svg+xml</dc:format></cc:Work></rdf:RDF>
  </metadata>
  <g inkscape:label="Layer 1" inkscape:groupmode="layer" id="layer1">
    <g aria-label="AB" id="text1" style="font-size:10.5833px;line-height:1.25;font-family:'Comic Example';
       -inkscape-font-specification:'Comic Example, Normal';stroke-width:0.264583">
      <path d="M 10,10 C 30,0 50,20 60,40 L 20,60 Z M 25,25 L 40,30 L 30,40 Z"
         style="fill:#1a2b3c;fill-opacity:1;fill-rule:evenodd;stroke:#ff0000;stroke-width:2;stroke-linecap:butt;
         stroke-linejoin:miter;stroke-opacity:1;paint-order:normal;shape-rendering:crispEdges" id="path1"
         sodipodi:nodetypes="cccc" inkscape:connector-curvature="0"/>
      <circle style="display:inline;opacity:0.5;fill:#00ff00;stroke:none;marker:none;filter:none;
         mix-blend-mode:normal;vector-effect:none" cx="70" cy="70" r="15" id="c1" inkscape:label="dot"/>
      <rect style="display:none;fill:#000000" width="90" height="90" id="hidden"/>
    </g>
  </g>
</svg>"""

PLAIN = svg("""<path d="M 10,10 C 30,0 50,20 60,40 L 20,60 Z M 25,25 L 40,30 L 30,40 Z" fill="#1a2b3c"
fill-rule="evenodd" stroke="#ff0000" stroke-width="2"/><circle cx="70" cy="70" r="15" fill="#00ff00" opacity="0.5"/>""")


def test_an_inkscape_file_draws_as_its_plain_equivalent_and_names_what_it_dropped():
    layer = sl.check(INKSCAPE.encode("utf-8"))
    a = sl.render(layer, 200, 200)
    b = sl.render(sl.check(PLAIN), 200, 200)
    assert np.array_equal(a, b)
    assert alpha(a).sum() > 1000
    dropped = set(layer.dropped)
    assert {"metadata", "font-family", "font-size", "line-height", "-inkscape-font-specification",
            "shape-rendering", "aria-label", "version"} <= dropped
    assert any(name.startswith("{http://sodipodi.sourceforge.net") for name in dropped)
    assert any("inkscape" in name for name in dropped)


def test_metadata_and_markers_are_dropped_but_what_they_hold_is_still_checked():
    ok = sl.check(svg('<title>t</title><desc>d</desc><marker id="m"><path d="M0 0 L1 1"/></marker>'
                      '<rect width="5" height="5"/>'))
    assert {"title", "desc", "marker"} <= set(ok.dropped)
    assert "script" in refused(svg("<metadata><script>alert(1)</script></metadata>"))
    assert "network" in refused(svg('<marker id="m"><image href="http://example.invalid/a.png" width="1" '
                                    'height="1"/></marker>'))
    # an element of an unknown namespace is dropped, and an SVG script inside it still refuses
    assert "script" in refused(svg('<x:meta xmlns:x="urn:example"><script>alert(1)</script></x:meta>'))


def test_an_empty_style_element_is_dropped_and_a_style_attribute_is_a_list_of_declarations():
    assert "style (empty)" in sl.check(svg('<style type="text/css"></style>')).dropped
    img = draw('<rect width="50" height="100" style="fill: #ff0000 !important ; fill-opacity : 0.5;;"/>')
    assert abs(img[50, 25, 3] - 128) <= 1 and img[50, 25, 0] == 255
    assert "CSS" in refused(svg('<rect width="5" height="5" style="fill:red /* x */"/>'))
    assert "quote" in refused(svg('<rect width="5" height="5" style="font-family:\'x;fill:red"/>'))


# --- geometry ---------------------------------------------------------------------------------------------------------

def test_a_rectangle_covers_its_area_exactly():
    img = draw('<rect x="10.25" y="20.5" width="30.5" height="40.75"/>', size=(100, 100))
    assert alpha(img).sum() == pytest.approx(30.5 * 40.75, abs=0.5)
    a = alpha(img)
    assert a[30, 10] == pytest.approx(0.75, abs=1 / 255)  # a quarter of the pixel left out
    assert a[30, 40] == pytest.approx(0.75, abs=1 / 255)
    assert a[20, 20] == pytest.approx(0.5, abs=1 / 255)
    assert a[30, 20] == 1.0 and a[5, 5] == 0.0


@pytest.mark.parametrize("rise", [27.4, 3.35, 0.4])
def test_an_edge_pixel_is_within_a_level_of_its_exact_coverage(rise):
    # a half plane at an awkward angle, at a shallow one and at a very shallow one (where four sample rows alone would
    # be up to a tenth off): every pixel's coverage against the exact area, within one step of the output's 255
    w = 64
    img = draw(f'<polygon points="-8,{10.3 - rise / 8} 72,{10.3 + rise * 9 / 8} 72,64 -8,64"/>', size=(w, w), w=w, h=w)
    a = alpha(img)
    xs = np.arange(w)[None, :] + np.linspace(0, 1, 2001)[:, None]
    line = 10.3 + xs * rise / 64  # (the edge passes the image's sides without a corner in it)
    exact = np.clip(np.arange(w)[:, None, None] + 1 - line[None], 0, 1).mean(axis=1)
    assert np.abs(a - exact).max() <= 1 / 255


def test_a_circle_covers_its_area_within_a_percent():
    for r, size in ((37.3, 200), (4.6, 20), (11.1, 40)):
        img = draw(f'<circle cx="{size / 2}" cy="{size / 2}" r="{r}"/>', size=(size, size), w=size, h=size)
        assert alpha(img).sum() == pytest.approx(math.pi * r * r, rel=0.01)


STAR = "M 50,5 L 77,90 L 5,37 L 95,37 L 23,90 Z"


def _polygon_area(pts):
    pts = np.asarray(pts, dtype=np.float64)
    x, y = pts[:, 0], pts[:, 1]
    return 0.5 * abs((x * np.roll(y, -1) - np.roll(x, -1) * y).sum())


def test_nonzero_and_evenodd_on_a_star():
    nonzero = alpha(draw(f'<path d="{STAR}" fill-rule="nonzero"/>', size=(400, 400)))
    evenodd = alpha(draw(f'<path d="{STAR}" fill-rule="evenodd"/>', size=(400, 400)))
    assert nonzero[200, 200] == 1.0 and evenodd[200, 200] == 0.0
    # the inner pentagon: where the star's diagonals cross
    pts = np.array([(50, 5), (77, 90), (5, 37), (95, 37), (23, 90)], dtype=np.float64)

    def cross(p1, p2, p3, p4):
        d1, d2 = p2 - p1, p4 - p3
        t = ((p3 - p1)[0] * d2[1] - (p3 - p1)[1] * d2[0]) / (d1[0] * d2[1] - d1[1] * d2[0])
        return p1 + t * d1

    def around(points):
        c = np.mean(points, axis=0)
        return sorted(points, key=lambda p: math.atan2(p[1] - c[1], p[0] - c[0]))

    edges = [(pts[i], pts[(i + 1) % 5]) for i in range(5)]
    inner = [cross(*edges[i], *edges[(i + 2) % 5]) for i in range(5)]
    pentagon = _polygon_area(around(inner)) * 16
    assert (nonzero.sum() - evenodd.sum()) == pytest.approx(pentagon, rel=0.005)
    outline = _polygon_area(around(inner + list(pts)))
    assert nonzero.sum() == pytest.approx(outline * 16, rel=0.002)


def test_nonzero_and_evenodd_on_nested_squares():
    same = "M 10 10 L 90 10 L 90 90 L 10 90 Z M 30 30 L 70 30 L 70 70 L 30 70 Z"
    reverse = "M 10 10 L 90 10 L 90 90 L 10 90 Z M 30 30 L 30 70 L 70 70 L 70 30 Z"
    assert alpha(draw(f'<path d="{same}"/>')).sum() == pytest.approx(6400)
    assert alpha(draw(f'<path d="{same}" fill-rule="evenodd"/>')).sum() == pytest.approx(6400 - 1600)
    assert alpha(draw(f'<path d="{reverse}"/>')).sum() == pytest.approx(6400 - 1600)
    assert alpha(draw(f'<path d="{reverse}" fill-rule="evenodd"/>')).sum() == pytest.approx(6400 - 1600)


def test_a_stroked_line_has_its_width():
    img = draw('<line x1="10" y1="50" x2="90" y2="50" stroke="black" stroke-width="6"/>')
    a = alpha(img)
    assert a.sum() == pytest.approx(80 * 6)
    assert list(np.flatnonzero(a[:, 50] > 0.5)) == list(range(47, 53))
    # a diagonal one: area = length x width
    img = draw('<line x1="10" y1="10" x2="90" y2="70" stroke="black" stroke-width="4.5"/>', size=(200, 200))
    assert alpha(img).sum() == pytest.approx(100 * 4.5 * 4, rel=0.005)


def test_a_miter_join_reaches_its_tip_and_falls_back_to_a_bevel_past_the_limit():
    # the stroke's outline worked out by hand: a polyline turning at the apex (50, 20), half width 5
    p0, v, p2 = np.array([10.0, 80.0]), np.array([50.0, 20.0]), np.array([90.0, 80.0])
    hw = 5.0
    u0, u1 = (v - p0) / np.linalg.norm(v - p0), (p2 - v) / np.linalg.norm(p2 - v)
    n0, n1 = np.array([-u0[1], u0[0]]) * hw, np.array([-u1[1], u1[0]]) * hw  # the outer side is -n here
    a, b = p0 + n0, v + n1  # the inner sides meet at i
    s = np.linalg.solve(np.stack([u0, -u1], axis=1), b - a)[0]
    inner = a + s * u0
    turn = math.acos(float(u0 @ u1))
    tip = v - (n0 + n1) / np.linalg.norm(n0 + n1) * hw / math.cos(turn / 2)
    bevel = _polygon_area([p0 - n0, v - n0, v - n1, p2 - n1, p2 + n1, inner, p0 + n0])
    miter = _polygon_area([p0 - n0, v - n0, tip, v - n1, p2 - n1, p2 + n1, inner, p0 + n0])
    rounded = bevel + hw * hw / 2 * (turn - math.sin(turn))
    path = '<polyline points="10,80 50,20 90,80" fill="none" stroke="black" stroke-width="10" {}/>'

    def area(extra):
        return alpha(draw(path.format(extra), size=(400, 400))).sum() / 16

    assert 1 / math.cos(turn / 2) < 10 and 1 / math.cos(turn / 2) > 1.5
    assert area('stroke-linejoin="miter" stroke-miterlimit="10"') == pytest.approx(miter, abs=0.3)
    assert area('stroke-linejoin="miter" stroke-miterlimit="1.5"') == pytest.approx(bevel, abs=0.3)
    assert area('stroke-linejoin="bevel"') == pytest.approx(bevel, abs=0.3)
    assert area('stroke-linejoin="round"') == pytest.approx(rounded, abs=0.3)
    # and the tip is where it should be: the topmost sample row the stroke covers (rows at 1/8, 3/8, ... of a pixel)
    a = alpha(draw(path.format('stroke-miterlimit="10"'), size=(400, 400)))
    top = int(np.flatnonzero(a[:, 199:201].max(axis=1) > 0)[0])
    assert top == math.floor(tip[1] * 4 + 0.125)


def test_caps_extend_a_line_as_svg_says():
    def area(cap):
        return alpha(draw(f'<line x1="20" y1="50" x2="80" y2="50" stroke="black" stroke-width="10" '
                          f'stroke-linecap="{cap}"/>')).sum()

    assert area("butt") == pytest.approx(600)
    assert area("square") == pytest.approx(700)
    assert area("round") == pytest.approx(600 + math.pi * 25, abs=0.3)
    # a zero-length subpath shows as a dot with round caps, nothing with butt
    dot = alpha(draw('<path d="M 50 50 Z" stroke="black" stroke-width="20" stroke-linecap="round"/>'))
    assert dot.sum() == pytest.approx(math.pi * 100, rel=0.01)
    assert alpha(draw('<path d="M 50 50 Z" stroke="black" stroke-width="20"/>')).sum() == 0


def test_dashes_have_their_lengths_and_offset():
    def runs(extra):
        a = alpha(draw(f'<line x1="0" y1="50" x2="100" y2="50" stroke="black" stroke-width="4" {extra}/>'))
        on = a[50] > 0.5
        edges = np.flatnonzero(np.diff(np.concatenate([[0], on.astype(int), [0]])))
        return [(int(s), int(e)) for s, e in zip(edges[0::2], edges[1::2])]

    assert runs('stroke-dasharray="10 5"') == [(k, k + 10) for k in range(0, 100, 15)]
    assert runs('stroke-dasharray="10 5" stroke-dashoffset="5"') == [(0, 5)] + [(k, min(k + 10, 100))
                                                                              for k in range(10, 100, 15)]
    assert runs('stroke-dasharray="10"') == [(k, k + 10) for k in range(0, 100, 20)]  # odd: repeated
    # round caps on zero-length dashes: dots
    a = alpha(draw('<line x1="10" y1="50" x2="90" y2="50" stroke="black" stroke-width="6" stroke-dasharray="0 20" '
                   'stroke-linecap="round"/>'))
    n, _ = cv2.connectedComponents((a > 0.5).astype(np.uint8))
    assert n - 1 == 5
    assert a.sum() == pytest.approx(5 * math.pi * 9, rel=0.03)


def test_an_arc_path_follows_the_circle():
    for size in (100, 300):
        img = draw('<path d="M 80 50 A 30 30 0 1 1 20 50 A 30 30 0 1 1 80 50 Z"/>', size=(size, size))
        assert alpha(img).sum() == pytest.approx(math.pi * 30 * 30 * (size / 100) ** 2, rel=0.003)
    # a rotated elliptical arc against the ellipse element (from the end of its major axis to the other end)
    ex, ey = 30 * math.cos(math.radians(30)), 30 * math.sin(math.radians(30))
    arc = draw(f'<path d="M {50 + ex:.9f} {50 + ey:.9f} A 30 15 30 1 1 {50 - ex:.9f} {50 - ey:.9f} '
               f'A 30 15 30 1 1 {50 + ex:.9f} {50 + ey:.9f} Z"/>', size=(200, 200))
    ell = draw('<ellipse cx="50" cy="50" rx="30" ry="15" transform="rotate(30 50 50)"/>', size=(200, 200))
    # (two half arcs and one whole one are not the same polygon: a near-horizontal edge moved a little can pass one of a
    # pixel's four sample rows, a quarter of its coverage; measured: each within 0.11 of the exact per-pixel area)
    assert np.abs(alpha(arc) - alpha(ell)).max() <= 0.25 + 1 / 255
    assert np.abs(alpha(arc) - alpha(ell)).sum() <= 10
    assert alpha(arc).sum() == pytest.approx(math.pi * 30 * 15 * 4, rel=0.003)
    # smooth curves: S reflects the control point (a symmetric wave closes to a known area)
    s = alpha(draw('<path d="M 10 50 C 10 20 40 20 40 50 S 70 80 70 50 Z"/>'))
    c = alpha(draw('<path d="M 10 50 C 10 20 40 20 40 50 C 40 80 70 80 70 50 Z"/>'))
    assert np.array_equal(s, c)


def test_rotated_and_skewed_groups_match_their_polygons():
    rotated = draw('<g transform="rotate(30 50 50)"><rect x="30" y="30" width="40" height="40"/></g>',
                   size=(200, 200))
    c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
    pts = [(50 + (x - 50) * c - (y - 50) * s, 50 + (x - 50) * s + (y - 50) * c)
           for x, y in ((30, 30), (70, 30), (70, 70), (30, 70))]
    poly = draw('<polygon points="{}"/>'.format(" ".join(f"{x},{y}" for x, y in pts)), size=(200, 200))
    assert np.abs(alpha(rotated) - alpha(poly)).max() <= 2 / 255
    assert alpha(rotated).sum() == pytest.approx(1600 * 4, rel=0.002)
    skewed = draw('<g transform="translate(10 0) skewX(20)"><rect x="10" y="20" width="30" height="50"/></g>',
                  size=(200, 200))
    t = math.tan(math.radians(20))
    pts = [(10 + x + y * t, y) for x, y in ((10, 20), (40, 20), (40, 70), (10, 70))]
    poly = draw('<polygon points="{}"/>'.format(" ".join(f"{x},{y}" for x, y in pts)), size=(200, 200))
    assert np.abs(alpha(skewed) - alpha(poly)).max() <= 2 / 255
    # a non-uniform scale widens a stroke along its axis, as SVG does
    a = alpha(draw('<g transform="scale(2 1)"><line x1="10" y1="10" x2="10" y2="90" stroke="black" '
                   'stroke-width="4"/></g>'))
    assert a[50].sum() == pytest.approx(8)


def test_use_draws_its_target_with_its_own_offset_and_inherited_paint():
    img = draw('<defs><rect id="r" width="10" height="10"/></defs><use href="#r" x="20" y="30" fill="#ff0000"/>'
               '<use xlink:href="#r" x="60" y="60"/>')
    assert tuple(img[35, 25]) == (255, 0, 0, 255)
    assert tuple(img[65, 65]) == (0, 0, 0, 255)
    assert alpha(img).sum() == pytest.approx(200)
    sym = draw('<symbol id="s" viewBox="0 0 1 1"><rect width="1" height="1" fill="blue"/></symbol>'
               '<use href="#s" x="10" y="10" width="20" height="20"/>')
    assert alpha(sym).sum() == pytest.approx(400)


# --- paints -----------------------------------------------------------------------------------------------------------

def test_a_linear_gradient_has_its_end_and_middle_colours():
    img = draw('<linearGradient id="g" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="100" y2="0">'
               '<stop offset="0" stop-color="#ff0000"/><stop offset="1" stop-color="#0000ff"/></linearGradient>'
               '<rect width="100" height="100" fill="url(#g)"/>')
    assert tuple(img[50, 0, :3]) == (254, 0, 1)  # (the pixel's centre is at 0.5 %)
    assert tuple(img[50, 99, :3]) == (1, 0, 254)
    assert abs(int(img[50, 50, 0]) - 125) <= 1 and abs(int(img[50, 50, 2]) - 130) <= 1  # centre at 50.5 %
    # bounding-box units, the default: the gradient follows the box
    box = draw('<linearGradient id="g"><stop offset="0" stop-color="black"/><stop offset="1" stop-color="white"/>'
               '</linearGradient><rect x="20" width="50" height="10" fill="url(#g)"/>')
    assert box[5, 20, 0] <= 3 and box[5, 69, 0] >= 252 and abs(int(box[5, 44, 0]) - 125) <= 2


def test_gradient_spread_pad_reflect_repeat():
    def at(spread, x):
        img = draw(f'<linearGradient id="g" gradientUnits="userSpaceOnUse" x1="0" x2="40" spreadMethod="{spread}">'
                   '<stop offset="0" stop-color="black"/><stop offset="1" stop-color="white"/></linearGradient>'
                   '<rect width="100" height="10" fill="url(#g)"/>')
        return img[5, x, 0] / 255

    assert at("pad", 49) == pytest.approx(1.0)
    assert at("reflect", 49) == pytest.approx(1 - 9.5 / 40, abs=0.01)
    assert at("repeat", 49) == pytest.approx(9.5 / 40, abs=0.01)


def test_a_radial_gradient_and_gradient_templates():
    img = draw('<radialGradient id="base"><stop offset="0" stop-color="white"/><stop offset="1" '
               'stop-color="black"/></radialGradient><radialGradient id="g" href="#base" cx="50" cy="50" r="40" '
               'gradientUnits="userSpaceOnUse"/><rect width="100" height="100" fill="url(#g)"/>')
    assert abs(img[50, 50, 0] / 255 - (1 - math.hypot(0.5, 0.5) / 40)) <= 1 / 255
    assert img[50, 95, 0] == 0  # past the circle: padded
    assert abs(img[50, 70, 0] / 255 - (1 - math.hypot(20.5, 0.5) / 40)) <= 1 / 255  # (pixel centre 70.5, 50.5)


def test_a_dot_screen_stays_crisp_at_any_size():
    pitch, radius = 0.1, 0.03  # of the layer's height: 10 x 10 dots on a 100 x 100 layer
    layer = sl.check(sl.to_svg(100, 100, [sl.Outline((((0, 0), (100, 0), (100, 100), (0, 100)),),
                                                     sl.DotScreen(pitch, radius, angle=0))]))
    for scale in (2, 6):
        a = alpha(sl.render(layer, 100 * scale, 100 * scale))
        n, _ = cv2.connectedComponents((a > 0.5).astype(np.uint8))
        assert n - 1 == 100
        r_px = radius * 100 * scale
        assert a.sum() / 100 == pytest.approx(math.pi * r_px * r_px, rel=0.01)
        partial = ((a > 0.02) & (a < 0.98)).sum() / 100
        # the soft edge is about one pixel wide at every size: a raster scaled up would be `scale` times wider
        assert partial <= 2 * math.pi * r_px * 1.3


def test_a_rotated_screen_keeps_its_density():
    layer = sl.check(sl.to_svg(100, 100, [sl.Outline((((0, 0), (100, 0), (100, 100), (0, 100)),),
                                                     sl.DotScreen(0.05, 0.015, angle=45))]))
    a = alpha(sl.render(layer, 400, 400))
    density = math.pi * 0.015 ** 2 / 0.05 ** 2
    assert a.mean() == pytest.approx(density, rel=0.02)
    tiny = alpha(sl.render(layer, 20, 20))  # a tile below a sample: its mean colour
    assert tiny.mean() == pytest.approx(density, rel=0.05)


@pytest.mark.parametrize("kind, share, density", [("dots", 0.3, math.pi * 0.3 ** 2), ("lines", 0.25, 0.25),
                                                  ("hatch", 0.2, 2 * 0.2 - 0.2 ** 2)])
def test_a_screen_on_a_lattice_has_its_density_and_its_ink_on_its_ground(kind, share, density):
    """A screen of dots, ruled lines or hatching (`Screen`, drawn lettering's tone, lines and hatch fills) on a turned
    lattice: as dense as its share says, its ink where a dot's or a band's middle lies - the origin -, its ground
    elsewhere; a lattice with no area, an unknown kind or a share past 1 is refused."""
    r = math.radians(30.0)
    step = 8.0
    v = ((math.cos(r) * step, -math.sin(r) * step), (math.sin(r) * step, math.cos(r) * step))
    square = (((0, 0), (100, 0), (100, 100), (0, 100)),)
    inked = sl.check(sl.to_svg(100, 100, [sl.Outline(square, sl.Screen(kind, v, (50.0, 50.0), share, "#ff0000"))]))
    a = alpha(sl.render(inked, 400, 400))
    assert a.mean() == pytest.approx(density, rel=0.03)
    assert a[200, 200] > 0.99  # (the origin: a dot's middle, a band's)
    grounded = sl.check(sl.to_svg(100, 100, [sl.Outline(square, sl.Screen(kind, v, (50.0, 50.0), share, "#ff0000",
                                                                            "#0000ff"))]))
    img = sl.render(grounded, 400, 400)
    assert (img[..., 3] == 255).all() and tuple(img[200, 200, :3]) == (255, 0, 0)
    assert (img[..., 2] / 255.0).mean() == pytest.approx(1.0 - density, abs=0.02)  # (the ground's share)
    for bad in (sl.Screen(kind, ((1, 0), (2, 0)), (0, 0), share), sl.Screen("plaid", v, (0, 0), share),
                sl.Screen(kind, v, (0, 0), 1.5)):
        with pytest.raises(ValueError):
            sl.to_svg(100, 100, [sl.Outline(square, bad)])


def test_clip_paths_and_masks():
    clipped = draw('<clipPath id="c"><circle cx="50" cy="50" r="30"/></clipPath>'
                   '<rect width="100" height="100" clip-path="url(#c)"/>', size=(200, 200))
    assert alpha(clipped).sum() == pytest.approx(math.pi * 900 * 4, rel=0.01)
    bbox = draw('<clipPath id="c" clipPathUnits="objectBoundingBox"><rect width="0.5" height="1"/></clipPath>'
                '<rect x="20" y="20" width="40" height="40" clip-path="url(#c)"/>')
    assert alpha(bbox).sum() == pytest.approx(800)
    two = draw('<clipPath id="c"><rect width="30" height="100"/><rect x="20" width="30" height="100"/></clipPath>'
               '<rect width="100" height="100" clip-path="url(#c)"/>')
    assert alpha(two).sum() == pytest.approx(5000)  # a union, not a sum
    masked = draw('<mask id="m" maskUnits="userSpaceOnUse" x="0" y="0" width="100" height="100">'
                  '<rect width="50" height="100" fill="white"/><rect x="50" width="50" height="100" '
                  'fill="#808080"/></mask><rect width="100" height="100" fill="red" mask="url(#m)"/>')
    assert masked[50, 25, 3] == 255 and abs(int(masked[50, 75, 3]) - 128) <= 1
    alpha_mask = draw('<mask id="m" style="mask-type:alpha"><rect width="100" height="100" fill="black" '
                      'fill-opacity="0.25"/></mask><rect width="100" height="100" mask="url(#m)"/>')
    assert abs(int(alpha_mask[50, 50, 3]) - 64) <= 1


def test_group_opacity_is_applied_to_the_group_not_to_each_shape():
    img = draw('<g opacity="0.5"><rect width="60" height="60"/><rect x="30" y="30" width="60" height="60"/></g>')
    assert abs(int(img[45, 45, 3]) - 128) <= 1  # the overlap: 0.5, not 0.75
    one = draw('<rect width="60" height="60" opacity="0.5" fill="red" stroke="blue" stroke-width="10"/>')
    assert abs(int(one[2, 30, 3]) - 128) <= 1 and one[2, 30, 2] == 255  # the stroke over the fill, then halved


def test_paint_order_and_visibility():
    stroke_first = draw('<rect x="20" y="20" width="60" height="60" fill="red" stroke="blue" stroke-width="10" '
                        'paint-order="stroke"/>')
    assert tuple(stroke_first[22, 50, :3]) == (255, 0, 0)  # the fill covers the inner half of the stroke
    hidden = draw('<g visibility="hidden"><rect width="10" height="10"/><rect x="50" width="10" height="10" '
                  'visibility="visible"/></g>')
    assert alpha(hidden).sum() == pytest.approx(100)


def test_an_embedded_png_is_placed_and_resampled():
    pic = np.zeros((4, 4, 4), np.uint8)
    pic[..., 0] = 255
    pic[..., 3] = 255
    pic[:2, :2] = (0, 0, 255, 255)
    img = draw(f'<image x="10" y="10" width="80" height="80" preserveAspectRatio="none" href="{data_png(png(pic))}"/>')
    assert tuple(img[20, 20]) == (0, 0, 255, 255)
    assert tuple(img[80, 80]) == (255, 0, 0, 255)
    assert alpha(img).sum() == pytest.approx(6400)
    small = draw(f'<image width="2" height="2" href="{data_png(png(pic))}"/>')  # shrunk by area
    assert alpha(small).sum() == pytest.approx(4)
    assert abs(int(small[0, 0, 2]) - 255) <= 2 and small[1, 1, 0] >= 250
    meet = draw(f'<image width="100" height="50" href="{data_png(png(pic))}"/>')  # xMidYMid meet
    assert alpha(meet).sum() == pytest.approx(2500) and meet[25, 10, 3] == 0


def test_the_clip_mask_keeps_the_layer_inside_the_erase_mask():
    mask = np.zeros((100, 100), np.uint8)
    mask[20:60, 30:70] = 255
    img = draw('<rect width="100" height="100" fill="white"/>', clip_mask=mask)
    assert (img[..., 3][mask == 0] == 0).all()
    assert (img[..., 3][mask == 255] == 255).all()
    soft = draw('<rect width="100" height="100"/>', clip_mask=np.full((100, 100), 0.25))
    assert (np.abs(img_a := soft[..., 3].astype(int) - 64) <= 1).all(), img_a
    with pytest.raises(ValueError):
        draw('<rect width="1" height="1"/>', clip_mask=np.zeros((10, 10)))


def test_compose_puts_a_layer_on_its_box():
    page = np.full((200, 100, 3), 200, np.uint8)
    box = (0.2, 0.1, 0.6, 0.35)
    left, top, right, bottom = sl.box_pixels(box, 100, 200)
    assert (left, top, right, bottom) == (20, 20, 60, 70)
    layer = sl.render(sl.check(svg('<rect width="50" height="100" fill="black"/>')), right - left, bottom - top)
    out = sl.compose(page, layer, box)
    assert out is not page and (page == 200).all()
    assert (out[20:70, 20:40] == 0).all() and (out[20:70, 40:60] == 200).all() and (out[:20] == 200).all()
    # boxes that meet on the page meet in pixels
    assert sl.box_pixels((0.0, 0.0, 0.333, 1), 1000, 10)[2] == sl.box_pixels((0.333, 0, 1, 1), 1000, 10)[0]


# --- the writer -------------------------------------------------------------------------------------------------------

def test_the_writer_s_files_pass_the_check_and_are_the_same_every_time():
    pic = np.zeros((3, 5, 4), np.uint8)
    pic[..., 1] = 200
    pic[..., 3] = 128
    items = [
        sl.Outline((((10, 10), (60, 10), ((70, 30), (50, 50), (60, 60)), (10, 60)),
                    ((20, 20), (30, 20), (30, 30))), "#112233cc", rule="evenodd", stroke="#ff0000",
                   stroke_width=1.5),
        sl.Outline((((0, 70), (100, 70), (100, 100), (0, 100)),),
                   sl.LinearGradient((0, 0), (100, 0), ((0, "#000000"), (1, "#ffffff80")), spread="reflect")),
        sl.Outline((((0, 0), (40, 0), (40, 40), (0, 40)),), sl.DotScreen(0.04, 0.012, angle=45, ground="#ffffff")),
        sl.picture_from_rgba(60, 0, 40, 20, pic),
    ]
    first = sl.to_svg(100, 100, items)
    assert first == sl.to_svg(100, 100, items)
    layer = sl.check(first)
    assert layer.view_box == (0, 0, 100, 100) and not layer.dropped
    img = sl.render(layer, 100, 100)
    assert img[85, 50, 3] > 0 and img[10, 80, 1] == 200 and img[10, 80, 3] == 128
    assert img[15, 45, 0] == 0x11 and img[15, 45, 3] == 0xcc
    assert not re.search(rb'[" ]-0[ "]|\d[eE][+-]?\d', first)


# --- bounds -----------------------------------------------------------------------------------------------------------

def test_a_hostile_but_valid_layer_is_refused_quickly():
    # a thousand circles under a huge scale: millions of points to flatten
    circles = "".join(f'<circle cx="{k % 40}" cy="{k // 40}" r="30" fill="none" stroke="black"/>'
                      for k in range(1000))
    start = time.perf_counter()
    with pytest.raises(sl.Refused):
        draw(f'<g transform="scale(2000)">{circles}</g>', size=(200, 200))
    assert time.perf_counter() - start < 3
    # a dash pattern of a hundredth of a pixel over a long line
    start = time.perf_counter()
    with pytest.raises(sl.Refused):
        draw('<line x1="0" y1="50" x2="100" y2="50" stroke="black" stroke-dasharray="0.001 0.001"/>')
    assert time.perf_counter() - start < 3
    # many shapes over the whole layer: the pixel work is bounded
    start = time.perf_counter()
    with pytest.raises(sl.Refused):
        draw('<rect width="100" height="100" fill-opacity="0.01"/>' * 19_000, size=(400, 300))
    assert time.perf_counter() - start < 5


def _typical_layer() -> bytes:
    rng = np.random.default_rng(7)
    items = []
    for k in range(24):  # 24 glyph-like outlines of a dozen curves each
        cx, cy = 20 + (k % 8) * 50, 60 + (k // 8) * 90
        pts = []
        for j in range(12):
            a = 2 * math.pi * j / 12
            r = 18 + 6 * rng.random()
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        contour = [pts[0]] + [((p[0] + 4, p[1] - 3), (q[0] - 4, q[1] + 3), q) for p, q in zip(pts, pts[1:] + pts[:1])]
        items.append(sl.Outline((tuple(contour),), "#000000", stroke="#ffffff", stroke_width=3))
    return sl.to_svg(400, 300, items)


def test_a_typical_layer_renders_fast():
    layer = sl.check(_typical_layer())
    sl.render(layer, 400, 300)
    best = min(_timed(lambda: sl.render(layer, 400, 300)) for _ in range(3))
    assert best < 0.25, best  # (about 20 ms on the development computer; generous for slow runners)


def _timed(fn) -> float:
    start = time.perf_counter()
    fn()
    return time.perf_counter() - start


def test_the_render_refuses_sizes_it_does_not_take():
    layer = sl.check(svg('<rect width="1" height="1"/>'))
    for w, h in ((0, 10), (10, 0), (raster.MAX_SIDE + 1, 10)):
        with pytest.raises(ValueError):
            sl.render(layer, w, h)


def test_the_limits_are_the_spec_s():
    assert scene.MAX_BYTES == 2 * 1024 * 1024 and scene.MAX_ELEMENTS == 20_000
    assert scene.MAX_IMAGE_BYTES == 4 * 1024 * 1024 and scene.MAX_IMAGE_SIDE == 4096
