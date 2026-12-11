"""The SVG layers of the mangamod format: an erase layer (a newly made picture over where the original lettering was,
drawn only inside the erase mask) and an added-lettering layer (new lettering on transparency), one small SVG file
each per text region (`docs/research` spec, section 8c). Such a file comes from someone else, so it is hostile input:

* `check(data) -> Layer` reads the bytes against the mangamod SVG profile into the package's own small scene, or
  raises `Refused` with the reason (`profile.py`);
* `render(layer, width, height, clip_mask=None) -> RGBA uint8` draws the layer's viewBox onto width x height pixels
  (`raster.py`); `compose(page, rgba, box)` puts a rendered layer on a page at a box given in page fractions, and
  `box_pixels` says which pixels that box is;
* `to_svg(width, height, items)` writes the layers TASlation itself makes (`writer.py`).

Only the standard library, numpy, OpenCV and (for an embedded PNG) Pillow; nothing of the file is handed to another
program, nothing is fetched, no font is looked up.

The profile, decided by one rule - what can execute, load something, point outside the file, or change the drawing in
a way the renderer does not follow is REFUSED (the layer is not used; the region's fallback is); what is inert
metadata is DROPPED unread (named in `Layer.dropped`):

Refused before any parser: more than 2 MiB; not UTF-8 (UTF-16, a NUL byte, invalid bytes); an XML declaration with
another encoding; any processing instruction (xml-stylesheet); any "<!" but a comment (DOCTYPE, entities - so no
billion laughs - CDATA). Then: not well-formed; more than 20,000 elements, nesting deeper than 64, more than 200
attributes on an element.

Elements drawn: svg (root and nested), g, defs, symbol (drawn through use), path, rect, circle, ellipse, line,
polyline, polygon, use (same-file "#id" only, not inside itself), image (only data:image/png;base64, at most 4 MiB
decoded and 4096 px a side, read from the PNG header before decoding; anything that is not a PNG by its signature is
refused), linearGradient, radialGradient, stop, pattern, clipPath (shapes and use of a shape only, as in SVG; a g
inside a clip path is refused, since browsers ignore it and some editors draw it), mask.
Dropped: title, desc, metadata, view, an empty style element, marker (only drawn through marker properties, which
refuse unless "none"); what they hold is checked as if drawn (a script in metadata still refuses) and dropped.
Refused: script, foreignObject, a style element with content, text/tspan/textPath and the other text elements
(lettering comes as outlines), SVG fonts, filter and its primitives, animation (animate*, set, mpath, discard), a,
switch, cursor, color-profile, mesh gradients, hatches, solid colours, any other element of the SVG namespace, and
any element of the XHTML, XInclude, XSLT, XML Events or MathML namespaces. Elements of any other namespace
(Inkscape's sodipodi:namedview, inkscape:*, RDF in metadata, Illustrator's i:*, Affinity's serif:*) are dropped with
their attributes, never read; SVG elements inside them are checked as if drawn.

Attributes: geometry of each element, d, points, transform (matrix, translate, scale, rotate, skewX, skewY), id,
style, href / xlink:href where an element takes one (they must agree), viewBox, preserveAspectRatio, the gradient and
pattern attributes (gradientUnits, gradientTransform, spreadMethod, x1.., cx, cy, r, fx, fy, offset, patternUnits,
patternContentUnits, patternTransform), clipPathUnits, maskUnits, maskContentUnits, and the presentation properties
below. Refused: any on* attribute (events), xml:base, requiredExtensions and systemLanguage (conditional content),
pathLength, fr, refX/refY, href on any other element, transform where SVG has its own (gradients, patterns) or none,
any other attribute of no namespace. Dropped: class, lang, tabindex, focusable, role, version, baseProfile,
contentScriptType, contentStyleType, zoomAndPan, externalResourcesRequired, requiredFeatures, enable-background,
data-* and aria-*, xml:space and xml:lang, xlink attributes other than href, every attribute of another namespace.

Properties (as attributes, or in the style attribute, which is taken only as a list of "property: value"
declarations, !important taken off; escapes, braces, at-rules and comments refuse):
interpreted - fill, fill-opacity, fill-rule, stroke, stroke-width, stroke-linecap, stroke-linejoin (miter, round,
bevel), stroke-miterlimit, stroke-dasharray, stroke-dashoffset, stroke-opacity, opacity, clip-path, clip-rule, mask,
mask-type, stop-color, stop-opacity, color (for currentColor, black by default), display, visibility, paint-order,
overflow (of a nested svg or a symbol);
accepted only at the value that changes nothing - mix-blend-mode: normal, isolation, filter: none, marker,
marker-start, marker-mid, marker-end: none, vector-effect: none, clip: auto;
dropped whatever their value - rendering hints (shape-rendering, color-rendering, image-rendering, text-rendering,
color-interpolation, color-interpolation-filters, enable-background, buffered-rendering, pointer-events, cursor),
properties of refused things (flood-*, lighting-color, solid-*), Inkscape's own -inkscape-* properties, and the font
and text properties (font-*, line-height, letter-spacing, text-anchor, writing-mode ...): the profile has no text, so
nothing ever looks a font up by them, and Inkscape keeps them on every group it made of lettering by "object to path";
refused - every other property, and any value with url() other than a same-file "#id" reference of fill, stroke,
clip-path and mask. Paint: none, #rgb, #rgba, #rrggbb, #rrggbbaa, rgb() and rgba() (comma or space syntax), the 17
basic colour names and transparent, currentColor, url(#id) with an optional fallback; context-fill/-stroke refuse.
Lengths in user units, px, in, cm, mm, pt, pc, Q or %; em, ex and other font- or screen-relative units refuse.
Numbers must be finite and at most 1e7 in magnitude; path data and point lists at most 1 MiB each and 500,000 numbers
in all; anything outside SVG's path grammar refuses (no drawing up to the error).

References: every url(#id) and href must name an element of the right kind in the file (paints: a gradient or a
pattern; clip-path: a clipPath; mask: a mask; use: an element it can draw; gradient and pattern templates: their own
kind); duplicate ids refuse; loops refuse; at most 16 references deep, 80 levels of nesting followed, and 100,000
elements drawn once every use, pattern, clip path and mask is followed (no use-bomb). A pattern tile below 1/10,000 of
the layer (or of the box in bbox units) refuses.

Decisions where SVG leaves room: the root's viewBox is stretched onto the output (its preserveAspectRatio is not
applied: the layer's box is the region's, and a rounding of the box to pixels must not leave a seam); percentages
inside a symbol without a viewBox refer to the viewBox of the layer.
"""

from __future__ import annotations

from .profile import check
from .raster import box_pixels, compose, render
from .scene import Layer, Refused
from .writer import DotScreen, LinearGradient, Outline, Picture, Screen, TilePattern, picture_from_rgba, to_svg

__all__ = ["DotScreen", "Layer", "LinearGradient", "Outline", "Picture", "Refused", "Screen", "box_pixels", "check",
           "compose", "TilePattern", "picture_from_rgba", "render", "to_svg"]
