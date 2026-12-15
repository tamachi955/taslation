"""Data types shared by the pipeline stages."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
from PIL import Image

Box = tuple[int, int, int, int]  # x0, y0, x1, y1 (exclusive)
# The status of a region the reader made "erase only" (its kind `annotations.ERASE_ONLY`): its lettering is erased
# and nothing is set; it is never translated, flagged, or counted as untranslated (`pipeline.Pipeline._erase_only`).
ERASED = "erase"
# The tier of a model bubble whose room is its paper closed all round, the lettering in it and nothing of its outline
# (`render.artwork.bubble_paper`): never on the art, its erase not cut back to an outline
# (`render.erase.within_outline`: the paper is closed by the outline already, and the strokes run to it were taken for
# the outline)
PAPER_TIER = 4


@dataclass
class TextRegion:
    """A speech bubble (or caption box) found on the page."""

    x0: int
    y0: int
    x1: int
    y1: int
    mask: np.ndarray  # uint8 (h, w): 255 = bubble interior where text may be erased/drawn
    text_box: Box  # bounding box of the original text, image coordinates
    order: int = 0  # reading order on the page (0 = first)
    kind: str = "bubble"
    source_text: str = ""
    translated_text: str = ""
    status: str = "detected"  # detected | ocr-empty | not-japanese | translated | untranslated | erase (erase only)
    font_size: int = 0
    size_cap: int = 0  # the largest size it may be set at, from its original lettering (`Pipeline.cap_sizes`; 0 = none)
    letter_flags: tuple[str, ...] = ()  # what its lettering could not do as formatted ("no-fit", "font-missing", ...)
    # the room its automatic lettering took beyond its own across, when it was last lettered (`typeset.fitted_frame`):
    # "turned" (the line turned 90 degrees clockwise), "overrun" (over the bubble's outline); "" none. Memory only
    fitted: str = ""
    from_cache: bool = False
    unit: int = 0  # index of the page unit (0 = right page of a spread or the single page)
    pieces: int = 0  # glyph-sized dark pieces the detector counted (text blocks only)
    ocr_confidence: float = 1.0  # `taslation.ocr.charspot.confidence`, under `review.OCR_UNSURE` when the readers split (1.0 = not measured)
    ocr_split: bool = False  # the OCR's readers gave three different lines
    speaker: str = ""  # reader-made premises: who says it ...
    subject: str = ""  # ... the subject the line leaves out (a key of `subjects.KEYS`; "" none) ...
    tag: str = ""  # ... what kind of text (speech, thought, shout, narration, sfx, handwritten) ...
    continues: bool = False  # ... whether the sentence goes on in the next bubble ...
    remark: str = ""  # ... and a short remark for the translator ...
    style: Any = None  # ... and how the reader formatted its lettering (annotations.RegionStyle; None = automatic)
    order_hint: int = -1  # reading order set by the reader (-1 = as detected)
    core_box: Box | None = None  # text box before lettering against the outline was taken in (None = none was)
    edge_pieces: int = 0  # dark pieces taken in from against the outline (counted in *pieces*)
    # text blocks: box of the lettering that is erased (None = the text box); with a line's long dashes past it
    # (`Pipeline._take_dashes`), which may lie past the region's box
    letter_box: Box | None = None
    glyph: float = 0.0  # typical size of a piece of the lettering, as the detector measured it (0 = not measured)
    # the scale of the page it lies on, which the erase's measures in pixels are taken at (`render.pagescale`: its
    # page unit's height against the sample set's, at most 1; 0 = not placed on a unit, taken as 1)
    scale: float = 0.0
    # the height of the page unit it lies on (px, where the pipeline places it: `pipeline._place`), to which the
    # reader's pixel sizes are scaled from the height they were set at (`annotations.RegionStyle.at_height`): a page
    # shown larger letters it at its size in proportion; 0 = not placed on a unit (its pixel sizes as they are)
    page_height: int = 0
    beyond_box: Box | None = None  # a column taken in past the interior (dark bubbles): kept only if the OCR reads it
    before_beyond: Any = None  # (bbox, text box, mask, pieces taken) as the region was before that column
    room: int = 0  # characters of translation the region has room for at the size of its lettering (0 = plenty)
    flags: list[str] = field(default_factory=list)  # why the translation deserves a look (taslation.review.REASONS)
    reader_note: str = ""  # a note for the reader (a pun, a reference the translation cannot carry)
    from_model: bool = False  # found by the layout model (`detect.layout`), not by the classical detectors
    # a model region's classical shape: from a classical region (0), its crop (1), a white area (2), none (3); and a
    # bubble's paper closed all round with the lettering in it (`PAPER_TIER`, `render.artwork.bubble_paper`)
    tier: int = 0
    after: Any = None  # a model region's classical shape, taken after the reading (`detect.layout.take_shape`)
    adopted: Any = None  # the classical region that gave a model region its shape (on that shape only)
    repeats: Any = None  # a region left out as a repeat: the region read as text that it repeated
    # a layout model's region: the classical region found for the same bubble, taken off the page's list before any
    # reader runs and read in its turn only when it is not read as text itself (`Pipeline._one_region_each`); None once
    # it is read, and for every other region
    spare: Any = None
    inpainted: Any = None  # what LaMa filled in for it: (the key of what it saw, the pixels, the hole), memory only
    toned: bool = False  # its last erase painted it from its ground's own pattern (`artwork.fill_tone`) or with that
    #                      ground's shade and grain (`artwork.fill_fine`), memory only
    # how its last automatic erase went and the figures it went by (`render.route.Route`; None: none yet, a page from the
    # cache, an erase the person set), memory only: the region editor's Erase row and the region report read it
    erase_route: Any = None
    char_size: float = 0.0  # the size of its reading's largest character (0 = not measured)
    char_boxes: list[Box] = field(default_factory=list)  # a model region: where its reading found each character (page)
    # the long dashes of its lines past its lettering box that the box took in (`Pipeline._take_dashes`; page, each as
    # its stroke lies, not grown): its erase takes them with the lettering
    dashes: list[Box] = field(default_factory=list)
    angle: float = 0.0  # degrees its lettering is turned counter-clockwise (`detect.tilt`; 0 = upright)
    tilt: Any = None  # the slant measured (`detect.tilt.Tilt`), or "set" when it came with the region; None = not yet
    char_quads: list[Any] = field(default_factory=list)  # a slanted model region: its characters' turned boxes (page)
    panel: Box | None = None  # the box of the panel it is in, when its page's panels were found (`detect.order_regions`)
    reused_text: str = ""  # the translation kept for an identical line before it, given without the model (`linememo`)
    # what the OCR read, once a person corrected the reading in the region editor (`Pipeline.correct_reading`; ""
    # when it read nothing): `source_text` is then the person's. None: the OCR's reading stands. Memory only
    ocr_reading: str | None = None
    # the part of its mask that its lettering gives up to a neighbour whose room overlaps it, (page box, bool mask in
    # that box), shared out anew each time the page is lettered (`render.rooms.share_rooms`); None = none. Memory only
    ceded: Any = None
    # the part of its Japanese lettered larger than the rest (`size_mix.SizeMix`: a range of `source_text` and its size
    # against the rest's), measured as it is read; None = lettered at one size, or not measured (a page from the
    # cache). Memory only: it indexes the Japanese
    size_mix: Any = None
    # the part of its translation (`translated_text`) lettered larger than the rest: (start, end, ratio), offsets into
    # the translation and how many times the rest's size (`render.emphasis`); found once the translation is final
    # (`Pipeline._locate_large`), taken from the cache with it (`CachedBubble.large`); None = lettered at one size
    large: tuple[int, int, float] | None = None
    # a paragraph set across that the reading made of what the detection finds in pieces, or within a region that
    # holds more (`Pipeline._prose`): no detection finds it again, so a page from the cache draws it from its stored
    # outline where the live page shows those pieces (`CachedBubble.joined`)
    joined: bool = False
    # the capture area it was found in when the frame goes on beyond it (`Pipeline._detect`): the area's edges there
    # close paper cut by them as an outline would (`detect.bubbles.fill_holes`, `render.artwork.closed_interior`); None
    # = the image's edges alone. Memory only
    bounds: Box | None = None
    # what its reading was as a sound word (`Pipeline._sound_word`, `taslation.soundwords`): "" not one to look at
    # (in a bubble, not short kana, dropped by the gate), "read" (a sound word as read), "corrected" (its reading set
    # right: another reader's, or one kana changed), "unsure" (each reader read another thing and none is a sound word:
    # left as drawn), "none" (two readers read alike, no sound word). Memory only
    sound: str = ""
    # lettering set on the page that lies in a bubble's paper closed round it (`Pipeline._shell_of`): the region took
    # that paper as its own, a bubble now, and is erased and lettered as one (only large lettering, the display size or
    # more: `Pipeline._display_size`); its translation is set in the series sheet's hand lettering where it styles one,
    # else as a shout (`Pipeline._look_of`), at its own size cap. Kept with the cached page (`CachedBubble.hand`)
    hand: bool = False
    # why its original lettering stays as drawn while its translation is set beside it on a plate (`render.plate`):
    # "display" (display lettering on a picture in colour, `Pipeline._display_kept`), "colour" (lettering on the art of
    # a page in colour, `Pipeline._colour_kept`), decided as it is read (a page from the cache: as it is shown) and kept
    # with the cached page (`CachedBubble.kept`); "" = erased as ever
    kept: str = ""
    # why its last render set its translation on a plate (`render.plate`): its ``kept``, or "failed" (lettering set on
    # the page whose erase left most of it as it was, `Pipeline._erase_failed`: the drawing is put back as it was). ""
    # = lettered in its place. Written by the render; memory only
    plate: str = ""
    # on a page in colour (`render.artwork.colour_page`), where its plate may go (`render.plate.place_plate`): the page
    # unit's box and the boxes of the unit's other regions, the ground nearer to them than to its own box being theirs
    # (`Pipeline._colour_kept`); None on a page in black and white, whose plates go where they went before. Memory only
    beside: tuple[Box, tuple[Box, ...]] | None = None
    # its last erase was the inpainting refused by the page's budget, OpenCV's fill in its place
    # (`render.artwork.ArtEraser.erase`): lettering set on the page is then put back as drawn, its translation on a
    # plate (`Pipeline._erase_or_plate`). Memory only
    refused: bool = False
    # what the session's analysis log knows of it (`taslation.analysis.acted`, `taslation.analysis.note`): the helpers
    # that changed its outcome and, with developer measuring on, what each reader read. None while the log is off.
    # Memory only; shared by the copies a change keeps (`ui.history.snapshot`)
    trace: Any = None
    # a line that came with layers from a translation file (`render.layerdraw.Placed`: its mask placed on this page,
    # the hole the reader erases, its layers and whether the line is still as the file had it), else None; and the
    # layers this region's render made for a translation file to hold (`Pipeline._keep_layers`: its tile and its
    # lettering as outlines, kept with its cached line). Memory only
    layers: Any = None
    made_layers: Any = None

    @property
    def reused(self) -> bool:
        """Whether its translation is one reused from an identical line before it (not asked of the model)."""
        return bool(self.reused_text) and self.reused_text == self.translated_text

    @property
    def bbox(self) -> Box:
        return (self.x0, self.y0, self.x1, self.y1)

    @property
    def width(self) -> int:
        return self.x1 - self.x0

    @property
    def height(self) -> int:
        return self.y1 - self.y0

    @property
    def area(self) -> int:
        return self.width * self.height

    @property
    def dark(self) -> bool:
        return self.kind in ("dark-bubble", "text-on-dark", "text-dark", "manual-dark")

    def crop(self, image: np.ndarray, box: Box | None = None, pad: int = 0) -> Image.Image:
        """Crop *image* (H, W, 3 uint8) to *box* (default: text box) with padding, clamped to the bubble."""
        bx0, by0, bx1, by1 = box or self.text_box
        x0 = max(self.x0, bx0 - pad)
        y0 = max(self.y0, by0 - pad)
        x1 = min(self.x1, bx1 + pad)
        y1 = min(self.y1, by1 + pad)
        return Image.fromarray(image[y0:y1, x0:x1])

    def to_dict(self) -> dict[str, Any]:
        return {
            "order": self.order,
            "unit": self.unit,
            "kind": self.kind,
            "bbox": list(self.bbox),
            "text_box": list(self.text_box),
            "source_text": self.source_text,
            "translated_text": self.translated_text,
            "status": self.status,
            "font_size": self.font_size,
            "from_cache": self.from_cache,
            "ocr_confidence": round(self.ocr_confidence, 3),
            **region_meta(self),
        }


def region_meta(region: Any) -> dict[str, Any]:
    """The reader-made facts about a region, as given to the model (empty when there are none)."""
    meta: dict[str, Any] = {}
    if getattr(region, "speaker", ""):
        meta["speaker"] = region.speaker
    if getattr(region, "subject", ""):  # (a key of `subjects.KEYS`: written into the line for the model)
        meta["subject"] = region.subject
    if getattr(region, "tag", ""):
        meta["kind"] = region.tag
    if getattr(region, "continues", False):
        meta["continues"] = True
    if getattr(region, "remark", ""):
        meta["note"] = region.remark
    if getattr(region, "room", 0):
        meta["room"] = int(region.room)
    return meta


def apply_order_hints(regions: list["TextRegion"]) -> list["TextRegion"]:
    """The reader's order (`order_hint`, numbered on each page unit) on *regions*, which come in the detected order:
    the regions the reader ordered in that order, each unit's on its own; one without a hint (added or found after
    the order was made) lands by its place: right after the ordered region with the highest number among those
    detected before it on its unit (all of them are read before it), or first when none is; several such keep
    the detected order among them. The units keep their order (that of their first regions)."""
    if not any(r.order_hint >= 0 for r in regions):
        return regions
    units: dict[int, list[TextRegion]] = {}
    for r in regions:
        units.setdefault(r.unit, []).append(r)
    out: list[TextRegion] = []
    for group in units.values():
        after: dict[int, list[TextRegion]] = {}  # an ordered region's number -> the unordered ones after it (-1: first)
        top = -1
        for r in group:
            if r.order_hint >= 0:
                top = max(top, r.order_hint)
            else:
                after.setdefault(top, []).append(r)
        out.extend(after.pop(-1, []))
        for r in sorted((r for r in group if r.order_hint >= 0), key=lambda r: r.order_hint):
            out.append(r)
            out.extend(after.pop(r.order_hint, []))
        for rest in after.values():  # (two ordered regions with one number: none is lost)
            out.extend(rest)
    for i, r in enumerate(out):
        r.order = i
    return out


def _moved(box: Any, dx: int, dy: int) -> Any:
    """*box* (x0, y0, x1, y1) moved by (dx, dy); None stays None."""
    if box is None:
        return None
    x0, y0, x1, y1 = box
    return (x0 + dx, y0 + dy, x1 + dx, y1 + dy)


def move_regions(regions: Any, dx: int, dy: int, seen: set[int] | None = None) -> None:
    """*regions* (TextRegions) moved by (dx, dy) on the page, in place: every page coordinate a region holds - its
    box, text box, core, lettering and beyond boxes, the box it had before a column beyond was taken in, its panel,
    the capture area it was found in, the page and the boxes its plate keeps off (`beside`), the box of what it
    cedes, its characters' boxes and turned boxes, the glyphs its larger part was measured from
    (`size_mix.SizeMix.chars`) - and those of the regions it points at (`after`, `adopted`, `repeats`, `spare`), each
    region once (*seen*: their ids, shared by calls for one page). What is in the region's own terms stays: its mask
    and outline (in its box), its slant, LaMa's fill (in the terms of the window round it). For a page read on one
    frame and placed on another where it lies so many px aside (`backlog.Backlog.check_shown`)."""
    from dataclasses import replace

    seen = set() if seen is None else seen
    for r in regions or ():
        if not isinstance(r, TextRegion) or id(r) in seen:
            continue
        seen.add(id(r))
        r.x0, r.y0, r.x1, r.y1 = r.x0 + dx, r.y0 + dy, r.x1 + dx, r.y1 + dy
        r.text_box = _moved(r.text_box, dx, dy)
        r.core_box = _moved(r.core_box, dx, dy)
        r.letter_box = _moved(r.letter_box, dx, dy)
        r.beyond_box = _moved(r.beyond_box, dx, dy)
        r.panel = _moved(r.panel, dx, dy)
        r.bounds = _moved(r.bounds, dx, dy)
        if r.beside is not None:
            page, others = r.beside
            r.beside = (_moved(page, dx, dy), tuple(_moved(b, dx, dy) for b in others))
        if r.before_beyond is not None:
            bbox, text_box, *rest = r.before_beyond
            r.before_beyond = (_moved(bbox, dx, dy), _moved(text_box, dx, dy), *rest)
        if r.ceded is not None:
            box, *rest = r.ceded
            r.ceded = (_moved(box, dx, dy), *rest)
        r.char_boxes = [_moved(b, dx, dy) for b in r.char_boxes]
        r.dashes = [_moved(b, dx, dy) for b in r.dashes]
        r.char_quads = [[(x + dx, y + dy) for x, y in quad] for quad in r.char_quads]
        mix = r.size_mix
        if mix is not None and getattr(mix, "chars", None):
            r.size_mix = replace(mix, chars=tuple(replace(g, box=_moved(g.box, dx, dy)) for g in mix.chars))
        for linked in (r.after, r.adopted, r.repeats, r.spare):
            move_regions(linked if isinstance(linked, (list, tuple)) else [linked], dx, dy, seen)


def box_iou(a: Box, b: Box) -> float:
    ix0, iy0 = max(a[0], b[0]), max(a[1], b[1])
    ix1, iy1 = min(a[2], b[2]), min(a[3], b[3])
    if ix1 <= ix0 or iy1 <= iy0:
        return 0.0
    inter = (ix1 - ix0) * (iy1 - iy0)
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


# a box this share of whose area lies in another lies within it: the layout model's box of a bubble and a classical
# detector's, one inside the other, are one bubble's two regions when their lettering agrees too
# (`Pipeline._one_region_each`); the analysis log counts the regions so left as drawn within one lettered
# (`analysis.region_facts`)
NESTED = 0.8


def nested_share(a: Box, b: Box) -> float:
    """The share of the smaller of the boxes *a* and *b* that lies in the other (0 when they do not meet or one of them
    is empty)."""
    ix0, iy0 = max(a[0], b[0]), max(a[1], b[1])
    ix1, iy1 = min(a[2], b[2]), min(a[3], b[3])
    smaller = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    if ix1 <= ix0 or iy1 <= iy0 or smaller <= 0:
        return 0.0
    return (ix1 - ix0) * (iy1 - iy0) / smaller


@dataclass
class PageResult:
    image: Image.Image  # translated page (memory only)
    original: Image.Image
    regions: list[TextRegion]
    timings: dict[str, float] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    cache_hits: int = 0  # page units served from the translation cache
    cache_misses: int = 0
    fingerprints: list[str] = field(default_factory=list)  # one per page unit, the page read first first
    units: list[Any] = field(default_factory=list)  # the page units (fingerprint.PageUnit), memory only
    error: str = ""  # e.g. the translation engine unreachable; regions are then left untranslated
    analysis_n: int = 0  # its page's number in the session's analysis log (`taslation.analysis`; 0: none), memory only

    @property
    def translated(self) -> list[TextRegion]:
        return [r for r in self.regions if r.status == "translated"]

    def to_dict(self) -> dict[str, Any]:
        return {
            "size": list(self.original.size),
            "regions": [r.to_dict() for r in self.regions],
            "timings": {k: round(v, 3) for k, v in self.timings.items()},
            "cache_hits": self.cache_hits,
            "cache_misses": self.cache_misses,
            "fingerprints": list(self.fingerprints),
            "notes": list(self.notes),
            "error": self.error,
        }
