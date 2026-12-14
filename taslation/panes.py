"""The side panes of see-through mode, pure (no Tk, no window): what goes into them, where they go on the viewer's
ground, and their pictures (`ui.seethrough` fills them, `capture.seethrough` shows them).

* Two panes on the viewer's ground at the two outer edges of the capture area: the LEFT one holds the controls
  (`Row`s a click acts on), the RIGHT one the indicators (rows of text; and one plate a click acts on that offers the
  names new to the series sheet, set in a font that draws them: `covers`) under the bubble last under the pointer
  (three plates a click acts on, then its Japanese and its translation, each in its own script's font: `Row.lang`).
  Each is placed from the capture area's
  columns, a page box and the steady band of the viewer's frame (`place`), from the band's top GAP px down (the
  band: where a viewer's bars never come, so a pane never lies over them): inside the area GAP px in from its edge,
  its edge toward the page GAP px from that box at the least and MAX_FROM_PAGE px at the most (on an ultrawide
  monitor the area's edge is far from a page in the middle). The box is not the page on show but the widest the
  page has been in frames of that size (`reaches`: per side the farthest out a page's edge has come beside which
  the pane fitted - the spread, once one was shown), so that a pane stands still while the reader turns from spreads
  to a single page and back, however far that page is. Where it goes in that span: where it was in frames of that
  size while that is still in it; else - a wider page than any before - the span's end nearest to that (it moves
  once, only as far as it must); with no place before, as far from the page as the span lets it (the area's edge
  where that is within MAX_FROM_PAGE of the page). A pane that does not fit beside the page on show (it would come
  within GAP px of it), or that the band is too short for, is not placed (it hides) rather than cover the page.
* A pane's width (`width_for`): the left one as wide as its widest row asks (the text at FONT_PX, a toggle's box, the
  mark of a list, a row's square button, PAD each side), between MIN_W and MAX_W; the right one INDICATORS_W
  whatever its words say (a width that does not change with them); either no wider than its ground leaves (*room*).
  The words of a text row are wrapped to it, a control's are not, so a pane needs its widest control whole, or MIN_W
  for words alone: in English at 100 % 129 px (149 in German, 120 in Japanese). Where its ground leaves less, the pane
  is as wide as the ground (*cut*, the panes' own rule): a control row's words are cut with an ellipsis to its plate,
  CUT_CHARS characters of them at the least (a row's square button, a toggle's box and a list's arrowhead stay whole),
  a text row's wrapped to it, TEXT_LEAST px wide at the least; less than that hides the pane. Every row whose words
  are not all on show - a control's cut to its plate, a text row's cut at its last line (`wrap`: more lines than
  `Row.lines`), one its caller shortened (`Row.whole`: the viewer's title, the book's name, cut in the middle) - is
  noted in `Picture.cuts` with its whole words, for a tip over it (`ui.seethrough.tip_tick`). Beside a two-page
  spread on a whole screen the ground leaves a pane (less its gaps), in px at 100 %, from 118 (1920 x 1080 at 150 %)
  to 251 on the 16:9 screens - the left pane whole from some 145 up, cut below (and on 1366 x 768 in ten of the
  seventeen languages) - and 61 to 100 on the 16:10 ones, where the panes are cut but for 2560 x 1600 at 200 % (61:
  both hidden) and, in ten of the seventeen languages, 2880 x 1800 at 200 % (71: the left one hidden), where the
  first row's square button leaves no room for two characters of both Translate and Stop (tests/test_pane_room.py
  has the table).
* A pane's picture (`render`): each row a rounded plate, the rows apart by ROW_GAP of nothing (alpha 0: where the
  viewer's ground shows, a click goes to the viewer); a row may end in a square plate of its own, a button drawn as a
  glyph (`Row.square`: the circular arrow of "translate this page again"); the colours follow the ground's
  (`colours`: light on a dark ground, dark on a light one). The hit boxes of the controls come with it, in the
  picture's pixels.
* The right pane by its rule (`render_column`): a column as high as the band (`column_height`). What changes - the
  state, the pages left, the column of the pages, the status rows, the plates that open what they name (kind
  "open") - grows from the column's top down; what lasts - the foot: how much of the page is done, the mode, where
  the translator runs, the viewer, the book's pages translated, the target language and the book - stands at its
  bottom, each row at its place whatever the rows say (a row's height is that of the longest text it may say:
  `Row.alike`; one with nothing to say keeps its room). The changing rows that do not fit above the foot are left
  out, in the order the caller gives (the oldest and least urgent first, the warnings last); the foot's spare rows
  go only where the column is short, by its height alone. Among the changing rows, while a page of the book is
  known, the column of the pages of this sitting (a row of kind "stack": `Card`s drawn one under another by
  `draw_stack`; see its section): it takes the room the other rows leave and scrolls where its pages do not fit
  (`fit_column`, `Scroll`), before any other row is left out.

Every pixel size here is at 96 DPI and goes with the viewer's (`seethrough.scaled`)."""

from __future__ import annotations

import bisect
import sys
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .frames import Thumb
from .seethrough import scaled
from .ui.wrap import NO_LINE_END, NO_LINE_START

Box = tuple[int, int, int, int]

GAP = 8  # px between a pane and the capture area's edge, and at least between a pane and the page
MAX_FROM_PAGE = 300  # px at the most between a pane and the page (`place`)
PAD = 8  # px of plate before and after a row's content
ROW_PAD = 5  # px of plate above and below a row's text
ROW_GAP = 4  # px of nothing between two rows (the viewer's ground: its clicks are the viewer's)
FONT_PX = 13  # the rows' text
TOGGLE_PX = 11  # a toggle's box
LIST_MARK_PX = 14  # the room of a list's arrowhead at its plate's right end
OPEN_EDGE_PX = 1  # an "open" row's edge in the accent's colour (a button of the indicators' pane: `Row.kind`)
MIN_W, MAX_W = 120, 240  # a pane's width, whatever its rows ask
INDICATORS_W = 200  # the right pane's width (its ground less the gaps when that is less)
RADIUS = 5  # the plates' corners
ALPHA = 225  # the plates' opacity (of 255)
TEXT_LINES = 4  # the right pane's status text is wrapped into at most so many lines
ALL_LINES = 1000  # (`Row.lines`) a text row wrapped into as many lines as its words take: never cut at its last line
FOOT_SHARE = 0.5  # the right pane's foot leaves its spare rows out where it would take more of the column than this
LIST_LEAST = 72  # px of a list's words at the least (a longer name is cut with an ellipsis to the pane's width)
# A pane whose ground is narrower than its rows ask whole is as wide as the ground (`width_for`'s *cut*), its control
# rows' words cut with an ellipsis down to their first CUT_CHARS characters (or their whole words where those are
# narrower): two, in every script - in Chinese, Japanese and Korean two characters are a word, in a Latin or Cyrillic
# script the least that still tells the rows apart, beside the square button, the toggle's box and the arrowhead
# that stay whole, the whole words in a tip. At 100 % a row then takes some 70-75 px with the square button (the
# first: Translate and Stop), 55-68 a toggle, 52-65 a list. Three would hide the left pane beside a spread on a whole
# 2880 x 1800 screen at 200 % in every language but Thai (its first row then needs some 150 px of the 142 the ground
# leaves); with two it stays there in seven of the seventeen languages. Fewer than two (a letter and the
# ellipsis) say nothing of the control, and are not offered: such a ground hides the pane (2560 x 1600 at 200 %).
CUT_CHARS = 2
# The least width of a pane of words (the right one, its rows wrapped to it): four characters of a script with no
# spaces a line (FONT_PX each) and the plate's pads - a line still says a word in Japanese or Chinese, some eight
# Latin letters in English; a longer word is broken at a character (`wrap`). Narrower, the indicators would be
# fragments: the pane hides then, and the setup's lines come in their own dialog (`ui.seethrough.room_tick`).
TEXT_LEAST = 4 * FONT_PX + 2 * PAD  # 68 px

# the window's language -> the system's fonts for its script (Windows; the first found); others: Segoe UI
FONTS = {"ja": ("YuGothM.ttc", "meiryo.ttc", "msgothic.ttc"), "zh": ("msyh.ttc", "simsun.ttc"),
         "zh-tw": ("msjh.ttc", "mingliu.ttc"), "ko": ("malgun.ttf", "gulim.ttc"), "th": ("leelawui.ttf", "tahoma.ttf")}
LATIN_FONTS = ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf")
# Linux: the window's language -> fontconfig's name for it (any other: its own code, English for ""), and a letter
# the font fontconfig names must have to be taken (`_fontconfig_path`; "A" for the others)
FONTCONFIG_LANGS = {"zh": "zh-cn", "zh-tw": "zh-tw"}
FONTCONFIG_LETTERS = {"ja": "あ", "zh": "汉", "zh-tw": "漢", "ko": "한", "th": "ก"}
# Linux and macOS: the system's faces for the window's language, by file and PostScript name ("": the file's first
# face), the first there that FreeType opens and that has the language's letter taken (`_system_face`); Linux after
# fontconfig, from Debian's and Ubuntu's packages; macOS before CoreText's cascade, from the faces macOS 14 and later
# keep in /System/Library/Fonts. Traditional Chinese in Taiwan's forms (PingFang TC, Hiragino Sans CNS, Heiti TC, Noto
# Sans CJK TC), never in a Simplified face. Any other language: the Latin ones, which have Cyrillic and Vietnamese too
_NOTO_CJK = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
LINUX_FONTS: dict[str, tuple[tuple[str, str], ...]] = {
    "ja": ((_NOTO_CJK, "NotoSansCJKjp-Regular"), ("/usr/share/fonts/truetype/fonts-japanese-gothic.ttf", "")),
    "zh": ((_NOTO_CJK, "NotoSansCJKsc-Regular"), ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", "")),
    "zh-tw": ((_NOTO_CJK, "NotoSansCJKtc-Regular"),),
    "ko": ((_NOTO_CJK, "NotoSansCJKkr-Regular"), ("/usr/share/fonts/truetype/nanum/NanumGothic.ttf", "")),
    "th": (("/usr/share/fonts/truetype/noto/NotoSansThai-Regular.ttf", ""),
           ("/usr/share/fonts/truetype/tlwg/Garuda.ttf", "")),
    "": (("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", ""),
         ("/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf", ""),
         ("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "")),
}
MAC_FONTS: dict[str, tuple[tuple[str, str], ...]] = {
    "ja": (("/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc", "HiraginoSans-W3"),),
    "zh": (("/System/Library/Fonts/PingFang.ttc", "PingFangSC-Regular"),
           ("/System/Library/Fonts/Hiragino Sans GB.ttc", "HiraginoSansGB-W3"),
           ("/System/Library/Fonts/STHeiti Light.ttc", "STHeitiSC-Light")),
    "zh-tw": (("/System/Library/Fonts/PingFang.ttc", "PingFangTC-Regular"),
              ("/System/Library/Fonts/Hiragino Sans CNS.ttc", "HiraginoSansCNS-W3"),
              ("/System/Library/Fonts/STHeiti Light.ttc", "STHeitiTC-Light")),
    "ko": (("/System/Library/Fonts/AppleSDGothicNeo.ttc", "AppleSDGothicNeo-Regular"),),
    "th": (("/System/Library/Fonts/Thonburi.ttc", "Thonburi"),),
    "": (("/System/Library/Fonts/Helvetica.ttc", "Helvetica"), ("/System/Library/Fonts/Supplemental/Arial.ttf", "")),
}
# macOS: the language CoreText's cascade is asked for (`osys.macos.fonts_for`, after the regular Helvetica), and the
# region a Chinese face must be of to be taken first (`render.fonts.regional`)
CORETEXT_LANGS = {"ja": "ja", "zh": "zh-Hans", "zh-tw": "zh-Hant", "ko": "ko", "th": "th"}
CORETEXT_REGIONS = {"zh": "sc", "zh-tw": "tc"}
PANE_LETTERS = {**FONTCONFIG_LETTERS, "ru": "Ж", "vi": "ệ"}  # a letter the panes' font of a language must draw


@dataclass(frozen=True)
class Row:
    """A row of a pane: *name* what a click on it does ("" for none), *text* its words; *kind* "button" (drawn pressed
    when *on* - its plate in the accent colour: what it began is under way), "toggle" (a box ticked when *on*), "list"
    (a button that opens a list - the target languages, or a group's menu: File, Edit, ... -, its plate ending in a
    small arrowhead that says so: `LIST_MARK_PX`; a long text is cut with an ellipsis), "open" (a button of the
    indicators' pane that opens what it names - the page's lines worth a look, the new names -: a list's arrowhead and
    an edge in the accent's colour, so that it reads as one among the words) or "text" (words only); a row not
    *enabled* is drawn dim and takes no click; a *warn* row's words are orange (the page that could not be
    translated). *square*: the name of a button at the row's right end, a square plate of the row's height with a
    glyph (`GLYPHS`) and no words ("" for none), dim and taking no click when not *square_enabled*. *lang*: the
    language whose script the words are set in (`font`; "" the pane's: the window's language) - a bubble's Japanese,
    its translation; *lines*: a text row wrapped into at most so many lines (0: TEXT_LINES; ALL_LINES: as many as its
    words take), the last cut with an ellipsis where they take more; *whole*: the row's words before its caller
    shortened them to *text* ("": *text* is all of them) - the viewer's title, the book's name, cut in the middle to a
    line (`middle_cut`) -, said in a tip over the row (`Picture.cuts`); *middle*: such a row's parts (what stands
    before, the words cut in the middle, what stands after) - where the pane is drawn narrower than its caller
    reckoned with, the words are cut in the middle again for the room there is, not at the line's end on top of the
    cut they have ("Stand-in r…" never ends in a second ellipsis). A row of the right
    pane's foot (`render_column`) keeps its height whatever it says: *alike* holds the other texts it may say, and
    its plate is as high as the longest of them all wraps to; one whose *text* is "" keeps its room with nothing
    drawn (the line of the page filling in, while none is); a *spare* one is left out where the foot would take
    more than FOOT_SHARE of the column. A control row's *alike* are the other words it may say (Translate's Stop):
    the room the pane needs for it is the most any of them asks (`width_for`), so that the pane is cut or hidden
    alike whichever it says. A row of kind "stack" (the right pane's) draws its *cards* - the pages in play, the
    page on show first - as a column, one under another, as many as the room holds (`draw_stack`); its *text* is not
    drawn, and it takes no click. Its *alike* are the words its pages may
    say (the widest decides where their states may go), its *page_h* and *states_at* how `fit_column` fitted it to the
    pane's room (its pictures' height, 0: as large as the plate lets them; its states "under", "beside" or "over"
    them), its *view_h* whether it scrolls (the px its plate shows of its pages, a scrollbar at its right; 0: all its
    pages in view) and *at* where its pages in view begin (the page there, by its index in *cards*, and the px of it
    above the view; `Scroll`)."""

    name: str
    text: str
    kind: str = "button"
    on: bool = False
    enabled: bool = True
    warn: bool = False
    square: str = ""
    square_enabled: bool = True
    lang: str = ""
    lines: int = 0
    alike: tuple[str, ...] = ()
    spare: bool = False
    whole: str = ""
    middle: tuple[str, ...] = ()
    cards: tuple["Card", ...] = ()
    page_h: int = 0
    states_at: str = "under"
    view_h: int = 0
    at: tuple[int, int] = (0, 0)


@dataclass(frozen=True)
class Colours:
    plate: tuple[int, int, int]
    text: tuple[int, int, int]
    dim: tuple[int, int, int]
    accent: tuple[int, int, int]
    warn: tuple[int, int, int]  # a warn row's words (orange: Okabe-Ito's on dark, a darker one to read on light)
    done: tuple[int, int, int] = (0, 158, 115)  # a page in play done (Okabe-Ito's bluish green)


DARK = Colours(plate=(36, 36, 36), text=(232, 232, 232), dim=(140, 140, 140), accent=(86, 180, 233),
               warn=(230, 159, 0), done=(0, 178, 130))
LIGHT = Colours(plate=(232, 232, 232), text=(28, 28, 28), dim=(110, 110, 110), accent=(0, 114, 178),
                warn=(166, 86, 0), done=(0, 128, 92))


def colours(ground: tuple[int, int, int] | None) -> Colours:
    """The panes' colours on the viewer's *ground* (RGB; None: not one colour - taken as dark)."""
    if ground is None:
        return DARK
    r, g, b = ground
    return LIGHT if 0.299 * r + 0.587 * g + 0.114 * b >= 128 else DARK


@dataclass(frozen=True)
class Picture:
    """A pane's picture: premultiplied BGRA (H, W, 4) and the hit boxes of its controls, (name, box) in its pixels;
    for the right pane's column (`render_column`) the boxes of its foot's rows too, from the top down (*foot*: each
    row's room, whether it says anything now or not); *cuts*: (its plate's box, its whole words) of each row whose
    words are not all on show - a control's cut with an ellipsis to its plate, a text row's cut at its last line, one
    its caller shortened (`Row.whole`) - (a tip says them: `ui.seethrough.tip_tick`); *stack*: the plate of the
    pages in play where the column shows them (a row of kind "stack"), else None; *scroll*: where that column scrolls,
    how (`Scroll`), else None."""

    bgra: np.ndarray
    hits: tuple[tuple[str, Box], ...]
    foot: tuple[Box, ...] = ()
    cuts: tuple[tuple[Box, str], ...] = ()
    stack: Box | None = None
    scroll: "Scroll | None" = None

    def cut_at(self, x: int, y: int) -> tuple[Box, str] | None:
        """The row cut at (*x*, *y*) of the picture: (its plate's box, its whole words); None for none."""
        for box, words in self.cuts:
            if box[0] <= x < box[2] and box[1] <= y < box[3]:
                return box, words
        return None

    @property
    def size(self) -> tuple[int, int]:
        return int(self.bgra.shape[1]), int(self.bgra.shape[0])

    def hit(self, x: int, y: int) -> str:
        """The control at (*x*, *y*) of the picture, "" for none."""
        for name, (left, top, right, bottom) in self.hits:
            if left <= x < right and top <= y < bottom:
                return name
        return ""


# ------------------------------------------------------------------ fonts
def _font_dirs() -> list[Path]:
    from .render.fonts import _system_font_dirs

    return _system_font_dirs()


def _fontconfig_path(language: str) -> str | None:
    """(Linux) The font fontconfig names for the window's *language* (`osys.fontconfig`: the desktop's sans for
    it, `FONTCONFIG_LANGS`) where it has the language's letter (`FONTCONFIG_LETTERS`); None elsewhere."""
    from .osys import fontconfig
    from .render.fonts import covers

    path = fontconfig.match(f"sans-serif:lang={FONTCONFIG_LANGS.get(language, language or 'en')}")
    return path if path is not None and covers(path, FONTCONFIG_LETTERS.get(language, "A")) else None


def _system_face(language: str) -> str | None:
    """(Linux, macOS) The first of the system's faces for the window's *language* (`LINUX_FONTS`, `MAC_FONTS`: by
    PostScript name in a collection) that is there, that FreeType opens and that has the language's letter; on macOS
    then CoreText's cascade for it (`osys.macos.fonts_for`; for Chinese a face of its region first). None for none."""
    from .render.fonts import _face_named, _opens, covers, regional

    letter = PANE_LETTERS.get(language, "A")
    mac = sys.platform == "darwin"
    table = MAC_FONTS if mac else LINUX_FONTS
    for file, postscript in table.get(language, ()) + table[""]:
        if not Path(file).is_file():
            continue
        path = _face_named(file, postscript) if postscript else file
        if path is not None and _opens(path) and covers(path, letter):
            return path
    if not mac:
        return None
    from .osys import macos
    from .render.fonts import _face_by_postscript

    region, others = CORETEXT_REGIONS.get(language, ""), []
    for file, postscript in macos.fonts_for(letter, CORETEXT_LANGS.get(language, language or "en"), "Helvetica"):
        path = _face_by_postscript(file, postscript)
        if Path(file).is_file() and covers(path, letter) and _opens(path):
            if not region or regional(region, postscript):
                return path
            others.append(path)
    return others[0] if others else None


@lru_cache(maxsize=16)
def font_path(language: str) -> str | None:
    """The system font the panes' text in the window's *language* is set in ("path#index" for a face of a
    collection); None: Pillow's own. On Linux the one fontconfig names for the language (`_fontconfig_path`), then
    the known files (`_system_face`); on macOS the known faces, then CoreText's (`_system_face`); else (Windows, and
    where those have none) the first of Windows' files there (`FONTS`, then `LATIN_FONTS`)."""
    asked = _fontconfig_path(language)
    if asked is not None:
        return asked
    if sys.platform != "win32":
        found = _system_face(language)
        if found is not None:
            return found
    names = FONTS.get(language, ()) + LATIN_FONTS
    for name in names:
        for folder in _font_dirs():
            path = folder / name
            if path.is_file():
                return str(path)
    return None


@lru_cache(maxsize=32)
def font(language: str, px: int) -> Any:
    path = font_path(language)
    if path is not None:
        from .render.fonts import split_face

        file, index = split_face(path)
        try:
            return ImageFont.truetype(file, px, index=index)
        except OSError:
            pass
    return ImageFont.load_default(px)


def letters_missing(language: str) -> bool:
    """Whether the panes' font of the window's *language* lacks the language's letter (`PANE_LETTERS`): no font here
    has its script, and the panes' words would come out as empty boxes."""
    from .render.fonts import covers

    letter = PANE_LETTERS.get(language)
    if letter is None:
        return False
    path = font_path(language)
    return not (path and covers(path, letter))


NO_SUCH_CHARACTER = "\U000F0000"  # (`has_glyph`) a character no font of the panes has: what the font draws for none


@lru_cache(maxsize=4096)
def has_glyph(language: str, ch: str) -> bool:
    """Whether the panes' font of *language* (`font`; "" the English one) draws the character *ch*: what it draws for
    it is not what it draws for a character it has none for (its box of a missing glyph). A row whose words mix
    scripts - a name as the book writes it in a row of the window's words - picks its `Row.lang` by this
    (`ui.new_names.offer_row`): the panes set a row in one font, with no fallback to another. A space is drawn."""
    if ch.isspace():
        return True
    face = font(language, FONT_PX)
    try:
        return bytes(face.getmask(ch)) != bytes(face.getmask(NO_SUCH_CHARACTER))
    except (OSError, ValueError):
        return False


def covers(language: str, text: str) -> bool:
    """Whether the panes' font of *language* draws every character of *text* (`has_glyph`)."""
    return all(has_glyph(language, ch) for ch in dict.fromkeys(text))


# ------------------------------------------------------------------ sizes
@lru_cache(maxsize=8192)
def _text_w(face: Any, text: str) -> int:
    """*text*'s width at *face* (kept: the same rows are measured again at each redraw, a scroll of the column's)."""
    return int(np.ceil(face.getlength(text))) if text else 0


def _lead(row: Row, dpi: float) -> int:
    """The room before a row's text: a toggle's box and its gap."""
    if row.kind == "toggle":
        return scaled(TOGGLE_PX + 6, dpi)
    return 0


def row_height(face: Any, dpi: float, lines: int = 1) -> int:
    ascent, descent = face.getmetrics()
    return lines * (ascent + descent) + 2 * scaled(ROW_PAD, dpi)


def cut_least(face: Any, text: str) -> int:
    """The px *text* takes at *face* cut as far as a control row's words are cut (`cut`): its first CUT_CHARS
    characters and the ellipsis, or the whole text where that is narrower."""
    return min(_text_w(face, text), _text_w(face, text[:CUT_CHARS].rstrip() + "..."))


def width_for(rows: list[Row], language: str, dpi: float, room: int | None = None, fill: bool = False,
              cut: bool = False) -> int | None:
    """The width a pane of *rows* takes (at *dpi*): its widest row (its text, a toggle's box, a list's mark, a
    square button, PAD each side), between MIN_W and MAX_W - with *fill*, INDICATORS_W whatever its rows say (the
    indicators: a width that does not change with what they say) -, and no wider than *room* (the px its ground leaves
    it; None: any). A text row's words are wrapped to the width, a control's are not: so the least it needs is its
    widest control row (each with the most its `Row.alike` words ask), or MIN_W - None when *room* is less than that
    (the pane hides). With *cut* (the panes' rule, `ui.seethrough.panes_tick`), a *room* less than that still takes the
    pane, as wide as the room, where it is no less than its least: each control row's first CUT_CHARS characters (or
    its whole words, where narrower) with the ellipsis and the rest of the row whole (`cut_least`; `render` cuts the
    words to it), and TEXT_LEAST for a pane with text rows. Where the room is enough for the rows whole, *cut*
    changes nothing."""
    face = font(language, scaled(FONT_PX, dpi))
    widest = 0
    need = scaled(MIN_W, dpi)
    least = scaled(TEXT_LEAST, dpi) if any(row.kind in ("text", "stack") for row in rows) else 0
    pads = 2 * scaled(PAD, dpi)
    square = row_height(face, dpi) + scaled(ROW_GAP, dpi)  # (a row's square button and the gap before it)
    for row in rows:
        row_face = font(row.lang, scaled(FONT_PX, dpi)) if row.lang else face
        extra = _lead(row, dpi) + (scaled(LIST_MARK_PX, dpi) if row.kind in ("list", "open") else 0) + \
            (square if row.square else 0)
        width = _text_w(row_face, row.text) + extra + pads
        widest = max(widest, width)
        if row.kind in ("text", "stack"):
            continue
        whole = max([width] + [_text_w(row_face, text) + extra + pads for text in row.alike])
        if row.kind in ("list", "open"):  # (a long name before the mark is cut: "Portuguese (Bra...")
            need = max(need, min(whole, extra + pads + scaled(LIST_LEAST, dpi)))
        else:
            need = max(need, whole)
        least = max(least, extra + pads + max(cut_least(row_face, text) for text in (row.text, *row.alike)))
    width = max(need, scaled(INDICATORS_W, dpi) if fill else min(scaled(MAX_W, dpi), widest))
    if room is None:
        return width
    if room >= need:
        return min(width, room)
    return room if cut and room >= least else None


def rooms(size: tuple[int, int], page: Box, dpi: float, columns: tuple[int, int] | None = None) -> tuple[int, int]:
    """The px the ground left and right of *page* leaves a pane in a frame of *size* whose capture area spans the
    *columns* (x from, x to; None: the whole frame): from the area's edge to the page, less GAP each side."""
    gap = scaled(GAP, dpi)
    first, last = columns if columns is not None else (0, size[0])
    return page[0] - first - 2 * gap, last - page[2] - 2 * gap


def wrap(face: Any, text: str, width: int, most: int = TEXT_LINES) -> list[str]:
    """*text* broken into lines no wider than *width* at *face* (at spaces; a word wider than that, or text with no
    spaces - Japanese, Chinese, Thai -, at any character), at most *most* lines, the last cut with an ellipsis."""
    return wrapped(face, text, width, most)[0]


def wrapped(face: Any, text: str, width: int, most: int = TEXT_LINES) -> tuple[list[str], bool]:
    """(`wrap`'s lines, whether the last was cut: the words take more than *most* lines - not all of them are on
    show, `Picture.cuts`)."""
    lines: list[str] = []
    for paragraph in text.splitlines() or [""]:
        line = ""
        for piece in fitted_pieces(face, paragraph, width):
            trial = line + piece
            if line and _text_w(face, trial.rstrip()) > width:
                lines.append(line.rstrip())
                line = piece.lstrip()
            else:
                line = trial
            while len(line.rstrip()) > 1 and _text_w(face, line.rstrip()) > width:  # (a word wider than a line)
                head = line.rstrip()
                while len(head) > 1 and _text_w(face, head) > width:
                    head = head[:-1]
                lines.append(head)
                line = line[len(head):]
        lines.append(line.rstrip())
    cut_off = len(lines) > most
    if cut_off:
        lines = lines[:most]
        last = lines[-1]
        while last and _text_w(face, last + "...") > width:
            last = last[:-1]
        lines[-1] = last + "..."
    return [ln for ln in lines if ln] or [""], cut_off


def cut(face: Any, text: str, width: int) -> str:
    """*text* as it fits *width* at *face*: whole, or cut with an ellipsis."""
    if _text_w(face, text) <= width:
        return text
    while text and _text_w(face, text.rstrip() + "...") > width:
        text = text[:-1]
    return text.rstrip() + "..."


def fitted_pieces(face: Any, text: str, width: int) -> list[str]:
    """*text*'s pieces (`_pieces`) as `wrapped` lays them in lines *width* px wide at *face*: what no-break spaces join
    kept as one where it fits a line, else at its spaces as any words (a time left never broken at a character)."""
    out: list[str] = []
    for piece in _pieces(text):
        if "\u00a0" in piece and _text_w(face, piece.rstrip()) > width:
            out.extend(_pieces(piece.replace("\u00a0", " ")))
        else:
            out.append(piece)
    return out


def _pieces(text: str) -> list[str]:
    """*text* as the pieces a line may break after: words with their space, or single characters where a script
    writes no spaces - what may not begin a line (a closing bracket, a stop, a small kana, the long vowel mark) kept
    with the piece before it, what may not end one (an opening bracket) with the piece after it, as the window's own
    lines are broken (`ui.wrap.NO_LINE_START`, `NO_LINE_END`): "（ページ）。" never leaves "）。" at a line's start. A number
    stays with the unit written after its space in such a script ("（4 秒）" is one piece), and what no-break spaces join
    is one piece in any script ("約 3 分 10 秒" so written: the time left, `ui.seethrough.time_left`)."""
    out: list[str] = []
    word = ""
    for ch in text:
        if ch == " ":
            out.append(word + " ")
            word = ""
        elif ord(ch) >= 0x0E00 and not ch.isascii():  # (Thai, CJK and the like: a break may come anywhere)
            if word:
                out.append(word)
                word = ""
            out.append(ch)
        else:
            word += ch
    if word:
        out.append(word)
    glued: list[str] = []
    for piece in out:  # (pieces a no-break space joins: one)
        if glued and (glued[-1].endswith("\u00a0") or piece.startswith("\u00a0")):
            glued[-1] += piece
        else:
            glued.append(piece)
    kept: list[str] = []
    for piece in glued:
        if kept and not kept[-1].endswith(" ") and (piece[:1] in NO_LINE_START or kept[-1][-1:] in NO_LINE_END):
            kept[-1] += piece
        elif kept and kept[-1][-2:-1].isdigit() and kept[-1].endswith(" ") and ord(piece[:1] or " ") >= 0x0E00:
            kept[-1] += piece  # (a number and the unit after its space, "4 秒": never apart)
        else:
            kept.append(piece)
    return kept


# ------------------------------------------------------------------ the picture
GLYPHS = ("again",)  # the glyphs a square button may have (`glyph`)


@lru_cache(maxsize=16)
def glyph(name: str, size: int, ink: tuple[int, int, int], dpi: float) -> Image.Image:
    """A square button's glyph, *size* px square, in *ink* (RGBA, transparent around it), drawn here at four times
    the size and brought down (smooth edges). "again": a circular arrow - a ring open at its top right, the arrow's
    head at its upper end pointing on round the ring, clockwise (translate this page again)."""
    if name not in GLYPHS:
        raise ValueError(f"no glyph {name!r}")
    big = size * 4
    mask = Image.new("L", (big, big), 0)
    draw = ImageDraw.Draw(mask)
    centre = big / 2
    radius = big * 0.23
    stroke = max(4, round(big * 0.075))
    start, end = -40.0, 250.0  # (degrees from three o'clock, clockwise: the ring from half past one round to eleven)
    draw.arc((centre - radius - stroke / 2, centre - radius - stroke / 2, centre + radius + stroke / 2,
              centre + radius + stroke / 2), start, end, fill=255, width=stroke)
    theta = np.radians(end)
    at = np.array((centre + radius * np.cos(theta), centre + radius * np.sin(theta)))
    on = np.array((-np.sin(theta), np.cos(theta)))  # (the way round the ring, clockwise on the screen)
    out = np.array((np.cos(theta), np.sin(theta)))  # (away from the centre)
    length, half = big * 0.17, big * 0.14
    head = [tuple(at + on * length), tuple(at + out * half - on * length * 0.25),
            tuple(at - out * half - on * length * 0.25)]
    draw.polygon(head, fill=255)
    mask = mask.resize((size, size), Image.Resampling.LANCZOS)
    mark = Image.new("RGBA", (size, size), (*ink, 0))
    mark.putalpha(mask)
    return mark


# ------------------------------------------------------------------ the column of the pages (the right pane)
# The right pane's row of the pages of this sitting (`Row.cards`, kind "stack"): a column of their pictures, one under
# another, each whole - the page on show at the top, then the pages still to do in the backlog's order of work, then the
# others, the most recent first -, with its state: a mark (`Card.state`: working - a ring filled as far as its lines are
# -, waiting - two bars, the picture a little greyer and dimmer -, done - a tick -, failed - an exclamation mark) and
# its word, always ("working 3/12", "finishing", "paused", "done", "not done"); the page at work framed in the accent's
# colour, a page caught on sight with a dashed edge. The pictures are as wide as the plate lets them (at most
# PAGE_MOST_H of that width high: a spread whole, a single page as high and narrower) while every page given fits; where
# they do not, all of them smaller alike, down to FLOOR_H high (the 1.0.x series' cells: a single page 58 x 80, a spread
# about 116 x 80); where they do not fit even so, the column scrolls (`fit_column`, `scrolled`: a scrollbar at the
# plate's right, `Scroll`; only the pages in its view are drawn) - no page is left out. Each page's state is under its
# picture; where that does not let every page fit but the state beside the picture (its right, the picture at the left)
# would, and the widest word the column can say fits there whole, beside it; else, where that would, over the picture's
# foot on a strip of the plate (`Row.states_at`, by the room and the widest word: `Row.alike`).
STATES = ("working", "waiting", "done", "failed")
CARD_ASPECT = 0.7  # a page whose picture has not come yet: a page's shape
PAGE_MOST_H = 0.66  # a page's picture at most this much of the column's width high (a spread of two pages whole)
FLOOR_H = 80  # px: the pictures made smaller to fit no lower than this (the 1.0.x series' cell, a single page 58 x 80)
STATES_AT = ("under", "beside", "over")  # where a page's state goes, the first that lets the most pages fit
STACK_PAD = 5  # px of plate above the first page and under the last
SCROLL_W = 6  # px: the scrollbar of a column whose pages do not all fit at FLOOR_H (at the plate's right, in its PAD)
SCROLL_GAP = 4  # px between the pages and the scrollbar
THUMB_LEAST = 18  # px: the scrollbar's thumb no shorter than this
SCROLL_TRACK_ALPHA = 90  # the scrollbar's track: the dim colour this opaque (the thumb: the text's colour, opaque)
SCROLL_GRIP = 6  # px left of the scrollbar that a press takes for it too (a thin bar is hard to hit)
# the hit names of a column that scrolls (`Picture.hits`): its thumb, its track, its plate (the wheel over it)
SCROLL_THUMB, SCROLL_TRACK, COLUMN = "scroll_thumb", "scroll_track", "column"
PAGE_GAP = 4  # px between a page's state and the next page's picture
WORD_GAP = 2  # px between a page's picture and its state's line, and between its mark and its word
MARK_PX = 15  # a page's mark: a disc before its word
FRAME_PX = 2  # the page at work's frame (the accent's colour), outside its picture
WAIT_GREY = 0.55  # a page waiting: its picture this much towards its grey ...
WAIT_DIM = 0.22  # ... and this much of the plate's colour over it (greyer and dimmer, still recognisable)
Quad = tuple[tuple[int, int], tuple[int, int], tuple[int, int], tuple[int, int]]  # top left, top right, bottom right,
# bottom left


@dataclass(frozen=True)
class Card:
    """A page of the column: its picture (None: none yet - a plain one of *aspect*), its *state* (`STATES`), its
    *word* (in the window's language, with its lines done where they are known: "working 3/12", "finishing" once they
    all are and the page is being completed), its lines done of its lines (*done*, *total*: 0 of 0 not known), whether
    it is the page on show (*front*) and whether it was caught on sight (*provisional*: a dashed edge)."""

    thumb: Thumb | None
    state: str
    word: str = ""
    done: int = 0
    total: int = 0
    front: bool = False
    provisional: bool = False
    aspect: float = CARD_ASPECT


@dataclass(frozen=True)
class PagePlace:
    """Where a page of the column goes, from the row's top: its picture's box, its mark's middle, its word's top left,
    the room its word has and its slot's top and end (from its picture's edge, or its state's, to the next's)."""

    picture: tuple[int, int, int, int]
    mark: tuple[float, float]
    word: tuple[int, int]
    room: int
    top: int = 0
    end: int = 0


def _picture_size(card: Card, width: int, most_h: float | None = None) -> tuple[int, int]:
    """*card*'s picture's size in a box *width* px wide and *most_h* high (None: PAGE_MOST_H of the width): as wide as
    that, at most that high, its shape kept."""
    aspect = card.thumb.w / max(1, card.thumb.h) if card.thumb is not None else (card.aspect or CARD_ASPECT)
    w, h = float(width), width / max(0.05, aspect)
    most = width * PAGE_MOST_H if most_h is None else most_h
    if h > most:
        h, w = most, most * aspect
    return max(1, round(w)), max(1, round(h))


def page_box(width: int, dpi: float, page_h: int = 0) -> tuple[int, int, int]:
    """The box a column *width* px wide gives each page's picture, and the most its pictures may be high: (its width,
    its height, the full height) - the plate's width less its PAD and the frame's room each side, PAGE_MOST_H of that
    high, or *page_h* high where that is less (`Row.page_h`; 0: the full height) and as wide as that height needs."""
    inner = max(1, width - 2 * scaled(PAD, dpi) - 2 * scaled(FRAME_PX, dpi))
    full = max(1, round(inner * PAGE_MOST_H))
    high = min(full, page_h) if page_h > 0 else full
    return min(inner, max(1, round(high / PAGE_MOST_H))), high, full


def stack_layout(cards: tuple[Card, ...], width: int, dpi: float, face: Any, page_h: int = 0,
                 states_at: str = "under") -> tuple[list[PagePlace], int]:
    """Where *cards* go on a column row *width* px wide (the row's top at 0), the page on show first, each picture in
    the box `page_box` gives (*page_h*), PAGE_GAP between the pages: its state (the mark, then the word, in *face*)
    *states_at* - "under" the picture (the picture in the middle of the plate), "beside" it (the picture at the left,
    its state at its right, in the middle of its height) or "over" its foot (the picture in the middle, its state on a
    strip at its bottom). Where the pages end."""
    pad = scaled(PAD, dpi)
    frame = scaled(FRAME_PX, dpi)
    bw, bh, _full = page_box(width, dpi, page_h)
    inner = max(1, width - 2 * pad - 2 * frame)
    ascent, descent = face.getmetrics()
    line_h = max(scaled(MARK_PX, dpi), ascent + descent)
    r = scaled(MARK_PX, dpi) / 2
    gap = scaled(WORD_GAP, dpi)
    places: list[PagePlace] = []
    y = scaled(STACK_PAD, dpi) - scaled(PAGE_GAP, dpi)
    for card in cards:
        y += scaled(PAGE_GAP, dpi)
        w, h = _picture_size(card, bw, bh)
        if states_at == "beside":
            x0 = pad + frame
            high = max(h + 2 * frame, line_h)
            box = (x0, y + (high - h) // 2, x0 + w, y + (high - h) // 2 + h)
            line = y + (high - line_h) / 2
            mark_x = x0 + w + frame + gap + r
            end = y + high
        else:
            x0 = pad + frame + (inner - w) // 2
            box = (x0, y + frame, x0 + w, y + frame + h)
            if states_at == "over":
                line = y + frame + h - line_h
                mark_x = x0 + gap + r
                end = y + 2 * frame + h
            else:
                line = y + 2 * frame + h + gap
                mark_x = x0 + r  # (under the picture's left edge)
                end = round(line + line_h)
        word = (round(mark_x + r + gap), round(line + (line_h - (ascent + descent)) / 2))
        places.append(PagePlace(box, (mark_x, line + line_h / 2), word, max(0, width - pad - word[0]), y, end))
        y = end
    return places, y


def stack_height(row: Row, width: int, dpi: float, face: Any) -> int:
    """The px a column row takes: its pages (`stack_layout`) and STACK_PAD under them; one that scrolls, its
    plate's (`Row.view_h`)."""
    if row.view_h > 0:
        return row.view_h
    _places, end = stack_layout(row.cards, width, dpi, face, row.page_h, row.states_at)
    return end + scaled(STACK_PAD, dpi)


def fewer(row: Row) -> Row | None:
    """*row*'s column with its last page left out, for a pane whose room does not hold them all (the window orders
    them so that the last is the one that matters least: the page finished longest ago); None where only the page on
    show is left."""
    if len(row.cards) <= 1:
        return None
    return replace(row, cards=row.cards[:-1])


def pages_w(row: Row, width: int, dpi: float) -> int:
    """The px of a column row *width* px wide its pages are laid out in: the whole, less the scrollbar's room where it
    scrolls (`Row.view_h`)."""
    return width - (scaled(SCROLL_W + SCROLL_GAP, dpi) if row.view_h > 0 else 0)


def fit_column(row: Row, width: int, dpi: float, face: Any, room: int, scrolls: bool = True) -> Row:
    """*row*'s column as it fits *room* px: every page in play with its pictures as large as they may be (`page_box`)
    and its states under them where that fits; else the pictures smaller alike, as large as fits, down to FLOOR_H,
    the states where the first of STATES_AT lets every page fit (beside only where the widest word the column can say
    - its pages' and *row*'s `alike` - fits there whole). Where they do not fit even so, the column SCROLLS (*scrolls*;
    `Row.view_h`: its plate *room* px high, a scrollbar at its right): its pictures FLOOR_H high, the states where
    their pages take the least height (beside, over or under, in STATES_AT's order where they take the same, beside
    only where the widest word fits there whole). Without *scrolls*, a page less instead (`fewer`) and so again, down
    to the page on show alone; so too where the room does not hold one page at FLOOR_H (its state under it). The room
    below its pages is STACK_PAD."""
    _bw, _bh, full = page_box(width, dpi)
    floor = min(full, scaled(FLOOR_H, dpi))
    widest = max([_text_w(face, w) for w in (*row.alike, *(card.word for card in row.cards)) if w] or [0])

    def fits(candidate: Row, high: int, at: str) -> bool:
        places, end = stack_layout(candidate.cards, width, dpi, face, 0 if high >= full else high, at)
        if at != "under" and any(place.room < widest for place in places):
            return False
        return end + under <= room

    candidate = row
    step = floor + 2 * scaled(FRAME_PX, dpi) + scaled(PAGE_GAP, dpi)  # (a page at the least: its state over it)
    under = scaled(STACK_PAD, dpi)
    while True:
        most = (room - under - scaled(STACK_PAD, dpi) + scaled(PAGE_GAP, dpi)) // max(1, step)
        if len(candidate.cards) > max(1, most):  # (more pages than could fit in any way: scrolled, or a page less)
            if scrolls and most >= 1:
                return scrolled(candidate, width, dpi, face, room, floor, widest)
            smaller = fewer(candidate)
            if smaller is not None:
                candidate = smaller
                continue
        for at in STATES_AT:
            if not fits(candidate, floor, at):
                continue
            low, high = floor, full  # (the largest height that fits: a smaller one fits too)
            while low < high:
                mid = (low + high + 1) // 2
                if fits(candidate, mid, at):
                    low = mid
                else:
                    high = mid - 1
            return replace(candidate, page_h=0 if low >= full else low, states_at=at, view_h=0)
        if scrolls and most >= 1 and len(candidate.cards) > 1:
            return scrolled(candidate, width, dpi, face, room, floor, widest)
        smaller = fewer(candidate)
        if smaller is None:
            return replace(candidate, page_h=floor, states_at="under", view_h=0)
        candidate = smaller


def scrolled(row: Row, width: int, dpi: float, face: Any, room: int, floor: int, widest: int) -> Row:
    """(`fit_column`) *row* as a column that scrolls in a plate *room* px high: its pictures *floor* px high in the
    width the scrollbar leaves (`pages_w`), their states where their pages take the least height (beside only where
    *widest* fits there whole)."""
    inner = width - scaled(SCROLL_W + SCROLL_GAP, dpi)
    best: tuple[int, int, str] | None = None
    for k, at in enumerate(STATES_AT):
        places, end = stack_layout(row.cards[:2], inner, dpi, face, floor, at)  # (each page as high as the next)
        if at != "under" and any(place.room < widest for place in places):
            continue
        if best is None or (end, k) < best[:2]:
            best = (end, k, at)
    return replace(row, page_h=floor, states_at=best[2] if best is not None else "under", view_h=max(1, room))


@dataclass(frozen=True)
class Scroll:
    """A column that scrolls, as drawn (`Picture.scroll`; `ui.side_model.ColumnScroll` keeps where the reader put
    it): *offset* the px of its pages above the view, *content* their whole height, *view* the box of the picture
    they are seen in, *track* the scrollbar's box, *thumb* its thumb's, *tops* each page's top in the pages' height
    (its slot: from the previous page's end, in the order of `Row.cards`) and *step* the px a notch of the wheel moves
    them (a page's slot)."""

    offset: int
    content: int
    view: Box
    track: Box
    thumb: Box
    tops: tuple[int, ...]
    step: int

    @property
    def most(self) -> int:
        """The largest *offset*: the last page's end at the view's foot."""
        return max(0, self.content - (self.view[3] - self.view[1]))

    def offset_at(self, index: int, within: int) -> int:
        """The offset that puts the page *index* (`Row.at`) *within* px above the view's top, kept in reach."""
        top = self.tops[index] if 0 <= index < len(self.tops) else 0
        return max(0, min(self.most, top + within))

    def at(self, offset: int) -> tuple[int, int]:
        """`Row.at` for *offset*: the last page whose slot begins at it or above, and the px of it above the view."""
        offset = max(0, min(self.most, int(offset)))
        index = max(0, bisect.bisect_right(self.tops, offset) - 1)
        return index, offset - (self.tops[index] if self.tops else 0)

    def thumb_to(self, top: int) -> int:
        """The offset that puts the thumb's top at *top* (the picture's px)."""
        room = (self.track[3] - self.track[1]) - (self.thumb[3] - self.thumb[1])
        if room <= 0:
            return 0
        share = (top - self.track[1]) / room
        return max(0, min(self.most, round(share * self.most)))


def scroll_of(row: Row, top: int, height: int, width: int, dpi: float, face: Any) -> Scroll:
    """The scroll of the column *row* (`Row.view_h` > 0) whose plate is *height* px high from *top* of a picture
    *width* px wide: its pages laid out (`stack_layout`) in the width the scrollbar leaves, the view STACK_PAD inside
    the plate at its top and foot, the scrollbar at the plate's right in its PAD, its thumb as long as the share of the
    pages in view (THUMB_LEAST at the least) and where the share above it says, the offset from `Row.at`."""
    pad = scaled(STACK_PAD, dpi)
    places, end = stack_layout(row.cards, pages_w(row, width, dpi), dpi, face, row.page_h, row.states_at)
    tops = tuple(place.top - pad for place in places)  # (the pages' height from the first's top)
    view = (0, top + pad, width, top + height - pad)
    seen = max(1, view[3] - view[1])
    content = max(end - pad, seen)
    step = (tops[1] - tops[0]) if len(tops) > 1 else seen
    right = width - scaled(PAD, dpi) // 2
    track = (right - scaled(SCROLL_W, dpi), view[1], right, view[3])
    long = max(scaled(THUMB_LEAST, dpi), round((track[3] - track[1]) * min(1.0, seen / max(1, content))))
    scroll = Scroll(0, content, view, track, track, tops, max(1, step))
    offset = scroll.offset_at(*row.at)
    room = (track[3] - track[1]) - long
    thumb_top = track[1] + (round(room * offset / scroll.most) if scroll.most else 0)
    return replace(scroll, offset=offset, thumb=(track[0], thumb_top, track[2], thumb_top + long))


@lru_cache(maxsize=64)
def _card_picture(thumb: Thumb | None, size: tuple[int, int], waiting: bool,
                  plate: tuple[int, int, int]) -> Image.Image:
    """A page's picture *size* px large (its page's, or plain), greyer and dimmer where it is *waiting*: RGBA."""
    import cv2

    w, h = size
    if thumb is None:
        flat = np.full((h, w, 3), [int(c * 0.55 + 128 * 0.45) for c in plate], np.uint8)
    else:
        flat = np.frombuffer(thumb.rgb, np.uint8).reshape(thumb.h, thumb.w, 3)
        flat = cv2.resize(flat, (w, h), interpolation=cv2.INTER_AREA if thumb.w >= w else cv2.INTER_LINEAR)
    if waiting:
        grey = np.repeat(cv2.cvtColor(flat, cv2.COLOR_RGB2GRAY)[..., None], 3, axis=2).astype(np.float32)
        mixed = flat.astype(np.float32) * (1 - WAIT_GREY) + grey * WAIT_GREY
        flat = (mixed * (1 - WAIT_DIM) + np.array(plate, np.float32) * WAIT_DIM).astype(np.uint8)
    rgba = np.dstack([flat, np.full((h, w), 255, np.uint8)])
    return Image.fromarray(np.ascontiguousarray(rgba), "RGBA")


def _edge(draw: Any, quad: Quad, ink: tuple[int, ...], width: int, dash: int = 0) -> None:
    """*quad*'s edge, whole or in dashes *dash* px long."""
    corners = [*quad, quad[0]]
    for (ax, ay), (bx, by) in zip(corners, corners[1:]):
        if not dash:
            draw.line((ax, ay, bx, by), fill=ink, width=width)
            continue
        length = max(1.0, float(np.hypot(bx - ax, by - ay)))
        for start in np.arange(0.0, length, 2 * dash):
            end = min(length, start + dash)
            draw.line((ax + (bx - ax) * start / length, ay + (by - ay) * start / length,
                       ax + (bx - ax) * end / length, ay + (by - ay) * end / length), fill=ink, width=width)


def _mark(draw: Any, card: Card, centre: tuple[float, float], dpi: float, scheme: Colours) -> None:
    """A page's state at *centre*: a disc (`STATES`; see the section's comment)."""
    r = scaled(MARK_PX, dpi) / 2
    cx, cy = centre
    disc = (cx - r, cy - r, cx + r, cy + r)
    line = max(1, scaled(2, dpi))
    if card.state == "working":
        draw.ellipse(disc, fill=(*scheme.plate, 255), outline=(*scheme.accent, 255), width=line)
        if card.total > 0:
            inner = (cx - r + line + 1, cy - r + line + 1, cx + r - line - 1, cy + r - line - 1)
            share = max(0.0, min(1.0, card.done / card.total))
            if share >= 1.0:
                draw.ellipse(inner, fill=(*scheme.accent, 255))
            elif share > 0.0:
                draw.pieslice(inner, -90, -90 + 360 * share, fill=(*scheme.accent, 255))
    elif card.state == "done":
        draw.ellipse(disc, fill=(*scheme.done, 255))
        draw.line((cx - r * 0.45, cy + r * 0.02, cx - r * 0.1, cy + r * 0.38, cx + r * 0.5, cy - r * 0.35),
                  fill=(*scheme.plate, 255), width=line, joint="curve")
    elif card.state == "failed":
        draw.ellipse(disc, fill=(*scheme.warn, 255))
        draw.line((cx, cy - r * 0.5, cx, cy + r * 0.12), fill=(*scheme.plate, 255), width=line)
        draw.ellipse((cx - line / 2, cy + r * 0.3, cx + line / 2, cy + r * 0.3 + line), fill=(*scheme.plate, 255))
    else:  # (waiting: paused behind the page on show, or the whole work paused)
        draw.ellipse(disc, fill=(*scheme.dim, 255))
        bar, gap = max(1, round(r * 0.28)), max(1, round(r * 0.22))
        for x in (cx - gap - bar, cx + gap):
            draw.rectangle((x, cy - r * 0.45, x + bar, cy + r * 0.45), fill=(*scheme.plate, 255))


def _put(image: Image.Image, picture: Image.Image, at: tuple[int, int]) -> None:
    """*picture* composited on *image* at *at*, what lies outside *image* left out (PIL takes no place above or left
    of it)."""
    x, y = at
    left, top = max(0, -x), max(0, -y)
    right = min(picture.width, image.width - x)
    bottom = min(picture.height, image.height - y)
    if right > left and bottom > top:
        image.alpha_composite(picture, (x + left, y + top), (left, top, right, bottom))


def draw_stack(image: Image.Image, row: Row, top: int, width: int, dpi: float, scheme: Colours, face: Any,
               scroll: Scroll | None = None) -> int:
    """*row*'s pages (`stack_layout`, as `fit_column` fitted them) on *image* from *top* down, the page on show first:
    each picture whole, edged - the page at work in the accent's colour FRAME_PX wide, the others thin in the dim
    colour, in dashes for a page caught on sight -, its mark and its word (the word cut with an ellipsis only where the
    plate is too narrow for it; over the picture's foot on a strip of the plate). Where the column scrolls (*scroll*,
    `scroll_of`), only the pages in its view, *scroll.offset* px of them above it, cut at the view's edges, and the
    scrollbar: its track and its thumb. Where the pages end, from *top* (the view's foot where it scrolls)."""
    places, end = stack_layout(row.cards, pages_w(row, width, dpi), dpi, face, row.page_h, row.states_at)
    target, shift = image, top
    shown = range(len(places))
    if scroll is not None:  # (drawn on a layer of the view's size: what lies beyond it is cut)
        view_h = scroll.view[3] - scroll.view[1]
        target = Image.new("RGBA", (width, max(1, view_h)), (0, 0, 0, 0))
        shift = -scaled(STACK_PAD, dpi) - scroll.offset
        first = max(0, bisect.bisect_right(scroll.tops, scroll.offset) - 1)
        last = bisect.bisect_left(scroll.tops, scroll.offset + view_h)
        shown = range(first, min(len(places), last))
    draw = ImageDraw.Draw(target)
    thin, frame = max(1, scaled(1, dpi)), scaled(FRAME_PX, dpi)
    gap = scaled(WORD_GAP, dpi)
    ascent, descent = face.getmetrics()
    line_h = max(scaled(MARK_PX, dpi), ascent + descent)
    for k in shown:
        card, place = row.cards[k], places[k]
        x0, y0, x1, y1 = place.picture
        y0, y1 = y0 + shift, y1 + shift
        _put(target, _card_picture(card.thumb, (x1 - x0, y1 - y0), card.state == "waiting", scheme.plate), (x0, y0))
        working = card.state == "working"
        w = frame if working else thin
        ink = (*(scheme.accent if working else scheme.dim), 255)
        if card.provisional:
            half = w / 2
            quad = ((round(x0 - half), round(y0 - half)), (round(x1 - 1 + half), round(y0 - half)),
                    (round(x1 - 1 + half), round(y1 - 1 + half)), (round(x0 - half), round(y1 - 1 + half)))
            _edge(draw, quad, ink, w, max(2, scaled(3, dpi)))
        else:
            draw.rectangle((x0 - w, y0 - w, x1 - 1 + w, y1 - 1 + w), outline=ink, width=w)
        word = cut(face, card.word, place.room) if card.word else ""
        if row.states_at == "over":  # (a strip of the plate at the picture's foot, as long as its state)
            reach = min(pages_w(row, width, dpi) - scaled(PAD, dpi), max(x1, place.word[0] + _text_w(face, word) + gap))
            line = round(place.mark[1] - line_h / 2) + shift
            draw.rectangle((x0, line, reach - 1, y1 - 1), fill=(*scheme.plate, 255))
        _mark(draw, card, (place.mark[0], place.mark[1] + shift), dpi, scheme)
        if word:
            draw.text((place.word[0], place.word[1] + shift), word, font=face,
                      fill=(*(scheme.dim if card.state == "waiting" else scheme.text), 255))
    if scroll is None:
        return top + end
    image.alpha_composite(target, (0, scroll.view[1]))
    draw = ImageDraw.Draw(image)
    radius = max(1, scaled(SCROLL_W, dpi) // 2)
    draw.rounded_rectangle(_inclusive(scroll.track), radius=radius, fill=(*scheme.dim, SCROLL_TRACK_ALPHA))
    draw.rounded_rectangle(_inclusive(scroll.thumb), radius=radius, fill=(*scheme.text, 255))
    return scroll.view[3]


def _inclusive(box: Box) -> tuple[int, int, int, int]:
    return box[0], box[1], box[2] - 1, max(box[1], box[3] - 1)


# a row, its font, its lines, its plate's height, whether a text row's words take more lines than it has (cut at its
# last line: `wrapped`)
Plate = tuple[Row, Any, list[str], int, bool]


def _measure(rows: list[Row], width: int, language: str, dpi: float) -> list[Plate]:
    """Each of *rows* as it is drawn *width* px wide: its font, its lines (a text row's wrapped), its plate's height
    (a row with *alike* texts: the most lines any of them takes), whether a text row was cut at its last line."""
    pane_face = font(language, scaled(FONT_PX, dpi))
    pad = scaled(PAD, dpi)
    plates: list[Plate] = []
    for row in rows:
        face = font(row.lang, scaled(FONT_PX, dpi)) if row.lang else pane_face
        cut_off = False
        if row.kind == "stack":  # (its pages alone)
            plates.append((row, face, [], stack_height(row, width, dpi, face), False))
            continue
        if row.kind == "text":
            room, most = width - 2 * pad - _lead(row, dpi), row.lines or TEXT_LINES
            text = row.text
            if len(row.middle) == 3 and most == 1 and _text_w(face, text) > room:  # (a narrower pane: cut again)
                head, words, tail = row.middle
                text = head + middle_cut(words, lambda t: _text_w(face, head + t + tail) <= room) + tail
            lines, cut_off = wrapped(face, text, room, most)
            count = max([len(lines)] + [len(wrap(face, text, room, most)) for text in row.alike])
        else:
            lines, count = [row.text], 1
        plates.append((row, face, lines, row_height(face, dpi, count), cut_off))
    return plates


def _stacked(plates: list[Plate], gap: int) -> int:
    return sum(p[3] for p in plates) + gap * max(0, len(plates) - 1)


def _picture_of(image: Image.Image, hits: list[tuple[str, Box]], foot: tuple[Box, ...] = (),
                cuts: list[tuple[Box, str]] | None = None) -> Picture:
    rgba = np.asarray(image, dtype=np.uint8)
    alpha = rgba[..., 3:4].astype(np.uint16)
    bgra = np.empty_like(rgba)
    bgra[..., :3] = (rgba[..., 2::-1].astype(np.uint16) * alpha // 255).astype(np.uint8)  # premultiplied
    bgra[..., 3] = rgba[..., 3]
    return Picture(np.ascontiguousarray(bgra), tuple(hits), foot, tuple(cuts or ()))


def render(rows: list[Row], width: int, language: str, dpi: float, scheme: Colours) -> Picture:
    """The picture of a pane of *rows*, *width* px wide (`width_for`), at *dpi*, in *scheme*'s colours: a control
    row's words cut with an ellipsis where the width leaves them less room than they ask, a text row's at its last
    line, each row whose words are not all on show noted with them (`Picture.cuts`)."""
    plates = _measure(rows, width, language, dpi)
    gap = scaled(ROW_GAP, dpi)
    image = Image.new("RGBA", (width, max(1, _stacked(plates, gap))), (0, 0, 0, 0))
    hits: list[tuple[str, Box]] = []
    cuts: list[tuple[Box, str]] = []
    _draw(image, plates, 0, width, dpi, scheme, hits, cuts)
    return _picture_of(image, hits, cuts=cuts)


def column_height(size: tuple[int, int], band: tuple[int, int], dpi: float) -> int:
    """The px a pane may be high in a frame of *size* whose steady band is the rows *band* (`place`: from the band's
    top GAP px down to GAP px above its bottom)."""
    gap = scaled(GAP, dpi)
    return max(0, (min(size[1], band[1]) - gap) - (max(0, band[0]) + gap))


def render_column(top: list[Row], changing: list[Row], foot: list[Row], width: int, height: int, language: str,
                  dpi: float, scheme: Colours, drop: tuple[int, ...] = ()) -> Picture | None:
    """The right pane as a column *height* px high (`column_height`; the band's height less its gaps): *top* (rows drawn
    whole first; none in the window today) and the *changing* rows under it, from the column's top down, and the *foot*
    rows at its bottom, where they stay whatever the rest says (each keeps its height: `Row.alike`; its *spare* ones are
    left out where the foot would take more than FOOT_SHARE of the column - by the column's height alone, so they come
    and go with the viewer's size only). The changing rows that do not fit above the foot are left out in the order
    *drop* gives (indices of *changing*; those it does not name after it, the last first), the others keeping their
    order. With no foot the picture is as high as its rows. None when the foot and the block alone do not fit."""
    gap = scaled(ROW_GAP, dpi)
    feet = _measure(foot, width, language, dpi)
    if feet and _stacked(feet, gap) > height * FOOT_SHARE:
        feet = [p for p in feet if not p[0].spare]
    heads = _measure(top, width, language, dpi)
    middle = _measure(changing, width, language, dpi)
    order = [i for i in dict.fromkeys(drop) if 0 <= i < len(middle)]
    order += [i for i in range(len(middle) - 1, -1, -1) if i not in order]
    kept = list(range(len(middle)))

    def used() -> int:
        upper = heads + [middle[i] for i in kept]
        return _stacked(upper, gap) + _stacked(feet, gap) + (gap if upper and feet else 0)

    column = next((i for i, plate in enumerate(middle) if plate[0].kind == "stack"), None)
    if column is not None:  # (the column of the pages in play takes the room the other rows leave: `fit_column`)
        row, face, _lines, plate_h, _cut = middle[column]
        fitted = fit_column(row, width, dpi, face, height - (used() - plate_h))
        middle[column] = _measure([fitted], width, language, dpi)[0]
    for i in order:
        if used() <= height:
            break
        kept.remove(i)
    if used() > height:
        return None
    upper = heads + [middle[i] for i in kept]
    total = height if feet else _stacked(upper, gap)
    image = Image.new("RGBA", (width, max(1, total)), (0, 0, 0, 0))
    hits: list[tuple[str, Box]] = []
    cuts: list[tuple[Box, str]] = []
    scrolls: list[Scroll] = []
    above = _draw(image, upper, 0, width, dpi, scheme, hits, cuts, scrolls)
    boxes = _draw(image, feet, total - _stacked(feet, gap), width, dpi, scheme, hits, cuts)
    stack = next((box for plate, box in zip(upper, above) if plate[0].kind == "stack"), None)
    return replace(_picture_of(image, hits, tuple(boxes), cuts), stack=stack, scroll=scrolls[0] if scrolls else None)


def _draw(image: Image.Image, plates: list[Plate], y: int, width: int, dpi: float, scheme: Colours,
          hits: list[tuple[str, Box]], cuts: list[tuple[Box, str]] | None = None,
          scrolls: list[Scroll] | None = None) -> list[Box]:
    """*plates* drawn on *image* one under the other from *y* down, ROW_GAP apart; the controls' hit boxes added to
    *hits*. A text row of no words keeps its room with nothing drawn; a control row's words are cut with an ellipsis
    to its plate (`cut`; whole where they fit, as they do wherever the width is what `width_for` asks for them whole).
    Each row whose words are not all on show - a control's cut so, a text row's cut at its last line (`_measure`), one
    its caller shortened (`Row.whole`) - is added to *cuts* with its whole words (*whole*, else *text*): every place
    a pane cuts words comes here. A column that scrolls adds its thumb's, its track's and its plate's boxes to *hits*
    (SCROLL_THUMB, SCROLL_TRACK, COLUMN: the first that holds a point is its) and its `Scroll` to *scrolls*. Each
    plate's box (its room), in order."""
    draw = ImageDraw.Draw(image)
    pad, gap = scaled(PAD, dpi), scaled(ROW_GAP, dpi)
    radius = scaled(RADIUS, dpi)
    boxes: list[Box] = []
    for row, face, lines, h, cut_off in plates:
        boxes.append((0, y, width, y + h))
        if row.kind == "text" and not row.text:
            y += h + gap
            continue
        if row.kind == "stack":  # (its plate and its pages; where it scrolls, its scrollbar and the wheel over it)
            draw.rounded_rectangle((0, y, width - 1, y + h - 1), radius=radius, fill=(*scheme.plate, ALPHA))
            scroll = scroll_of(row, y, h, width, dpi, face) if row.view_h > 0 else None
            draw_stack(image, row, y, width, dpi, scheme, face, scroll)
            if scroll is not None:
                grip = scaled(SCROLL_GRIP, dpi)  # (the thumb and the track taken a little wider than drawn)
                hits.extend([(SCROLL_THUMB, (scroll.thumb[0] - grip, scroll.thumb[1], width, scroll.thumb[3])),
                             (SCROLL_TRACK, (scroll.track[0] - grip, y, width, y + h)), (COLUMN, (0, y, width, y + h))])
                if scrolls is not None:
                    scrolls.append(scroll)
            y += h + gap
            continue
        ascent, descent = face.getmetrics()
        line_h = ascent + descent
        plate_w = width - (h + gap if row.square else 0)  # (a square button takes the row's right end)
        pressed = row.kind == "button" and row.on  # (a button pressed: the accent's plate, the words in the plate's)
        draw.rounded_rectangle((0, y, plate_w - 1, y + h - 1), radius=radius,
                               fill=(*(scheme.accent if pressed else scheme.plate), ALPHA),
                               outline=(*scheme.accent, 255) if row.kind == "open" and row.enabled else None,
                               width=max(1, scaled(OPEN_EDGE_PX, dpi)))
        if row.square:
            draw.rounded_rectangle((width - h, y, width - 1, y + h - 1), radius=radius, fill=(*scheme.plate, ALPHA))
            mark = glyph(row.square, h, scheme.text if row.square_enabled else scheme.dim, dpi)
            image.alpha_composite(mark, (width - h, y))
            if row.square_enabled:
                hits.append((row.square, (width - h, y, width, y + h)))
        ink = scheme.plate if pressed else scheme.warn if row.warn else scheme.text if row.enabled else scheme.dim
        x = pad
        top = y + scaled(ROW_PAD, dpi)
        if row.kind == "toggle":
            size = scaled(TOGGLE_PX, dpi)
            by = y + (h - size) // 2
            box = (x, by, x + size - 1, by + size - 1)
            if row.on:
                draw.rectangle(box, fill=(*scheme.accent, 255))
                draw.line((box[0] + size * 0.2, by + size * 0.5, box[0] + size * 0.42, by + size * 0.75,
                           box[0] + size * 0.8, by + size * 0.25), fill=(*scheme.plate, 255),
                          width=max(1, scaled(2, dpi)))
            else:
                draw.rectangle(box, outline=(*ink, 255), width=max(1, scaled(1, dpi)))
            x += _lead(row, dpi)
        if row.kind in ("list", "open"):  # (its words from the left, cut before the mark; the arrowhead at its end)
            mark = scaled(LIST_MARK_PX, dpi)
            mid = y + h // 2
            half = max(2, scaled(4, dpi))
            right = plate_w - pad
            head = scheme.accent if row.kind == "open" and row.enabled else ink
            draw.polygon([(right - half, mid - half), (right - half, mid + half), (right, mid)], fill=(*head, 255))
            lines = [cut(face, row.text, plate_w - 2 * pad - mark)]
        elif row.kind != "text":  # (a button's, a toggle's: cut after the box, before the plate's end)
            lines = [cut(face, row.text, plate_w - pad - x)]
        shortened = cut_off if row.kind == "text" else lines[0] != row.text
        if cuts is not None and (shortened or row.whole not in ("", row.text)):
            cuts.append(((0, y, plate_w, y + h), row.whole or row.text))
        for i, line in enumerate(lines):
            draw.text((x, top + i * line_h), line, font=face, fill=(*ink, 255))
        if row.kind in ("button", "toggle", "list", "open") and row.enabled and row.name:
            hits.append((row.name, (0, y, plate_w, y + h)))
        y += h + gap
    return boxes


def middle_cut(text: str, fits: Any, mark: str = "…") -> str:
    """*text* as it is when it *fits* (a function of a text: whether it fits), else shortened in the middle - its
    start and its end kept, as much of them as fits, *mark* between them (the start one character longer than the
    end). A pane's row shortened so carries its whole words (`Row.whole`), for its tip."""
    if fits(text):
        return text

    def kept(n: int) -> str:
        head, tail = (n + 1) // 2, n // 2
        return text[:head].rstrip() + mark + (text[len(text) - tail:].lstrip() if tail else "")

    low, high = 0, len(text) - 1
    while low < high:
        middle = (low + high + 1) // 2
        if fits(kept(middle)):
            low = middle
        else:
            high = middle - 1
    return kept(low)


def fits_line(language: str, dpi: float, width: int | None = None) -> Any:
    """Whether a text fits one line of a text row of the right pane (INDICATORS_W wide unless *width*), at *dpi*."""
    face = font(language, scaled(FONT_PX, dpi))
    room = (width if width is not None else scaled(INDICATORS_W, dpi)) - 2 * scaled(PAD, dpi)
    return lambda text: _text_w(face, text) <= room


BADGE_PX = 13  # the text of a region's number plate in editing (`badge`)
BADGE_MIN_PX = 18  # the plate's least height and width: a click on it types the region's place in the reading order
BADGE_ALPHA = 235


def badge(text: str, colour: tuple[int, int, int], dpi: float) -> np.ndarray:
    """A region's number plate in editing (see-through mode): *text* (its place in the reading order) in black or
    white on a rounded plate of *colour* (RGB: the window's outline colours for what the region is), BADGE_MIN_PX
    high and wide at the least (a click on it types the place), premultiplied BGRA at *dpi*."""
    face = font("en", scaled(BADGE_PX, dpi))
    ascent, descent = face.getmetrics()
    pad = scaled(4, dpi)
    least = scaled(BADGE_MIN_PX, dpi)
    height = max(least, ascent + descent + scaled(2, dpi))
    width = max(least, max(ascent + descent, _text_w(face, text)) + 2 * pad)
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=scaled(4, dpi), fill=(*colour, BADGE_ALPHA))
    ink = (0, 0, 0) if 0.299 * colour[0] + 0.587 * colour[1] + 0.114 * colour[2] >= 128 else (255, 255, 255)
    draw.text(((width - _text_w(face, text)) // 2, (height - ascent - descent) // 2), text, font=face,
              fill=(*ink, 255))
    return _picture_of(image, []).bgra


# ------------------------------------------------------------------ where they go
def place(size: tuple[int, int], page: Box, band: tuple[int, int], left: tuple[int, int] | None,
          right: tuple[int, int] | None, dpi: float, columns: tuple[int, int] | None = None,
          before: tuple[int | None, int | None] | None = None) -> tuple[Box | None, Box | None]:
    """The boxes of the left and right panes (frame pixels) in a frame of *size* whose page is *page* (the caller's:
    the widest the page has been, `reaches`; whatever is on show lies within it), whose capture
    area spans the *columns* (x from, x to; None: the whole frame) and whose steady band (where a viewer's bars never
    come) is the rows *band*, the panes being *left* and *right* (width, height; None: no such pane), each from the
    band's top GAP px down. A pane's edge toward the page (the left one's right edge, the right one's left edge) lies
    in a span: GAP px from the page at the least, MAX_FROM_PAGE px at the most, the pane inside the area GAP px in
    from its edge. In that span it is where *before* says it was (those two edges in frames of this size and these
    columns, `edges`; None: none), else at the span's end nearest to that - it moves only as far as it must -, and
    with no place before at the span's end farthest from the page (the area's edge where that is near enough). One
    whose span is empty (it would come within GAP px of the page) or that the band is too short for (and two gaps) is
    None: a pane never covers the page."""
    width, height = size
    first, last = columns if columns is not None else (0, width)
    first, last = max(0, first), min(width, last)
    gap, far = scaled(GAP, dpi), scaled(MAX_FROM_PAGE, dpi)
    top = max(0, band[0]) + gap
    bottom = min(height, band[1]) - gap
    was_left, was_right = before if before is not None else (None, None)

    def tall_enough(pane: tuple[int, int] | None) -> bool:
        return pane is not None and pane[1] <= bottom - top

    def within(was: int | None, near: int, away: int) -> int:
        """The edge in the span from *near* (GAP px from the page) to *away* (as far from it as may be): where it
        was, or the span's end nearest to that; with none, *away*."""
        low, high = min(near, away), max(near, away)
        return away if was is None else min(max(was, low), high)

    out_left = out_right = None
    if tall_enough(left):
        assert left is not None
        near, away = page[0] - gap, max(first + gap + left[0], page[0] - far)
        if away <= near:
            edge = within(was_left, near, away)
            out_left = (edge - left[0], top, edge, top + left[1])
    if tall_enough(right):
        assert right is not None
        near, away = page[2] + gap, min(last - gap - right[0], page[2] + far)
        if away >= near:
            edge = within(was_right, near, away)
            out_right = (edge, top, edge + right[0], top + right[1])
    return out_left, out_right


def edges(boxes: tuple[Box | None, Box | None],
          before: tuple[int | None, int | None] | None = None) -> tuple[int | None, int | None]:
    """The panes' edges toward the page (the left one's right edge, the right one's left edge) as `place` takes them
    back as *before*: of the *boxes* it gave, a hidden one's (None) as it was *before*, so that it comes back there."""
    was = before if before is not None else (None, None)
    return (boxes[0][2] if boxes[0] is not None else was[0], boxes[1][0] if boxes[1] is not None else was[1])


def reaches(size: tuple[int, int], page: Box, seen: tuple[int | None, int | None], fits: tuple[Any, Any],
            dpi: float, columns: tuple[int, int] | None = None) -> tuple[int | None, int | None]:
    """The page's left and right edges the two panes are placed by (`place`'s page box, its other edges *page*'s):
    per side the farthest out a page's edge has come in frames of this size, columns and DPI beside which that pane
    fitted - *seen* (the left edge, the right one; None: none yet), or *page*'s own where it comes farther out and
    the pane fits beside it there (*fits*: per side, whether the pane fits a room of so many px, `rooms`) - so the
    spread once one was shown, the single page before. None where the pane does not fit beside *page* (it hides; its
    edge seen stays as it was). A pane that no longer fits beside its edge seen (its rows grew) goes by *page*'s
    edge where it fits there."""
    gap = scaled(GAP, dpi)
    first, last = columns if columns is not None else (0, size[0])
    first, last = max(0, first), min(size[0], last)
    rooms_at = (lambda edge: edge - first - 2 * gap, lambda edge: last - edge - 2 * gap)
    out: list[int | None] = []
    for side, (now, was) in enumerate(((page[0], seen[0]), (page[2], seen[1]))):
        farther = was is None or (now < was if side == 0 else now > was)
        if not farther and fits[side](rooms_at[side](was)):
            out.append(was)
        else:
            out.append(now if fits[side](rooms_at[side](now)) else None)
    return out[0], out[1]


def seen_after(reached: tuple[int | None, int | None],
               seen: tuple[int | None, int | None]) -> tuple[int | None, int | None]:
    """The edges seen (`reaches`' *seen*) after a page placed by *reached*: a hidden pane's (None) as before."""
    return (reached[0] if reached[0] is not None else seen[0], reached[1] if reached[1] is not None else seen[1])


def overlap(a: Box | None, b: Box) -> int:
    """The pixels box *a* (None: none) and box *b* share."""
    if a is None:
        return 0
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return max(0, w) * max(0, h)

