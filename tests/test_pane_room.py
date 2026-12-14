"""The side panes on the screens a book is read on (`panes.width_for`'s *cut*, `ui.seethrough`): for every window
language and the frames listed - a whole screen at the monitor's own scale, a two-page spread in its middle
round(1.406 x height) px wide - which step each pane ends in by the program's own rows and rules: whole ("full": as
it was before the cut), narrower with its words cut with an ellipsis or wrapped ("cut"), or hidden. Where a pane
fitted before, nothing of it changes, to the pixel; a row cut keeps CUT_CHARS characters and its square button, toggle's
box and arrowhead whole, and its whole words come in a tip beside the pane - as do those of every other row not all on
show (a text row cut at its last line, the viewer's title shortened in the middle), the tip wrapped and clear of both
panes; the page's line leaves its routine to the log and its lines worth a look to a plate a click opens; a pane
hidden a while for lack of room brings the note of the menu's key (the left one, once a session) or sends the setup's
lines to their dialog (the right one). Synthetic frames, the system's fonts where the machine has them (a language
whose first font is missing is left out); no window is shown, the pointer is never read (its reading is put in its
place).

The steps measured with Windows 11's fonts (left pane / right pane; "cut" in some languages only where they are
named):

    1920 x 1080 at 100 %, 125 %          full / full
    1920 x 1080 at 150 %                 cut / cut
    1366 x 768 at 100 %                  full in ja, nl, tr, zh, zh-tw, ko, th, else cut / full
    1920 x 1200 at 100 %, 125 %          cut / cut
    2560 x 1600 at 150 %                 cut / cut
    2560 x 1600 at 200 %                 hidden / hidden
    2880 x 1800 at 200 %                 cut in en, ja, pt, fr, it, pl, th, else hidden / cut
    2560 x 1440 at 100 %, 150 %          full / full
    3840 x 2160 at 150 %, 200 %          full / full"""

from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from taslation import i18n
from taslation import panes as pn
from taslation.messages import JOINER
from taslation.systemtexts import for_system
from taslation.ui import seethrough as ui

FRAMES = [((1920, 1080), 100), ((1920, 1080), 125), ((1920, 1080), 150), ((1366, 768), 100), ((1920, 1200), 100),
          ((1920, 1200), 125), ((2560, 1600), 150), ((2560, 1600), 200), ((2880, 1800), 200), ((2560, 1440), 100),
          ((2560, 1440), 150), ((3840, 2160), 150), ((3840, 2160), 200)]
HIDDEN = ((2560, 1600), 200)  # the left pane and the right one hidden in every language
SOME_HIDDEN = ((2880, 1800), 200)  # the left pane cut or hidden by the language, the right one cut
WHOLE = [((1920, 1080), 100), ((2560, 1440), 100), ((2560, 1440), 150), ((3840, 2160), 150), ((3840, 2160), 200)]
SPREAD_RATIO = 1.406  # a two-page spread's width to its height


class Var:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class Live:
    """The window's Stop, not greyed (a page job under way: the left pane's first row says Stop)."""

    def cget(self, _option):
        return "normal"


def first_font(code):
    """The font the panes are set in for the window language *code* where it is the language's first choice
    (`pn.FONTS`, else Segoe UI); None where the machine lacks it."""
    path = pn.font_path(code)
    first = (pn.FONTS.get(code) or pn.LATIN_FONTS)[0]
    return path if path is not None and Path(path).name.lower() == first.lower() else None


LANGUAGES = [code for code in i18n.UI_LANGUAGES if first_font(code) is not None]


@pytest.fixture
def english_after():
    yield
    i18n.set_language("en")


def reader(stop=False):
    """The window as the panes read it in see-through mode, its own window hidden: a page lettered, Auto-translate
    on, the target language of the longest name, the translator on the GPU, a book named, the status line saying
    what it does (in the window's language in force)."""
    _ = i18n.tr
    app = SimpleNamespace(_see_hidden=True, _see_through=None, auto_var=Var(True),
                          lang_var=Var("Portuguese (Brazil)"), role_var=Var("translator"), last_result=object(),
                          _compute_where="gpu", book_var=Var("Sample Series 2"), selected=None,
                          status_var=Var(_("Reading the Japanese...")))
    if stop:
        app.stop_btn = Live()
    return app


def frame(size, scale):
    """The spread's page box in a whole screen of *size* at *scale* %, its steady band (the capture area less its top
    15 % and bottom 12 %, as `ui.seethrough` finds it on a viewer) and the dpi."""
    width, height = size
    spread = round(SPREAD_RATIO * height)
    x = (width - spread) // 2
    return (x, 0, x + spread, height), (round(height * 0.15), height - round(height * 0.12)), 96 * scale // 100


def steps(code, size, scale, stop=False):
    """(the left pane's step, the right one's, the left picture or None, the rows) for the window language *code* (set
    in force) beside a spread on a whole screen of *size* at *scale* %, by `ui.seethrough.panes_tick`'s rules: the
    left one's rows cut, the right one's words wrapped, as wide as their ground at the most (`pn.width_for`'s *cut*),
    placed by `pn.place`. "full" where the rule before the cut showed the pane (no *cut*, the rows' *alike* not
    counted), "cut" where only the cut shows it, "hidden" where neither does."""
    i18n.set_language(code)
    page, band, dpi = frame(size, scale)
    app = reader(stop)
    rows = ui.left_rows(app)
    changing, foot = ui.right_rows(app)
    indicators = [*changing, *foot]
    room_left, room_right = pn.rooms(size, page, dpi)
    left_w = pn.width_for(rows, code, dpi, room_left, cut=True)
    right_w = pn.width_for(indicators, code, dpi, room_right, fill=True, cut=True)
    left = pn.render(rows, left_w, code, dpi, pn.DARK) if left_w else None
    right = (pn.render_column([], changing, foot, right_w, pn.column_height(size, band, dpi), code, dpi, pn.DARK)
             if right_w else None)
    boxes = pn.place(size, page, band, left.size if left else None, right.size if right else None, dpi)
    before = (pn.width_for([replace(row, alike=()) for row in rows], code, dpi, room_left),
              pn.width_for(indicators, code, dpi, room_right, fill=True))
    named = tuple("hidden" if box is None else "full" if was is not None else "cut" for box, was in zip(boxes, before))
    return named[0], named[1], left if boxes[0] is not None else None, rows


@pytest.mark.skipif(not LANGUAGES, reason="none of the panes' fonts on this machine")
def test_beside_a_spread_both_panes_show_on_every_screen_listed_but_the_two_tightest(english_after):
    found = {(code, size, scale): steps(code, size, scale)[:2] for code in LANGUAGES for size, scale in FRAMES}
    for (code, size, scale), (left, right) in found.items():
        where = (code, size, scale)
        if (size, scale) == HIDDEN:  # (61 px a side at 100 %: no two characters beside the square button)
            assert (left, right) == ("hidden", "hidden"), where
        elif (size, scale) == SOME_HIDDEN:
            assert left in ("cut", "hidden") and right == "cut", where
        else:
            assert "hidden" not in (left, right), where
        if (size, scale) in WHOLE:
            assert (left, right) == ("full", "full"), where


@pytest.mark.skipif(not LANGUAGES, reason="none of the panes' fonts on this machine")
@pytest.mark.parametrize("stop", [False, True], ids=["Translate", "Stop"])
def test_a_row_cut_keeps_its_first_characters_and_the_rest_of_its_row_whole(english_after, monkeypatch, stop):
    drawn = []
    cut = pn.cut

    def noted(face, text, width):
        out = cut(face, text, width)
        drawn.append((text, out))
        return out

    monkeypatch.setattr(pn, "cut", noted)
    for code in LANGUAGES:
        for size, scale in FRAMES:
            drawn.clear()
            left, _right, picture, rows = steps(code, size, scale, stop)
            if left != "cut":
                continue
            controls = {row.text: row for row in rows if row.kind != "text"}
            shortened = [(text, out) for text, out in drawn if out != text and text in controls]
            assert shortened and {words for _box, words in picture.cuts} <= set(controls)
            for text, out in shortened:
                kept = out.removesuffix("...")
                assert out.endswith("...") and text.startswith(kept), (code, size, scale, out)
                assert len(kept) >= min(pn.CUT_CHARS, len(text.rstrip())), (code, size, scale, out)
            hits = dict(picture.hits)  # (the square button whole, a square at the first row's end)
            again = hits["again"]
            assert again[2] == picture.size[0] and again[2] - again[0] == again[3] - again[1]
            assert hits["stop" if stop else "translate"][2] == again[0] - pn.scaled(pn.ROW_GAP, frame(size, scale)[2])


@pytest.mark.skipif(not LANGUAGES, reason="none of the panes' fonts on this machine")
@pytest.mark.parametrize("stop", [False, True], ids=["Translate", "Stop"])
def test_where_a_pane_fitted_before_the_cut_changes_not_a_pixel(english_after, monkeypatch, stop):
    # the rule before the cut, side by side with it: the left pane's rows without the first row's other words, as
    # wide as `width_for` gave them without *cut*, a button's and a toggle's words drawn whole as they were then
    # (`pn.cut` is the lists' alone there); the right pane as wide as it was
    compared = 0
    for code in LANGUAGES:
        for size, scale in FRAMES:
            i18n.set_language(code)
            page, band, dpi = frame(size, scale)
            app = reader(stop)
            rows = ui.left_rows(app)
            changing, foot = ui.right_rows(app)
            room_left, room_right = pn.rooms(size, page, dpi)
            old_rows = [replace(row, alike=()) for row in rows]
            old_left = pn.width_for(old_rows, code, dpi, room_left)
            old_right = pn.width_for([*changing, *foot], code, dpi, room_right, fill=True)
            if old_right is not None:
                assert pn.width_for([*changing, *foot], code, dpi, room_right, fill=True, cut=True) == old_right
                # (no word of its rows wider than a line: `pn.wrap` breaks them at spaces alone there, as ever)
                face, line = pn.font(code, pn.scaled(pn.FONT_PX, dpi)), old_right - 2 * pn.scaled(pn.PAD, dpi)
                assert all(pn._text_w(face, piece.strip()) <= line for row in [*changing, *foot]
                           for text in (row.text, *row.alike) for piece in pn.fitted_pieces(face, text, line)), (
                    code, size, scale)
            if old_left is None:
                continue
            assert pn.width_for(rows, code, dpi, room_left, cut=True) == old_left, (code, size, scale)
            picture = pn.render(rows, old_left, code, dpi, pn.DARK)
            whole = {row.text for row in rows if row.kind in ("button", "toggle")}
            cut = pn.cut
            with monkeypatch.context() as patched:
                patched.setattr(pn, "cut", lambda face, text, width: text if text in whole else cut(face, text, width))
                before = pn.render(old_rows, old_left, code, dpi, pn.DARK)
            # (a list's words cut as ever - its tip is new -, a button's or a toggle's never)
            assert not {words for _box, words in picture.cuts} & whole, (code, size, scale)
            assert picture.hits == before.hits, (code, size, scale)
            assert np.array_equal(picture.bgra, before.bgra), (code, size, scale)
            compared += 1
    assert compared >= len(LANGUAGES) * len(WHOLE)


# ------------------------------------------------------------------ the rule alone (English, Segoe UI or Pillow's)
def controls():
    return [pn.Row("translate", "Translate", square="again", alike=("Stop",)),
            pn.Row("auto", "Auto-translate", "toggle", on=True), pn.Row("language", "Portuguese (Brazil)", "list"),
            pn.Row("group_file", "File", "list")]


def least_room(rows, **given):
    """The least room in which `pn.width_for` gives *rows* a pane (with *given*: its *cut*, *fill*)."""
    return next(room for room in range(1, 1000) if pn.width_for(rows, "en", 96, room, **given) is not None)


def test_a_pane_narrower_than_its_rows_whole_is_as_wide_as_its_ground_down_to_its_least():
    rows = controls()
    need = least_room(rows)  # (the rows whole; a list's words cut to LIST_LEAST, as ever)
    face = pn.font("en", pn.FONT_PX)
    square = pn.row_height(face, 96) + pn.ROW_GAP
    # (each row's words cut as far as they go, the first row's Stop too, which it may say, and the last list's: in
    # Segoe UI "St..." is no wider than "Tr...", in Arial's widths - a Linux sans through fontconfig - it is)
    cuts = {text: pn.cut_least(face, text) for text in ("Translate", "Stop", "Auto-translate", "Portuguese (Brazil)",
                                                        "File")}
    least = max(2 * pn.PAD + square + max(cuts["Translate"], cuts["Stop"]),
                2 * pn.PAD + pn.TOGGLE_PX + 6 + cuts["Auto-translate"],
                2 * pn.PAD + pn.LIST_MARK_PX + max(cuts["Portuguese (Brazil)"], cuts["File"]))
    assert least < need
    assert pn.width_for(rows, "en", 96, need, cut=True) == pn.width_for(rows, "en", 96, need) == need
    assert pn.width_for(rows, "en", 96, 10_000, cut=True) == pn.width_for(rows, "en", 96, 10_000)  # (as before)
    assert pn.width_for(rows, "en", 96, need - 1) is None  # (without *cut*: hidden, as before)
    assert pn.width_for(rows, "en", 96, need - 1, cut=True) == need - 1
    assert pn.width_for(rows, "en", 96, least, cut=True) == least == least_room(rows, cut=True)
    assert pn.width_for(rows, "en", 96, least - 1, cut=True) is None
    assert pn.width_for(rows, "en", 96, 10_000, cut=True) == pn.width_for(rows, "en", 96)  # (no room given: whole)
    # the first row's other words count: Stop wider than Translate asks the pane's room for Stop
    wide_stop = [pn.Row("translate", "Go", square="again", alike=("Stop the page now",))]
    stop_w = 2 * pn.PAD + square + pn._text_w(face, "Stop the page now")
    assert pn.width_for(wide_stop, "en", 96) == max(pn.MIN_W, stop_w)
    # words alone (the right pane): TEXT_LEAST at the least, wrapped to the width
    words = [pn.Row("", "Reading the Japanese...", "text"), pn.Row("", "Translator: on the GPU", "text", lines=2)]
    assert pn.width_for(words, "en", 96, pn.TEXT_LEAST, fill=True, cut=True) == pn.TEXT_LEAST
    assert pn.width_for(words, "en", 96, pn.TEXT_LEAST - 1, fill=True, cut=True) is None
    assert pn.width_for(words, "en", 96, pn.TEXT_LEAST, fill=True) is None  # (without *cut*: MIN_W, as before)
    assert pn.scaled(pn.TEXT_LEAST, 192) == 136
    narrow = pn.render_column([], words[:1], words[1:], pn.TEXT_LEAST, 400, "en", 96, pn.DARK)
    assert narrow is not None and narrow.size[0] == pn.TEXT_LEAST
    # (the foot's row of two lines takes more there: cut at its last line, its whole words noted for its tip)
    assert narrow.cuts == ((narrow.foot[0], "Translator: on the GPU"),)


def test_a_cut_row_keeps_its_box_its_arrowhead_and_its_square_and_says_its_whole_words_where_it_is_hit():
    rows = controls()
    width = least_room(rows, cut=True) + 4
    picture = pn.render(rows, width, "en", 96, pn.DARK)
    whole = pn.render(rows, pn.width_for(rows, "en", 96), "en", 96, pn.DARK)
    assert whole.cuts == ()
    hits = dict(picture.hits)
    assert set(hits) == set(dict(whole.hits))  # (every control still takes its click)
    words = dict((w, box) for box, w in picture.cuts)
    assert {"Translate", "Auto-translate", "Portuguese (Brazil)"} <= set(words) and "File" not in words
    for name, text in (("translate", "Translate"), ("auto", "Auto-translate"), ("language", "Portuguese (Brazil)")):
        assert words[text] == hits[name]  # (the row cut is its plate: where it is hit)
        box = hits[name]
        assert picture.cut_at((box[0] + box[2]) // 2, (box[1] + box[3]) // 2) == (box, text)
    again = hits["again"]
    assert again[2] == width and again[2] - again[0] == again[3] - again[1]  # (the square whole)
    first = hits["translate"]
    assert picture.cut_at(again[0] + 2, again[1] + 2) is None  # (the square is no row's words)
    between = (first[3] + hits["auto"][1]) // 2
    assert picture.cut_at(5, between) is None and picture.cut_at(5, picture.size[1] + 5) is None
    # the toggle's box drawn whole (ticked: the accent's colour in it), the list's arrowhead at the plate's end
    box_row = hits["auto"]
    mid = (box_row[1] + box_row[3]) // 2
    tick = picture.bgra[mid, pn.PAD:pn.PAD + pn.TOGGLE_PX, :3]
    assert (np.abs(tick.astype(int) - np.array(pn.DARK.accent[::-1])).sum(axis=1) < 40).sum() >= pn.TOGGLE_PX // 3
    language = hits["language"]
    mid = (language[1] + language[3]) // 2
    assert (picture.bgra[mid, width - pn.PAD - pn.LIST_MARK_PX:width - pn.PAD + 1, 3] == 255).any()


def test_a_word_wider_than_a_line_is_broken_at_a_character_and_other_lines_wrap_at_spaces_as_ever():
    face = pn.font("en", pn.FONT_PX)
    text = "Saved to a-file-with-a-very-long-name-and-no-space.json now"
    lines = pn.wrap(face, text, 90, 6)
    assert len(lines) >= 3 and all(pn._text_w(face, line) <= 90 for line in lines)
    assert "".join(line.replace(" ", "") for line in lines) == text.replace(" ", "")  # (no character lost)
    plain = "This page: 3 of 12 lines read and lettered"
    assert pn.wrap(face, plain, 90) == pn.wrap(face, plain, 90, 9)  # (words that fit: at spaces only)
    assert all(" " not in line or pn._text_w(face, line) <= 90 for line in pn.wrap(face, plain, 90))
    assert pn.wrap(face, "W", 1) == ["W"]  # (a single character wider than the line: kept, never looped on)


def test_a_japanese_closing_mark_never_begins_a_line_nor_an_opening_bracket_ends_one():
    assert pn._pieces("（ページ）。") == ["（ペー", "ジ）。"]
    assert pn._pieces("件: 「レビュー」>「訳") == ["件: ", "「レ", "ビュー」", ">", "「訳"]
    assert pn._pieces("Review > Check (page)...") == ["Review ", "> ", "Check ", "(page)..."]  # (words as ever)
    assert pn._pieces("しました（4 秒）。")[-1] == "（4 秒）。"  # (a number and its unit: one piece)
    assert pn._pieces("12 行を") == ["12 行", "を"] and pn._pieces("page 4 of 9") == ["page ", "4 ", "of ", "9"]
    face = pn.font("ja", pn.FONT_PX)
    text = "確認するとよいものが 1 件: 「レビュー」>「訳文確認（ページ）...」。まだ訳していない行が 2 行あります（「翻訳」）。"
    widest = max(pn._text_w(face, piece) for piece in pn._pieces(text))
    for width in range(widest, 240, 7):  # (from the widest piece kept whole: none broken at a character)
        lines = pn.wrap(face, text, width, pn.ALL_LINES)
        assert "".join(lines).replace(" ", "") == text.replace(" ", ""), width  # (nothing lost)
        assert not any(line[0] in pn.NO_LINE_START or line[-1] in pn.NO_LINE_END for line in lines), (width, lines)


# ------------------------------------------------------------------ the tip of a row cut
class Shown:
    def __init__(self):
        self.gone = False

    def hide(self):
        self.gone = True


def tip_app(monkeypatch, pointer):
    """A window with a left pane of rows cut on the screen at (500, 300), the pointer at *pointer* (a list: moved by
    the test) and the time at 100 s (`clock[0]`), the tips made noted."""
    clock = [100.0]
    monkeypatch.setattr(ui.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(ui.window, "cursor_pos", lambda: pointer[0])
    rows = controls()
    width = least_room(rows, cut=True) + 4
    picture = pn.render(rows, width, "en", 96, pn.DARK)
    screen = (500, 300, 500 + width, 300 + picture.size[1])
    over = SimpleNamespace(pane_shown=lambda side: screen if side == "left" else None)
    app = SimpleNamespace(_see_pane_memo={"left": (None, picture, (0, 0, width, picture.size[1]))})
    made = []

    def show_tip(window, words, box, avoid=None):
        made.append((words, box, Shown()))
        return made[-1][2]

    monkeypatch.setattr(ui, "show_tip", show_tip)
    return app, over, picture, screen, clock, made


def test_a_rows_whole_words_come_in_a_tip_beside_the_pane_once_the_pointer_rests_on_it(monkeypatch):
    pointer = [None]
    app, over, picture, screen, clock, made = tip_app(monkeypatch, pointer)
    hits = dict(picture.hits)
    first = hits["translate"]
    pointer[0] = (screen[0] + 10, screen[1] + (first[1] + first[3]) // 2)
    ui.tip_tick(app, over)
    assert made == []  # (not at once)
    clock[0] += 0.3
    ui.tip_tick(app, over)
    assert made == []
    clock[0] += 0.25  # (TIP_DELAY_MS on the row)
    ui.tip_tick(app, over)
    assert [(words, box) for words, box, _tip in made] == [("Translate", (screen[0], screen[1] + first[1], screen[2],
                                                                          screen[1] + first[3]))]
    clock[0] += 5
    ui.tip_tick(app, over)
    assert len(made) == 1  # (one tip while the pointer rests there)
    auto = hits["auto"]
    pointer[0] = (screen[0] + 10, screen[1] + (auto[1] + auto[3]) // 2)  # (on the next row: that one's, after a rest)
    ui.tip_tick(app, over)
    assert made[0][2].gone and len(made) == 1
    clock[0] += 0.5
    ui.tip_tick(app, over)
    assert [words for words, _box, _tip in made] == ["Translate", "Auto-translate"]
    pointer[0] = (screen[2] + 40, screen[1] + 5)  # (off the pane: gone)
    ui.tip_tick(app, over)
    assert made[1][2].gone and app._see_tip is None


def test_no_tip_over_a_row_whole_nor_while_a_menu_is_up_and_a_click_ends_it(monkeypatch):
    pointer = [None]
    app, over, picture, screen, clock, made = tip_app(monkeypatch, pointer)
    hits = dict(picture.hits)
    file_row = hits["group_file"]  # ("File" whole: no tip)
    pointer[0] = (screen[0] + 10, screen[1] + (file_row[1] + file_row[3]) // 2)
    ui.tip_tick(app, over)
    clock[0] += 1
    ui.tip_tick(app, over)
    assert made == []
    first = hits["translate"]
    pointer[0] = (screen[0] + 10, screen[1] + (first[1] + first[3]) // 2)
    ui.tip_tick(app, over)
    clock[0] += 1
    ui.tip_tick(app, over)
    assert len(made) == 1
    app._see_menu_up = True  # (a menu up: gone, the pointer not read)
    ui.tip_tick(app, over)
    assert made[0][2].gone and app._see_tip is None
    app._see_menu_up = False
    ui.tip_tick(app, over)
    clock[0] += 1
    ui.tip_tick(app, over)
    assert len(made) == 2
    ui.hide_tip(app)  # (a click on a pane: `panes_tick` ends the tip first)
    assert made[1][2].gone
    hidden = SimpleNamespace(pane_shown=lambda side: None)  # (the pane hidden: no tip)
    ui.tip_tick(app, hidden)
    clock[0] += 1
    ui.tip_tick(app, hidden)
    assert len(made) == 2
    ui.tip_tick(app, SimpleNamespace())  # (a stand-in that knows no pane's place: nothing read)
    assert len(made) == 2


def test_a_tip_goes_beside_the_pane_never_on_it_and_stays_on_the_work_area():
    from taslation.ui.tooltip import TIP_GAP, tip_beside

    work = (0, 0, 1920, 1040)
    assert tip_beside((300, 40), (100, 200, 220, 230), work) == (220 + TIP_GAP, 200)  # (right of the pane)
    assert tip_beside((300, 40), (1700, 200, 1900, 230), work) == (1700 - TIP_GAP - 300, 200)  # (left of it)
    assert tip_beside((300, 40), (100, 1020, 220, 1040), work) == (220 + TIP_GAP, 1000)  # (up, on the area)
    for box in ((8, 100, 160, 130), (1760, 100, 1912, 130), (900, 0, 1050, 30), (900, 1010, 1050, 1040)):
        x, y = tip_beside((320, 60), box, work)
        assert 0 <= x and x + 320 <= 1920 and 0 <= y and y + 60 <= 1040
        assert x >= box[2] or x + 320 <= box[0]  # (never on the pane: a window over a pane hides it)


def test_the_screen_tip_says_the_whole_words_beside_the_row_without_being_activated(hidden_root, monkeypatch):
    from taslation.ui import tooltip

    shown = []
    monkeypatch.setattr(tooltip.ScreenTip, "_reveal", staticmethod(shown.append))
    monkeypatch.setattr(tooltip.layout, "work_area", lambda widget, x=None, y=None: (0, 0, 1920, 1040))
    tip = tooltip.ScreenTip(hidden_root, "Automatisch übersetzen", (8, 300, 150, 330))
    window = tip.tip
    assert shown == [window] and window.state() == "withdrawn"  # (mapped by `layout.show_quietly` alone)
    assert str(window.winfo_children()[0].cget("text")) == "Automatisch übersetzen"
    assert window._placed_at == (150 + tooltip.TIP_GAP, 300)
    assert window.overrideredirect()
    tip.hide()
    assert tip.tip is None and not window.winfo_exists()
    tip.hide()  # (twice: nothing)


# ------------------------------------------------------------------ a pane with no room a while
def room_app(monkeypatch, **more):
    clock = [100.0]
    monkeypatch.setattr(ui.time, "monotonic", lambda: clock[0])
    notes, banners = [], []
    from taslation.ui import see_menu

    monkeypatch.setattr(see_menu, "show_note", lambda app, text: notes.append(text))
    app = SimpleNamespace(settings=SimpleNamespace(see_through_indicators=True), _see_through=None,
                          _show_banner=lambda: banners.append(ui.right_says(app)))
    for key, value in more.items():
        setattr(app, key, value)
    return app, clock, notes, banners


def test_the_left_pane_with_no_room_a_while_beside_a_page_brings_the_note_once_a_session(monkeypatch):
    app, clock, notes, _banners = room_app(monkeypatch)
    ui.room_tick(app, ("no_room", ""), True)
    clock[0] += ui.NO_ROOM_S - 0.1
    ui.room_tick(app, ("no_room", ""), True)
    assert notes == []  # (a moment's lack: a window being sized)
    ui.room_tick(app, ("", ""), True)  # (room again: the time starts afresh)
    clock[0] += 1
    ui.room_tick(app, ("no_room", ""), True)
    clock[0] += ui.NO_ROOM_S - 0.1
    ui.room_tick(app, ("no_room", ""), True)
    assert notes == []
    clock[0] += 0.1
    ui.room_tick(app, ("no_room", ""), False)  # (no page on show at rest: not yet)
    assert notes == []
    ui.room_tick(app, ("no_room", ""), True)
    assert notes == ["The controls have no room beside the page. Press Ctrl+F2 for the menu."]
    ui.room_tick(app, ("", ""), True)
    clock[0] += 60
    ui.room_tick(app, ("no_room", ""), True)
    clock[0] += 60
    ui.room_tick(app, ("no_room", ""), True)
    assert len(notes) == 1  # (once a session)
    for why in ("no_frame_yet", "no_ground", "over_page", "off_monitors"):  # (a pane hidden for another reason)
        other, clock2, notes2, banners2 = room_app(monkeypatch)
        ui.room_tick(other, (why, why), True)
        clock2[0] += 60
        ui.room_tick(other, (why, why), True)
        assert notes2 == [] and banners2 == [], why


def test_the_note_names_open_the_menu_s_key_as_the_reader_has_it_or_the_taskbar_button(monkeypatch, english_after):
    """Windows (stood in for on every system: the hidden window's taskbar button is Windows' way to the menu)."""
    from taslation import osys
    from taslation.ui import shortcuts

    monkeypatch.setattr(osys, "family", lambda platform=None: osys.WINDOWS)
    app = SimpleNamespace(_see_through=SimpleNamespace(key_state=lambda name: "held"))
    assert shortcuts.current().of("open_menu") and ui.room_note(app) == ui.NO_ROOM.format(key="Ctrl+F2")
    monkeypatch.setattr(shortcuts, "_CURRENT", [shortcuts.Keymap().with_key("open_menu", "Shift+F7")])
    assert ui.room_note(app) == ui.NO_ROOM.format(key=shortcuts.key_text("Shift+F7"))
    app._see_through = SimpleNamespace(key_state=lambda name: "refused")  # (another program holds it)
    assert ui.room_note(app) == for_system(ui.NO_ROOM_BUTTON)
    monkeypatch.setattr(shortcuts, "_CURRENT", [shortcuts.Keymap().with_key("open_menu", None)])
    app._see_through = None
    assert ui.room_note(app) == for_system(ui.NO_ROOM_BUTTON)  # (no key)
    i18n.set_language("ja")
    assert ui.room_note(app) == i18n.tr(for_system(ui.NO_ROOM_BUTTON)) != for_system(ui.NO_ROOM_BUTTON)
    monkeypatch.setattr(shortcuts, "_CURRENT", [shortcuts.Keymap()])
    assert "Ctrl+F2" in ui.room_note(app) and ui.room_note(app) != ui.NO_ROOM.format(key="Ctrl+F2")


@pytest.mark.parametrize("system", ("linux", "macos"))
def test_off_windows_the_note_without_a_key_names_the_system_s_own_way_to_the_menu(monkeypatch, english_after, system):
    """Linux and macOS (stood in for): no taskbar button of TASlation's opens the menu there; the note names the
    system's own way (`menu_way.way`: TASlation's entry in the desktop's panel on X11 while the window manager keeps
    it, `systemtexts.WORDS`; TASlation's icon in the Dock, `systemtexts.MAC_WORDS`), and where there is none, how the
    panes come back (`NO_ROOM_WIDER`). None names the taskbar, in any language."""
    from taslation import osys
    from taslation.i18n import CATALOGS
    from taslation.systemtexts import MAC_WORDS, WINDOWS_WORDS, WORDS
    from taslation.ui import menu_way, shortcuts

    monkeypatch.setattr(osys, "family", lambda platform=None: system)
    monkeypatch.setattr(shortcuts, "_CURRENT", [shortcuts.Keymap().with_key("open_menu", None)])
    app = SimpleNamespace(_see_through=None)
    assert menu_way.way(app) == "" and ui.room_note(app) == ui.NO_ROOM_WIDER  # (no way: the entry not kept)
    app._see_way = menu_way.DOCK if system == "macos" else menu_way.PANEL
    words = MAC_WORDS if system == "macos" else WORDS
    assert ui.room_note(app) == words[ui.NO_ROOM_BUTTON]
    assert ("Dock" in ui.room_note(app)) == (system == "macos") and "taskbar" not in ui.room_note(app)
    for lang, texts in CATALOGS.items():
        if lang == "en":
            continue
        i18n.set_language(lang)
        assert ui.room_note(app) == texts[words[ui.NO_ROOM_BUTTON]] and not WINDOWS_WORDS.search(ui.room_note(app))
        app._see_way = ""
        assert ui.room_note(app) == texts[ui.NO_ROOM_WIDER] and not WINDOWS_WORDS.search(ui.room_note(app))
        app._see_way = menu_way.DOCK if system == "macos" else menu_way.PANEL


def test_the_notes_strings_are_in_every_language():
    from taslation.i18n import CATALOGS
    from taslation.locales.features import pane_room

    for english in (ui.NO_ROOM, ui.NO_ROOM_BUTTON, ui.NO_ROOM_WIDER):
        assert english in pane_room.TEXTS
        assert all(english in CATALOGS[code] for code in CATALOGS if code != "en"), english


def test_the_right_pane_with_no_room_a_while_sends_the_setup_lines_to_their_dialog_and_back(monkeypatch):
    app, clock, notes, banners = room_app(monkeypatch)
    assert ui.right_says(app)
    ui.room_tick(app, ("", "no_room"), False)
    clock[0] += ui.NO_ROOM_S - 0.1
    ui.room_tick(app, ("", "no_room"), False)
    assert banners == [] and ui.right_says(app)
    clock[0] += 0.1
    ui.room_tick(app, ("", "no_room"), False)
    assert banners == [False] and not ui.right_says(app)  # (the banner asked again: its dialog now)
    clock[0] += 30
    ui.room_tick(app, ("", "no_room"), False)
    assert banners == [False]  # (once at the change)
    ui.room_tick(app, ("", ""), False)
    assert banners == [False, True] and ui.right_says(app)  # (the pane shows again: its lines back in it)
    assert notes == []
    app.settings.see_through_indicators = False
    assert not ui.right_says(app)  # (switched off: the dialog, as ever)


def test_the_setup_banner_follows_where_the_right_pane_says_its_lines(monkeypatch):
    from taslation.ui import see_menu, status

    said = []
    monkeypatch.setattr(see_menu, "show_banner", lambda window, rows: said.append([r[0] for r in rows]))
    shown = []
    window = SimpleNamespace(_health=[], _trouble="minimised", _on_cpu=None, lang_var=None, _unshaped_closed=True,
                             setup_banner=SimpleNamespace(show_rows=lambda rows: shown.append(list(rows))),
                             _place_strip=lambda strip, on: None, _see_through=object(), _see_hidden=True,
                             settings=SimpleNamespace(see_through_indicators=True))
    status.StatusMixin._show_banner(window)
    lines = shown[-1]
    assert len(lines) == 1 and said[-1] == [] and window._see_banner_rows == lines  # (in the right pane: no dialog)
    window._see_right_no_room = True
    status.StatusMixin._show_banner(window)
    assert said[-1] == [lines[0][0]]  # (the pane with no room a while: the dialog, as with it switched off)
    window._see_right_no_room = False
    status.StatusMixin._show_banner(window)
    assert said[-1] == []


# ------------------------------------------------------------------ a dialog raised for a pane never keeps one hidden
# The stand-in's resize scenario on a 1920 x 1080 screen: r1 drags the viewer to 0.72 of its width (no room for the
# left pane beside the spread for 7 s: the note, centred over that viewer, about x 440-940), r2 drags it wide again,
# r5 snaps it to the monitor's left half (x 0-960, a single page: the right pane asked at about x 810-952). The
# note nobody closed lay over the right pane's place there, which the see-through window then hid as "covered"
# (`capture.seethrough.cover_rects` counts every window over the viewer that is not its own, TASlation's dialogs
# among them). Synthetic places on a made-up work area; no window is mapped.
WORK = (0, 0, 1920, 1040)
R1_LEFT_NONE = (None, None)  # (r1: neither pane has room)
R5_RIGHT = (810, 120, 952, 900)  # (r5: the right pane's place on the screen)
R5_LEFT = (8, 120, 150, 900)


def covering(app, place):
    """Whether a dialog of TASlation's that a pane's no room brought lies over the screen box *place*, as the
    see-through window would find it (`st.covered` of the windows' frames)."""
    from taslation import seethrough as st
    from taslation.ui import layout

    frames = [layout.frame_rect(d) for d in (getattr(app, "_see_room_note", None), getattr(app, "_see_banner", None))
              if d is not None and d.winfo_exists()]
    return st.covered(place, (0, 0), [f for f in frames if f is not None])


@pytest.fixture
def unmapped(hidden_root, monkeypatch):
    """A window as the dialogs see it (withdrawn: nothing of theirs shows) on a made-up 1920 x 1040 work area with
    frames of no edges, the time at 100 s (`clock[0]`)."""
    import tkinter as tk

    from taslation.ui import layout
    from taslation.ui import see_menu as sm

    monkeypatch.setattr(layout, "dialog_keys", lambda win, parent, focus=None: None)
    monkeypatch.setattr(layout, "frame_extents", lambda at=None: (0, 0))
    monkeypatch.setattr(layout, "work_area", lambda widget, x=None, y=None: WORK)
    clock = [100.0]
    monkeypatch.setattr(ui.time, "monotonic", lambda: clock[0])
    app = tk.Toplevel(hidden_root)
    app.withdraw()
    app.settings, app._see_through, app._see_hidden = SimpleNamespace(see_through_indicators=True), None, True
    app._see_pane_screen = R1_LEFT_NONE
    sm.init(app)
    return app, clock


def centred(dialog, x):
    """*dialog* placed as `layout.place_window` places it over a viewer whose middle is at *x* (on a screen; the
    tests' window is never viewable, so nothing placed it)."""
    dialog.update_idletasks()
    width = dialog.winfo_reqwidth()
    dialog._placed_at = (x - width // 2, 300)
    dialog.geometry(f"+{x - width // 2}+300")


def test_the_note_never_keeps_the_right_pane_hidden_and_goes_once_the_left_pane_is_back(unmapped):
    from taslation.ui import layout

    app, clock = unmapped
    app._show_banner = lambda: None
    ui.room_tick(app, ("no_room", "no_room"), True)  # r1: the left pane with no room beside the page ...
    clock[0] += ui.NO_ROOM_S
    ui.room_tick(app, ("no_room", "no_room"), True)  # ... NO_ROOM_S with a page on show: the note
    note = app._see_room_note
    assert note is not None and note.winfo_exists()
    centred(note, 691)  # (over r1's viewer, 0-1382 wide: about x 440-940)
    assert covering(app, R5_RIGHT)  # (where the right pane goes at r5: the cause of "hidden: covered")
    # r5 straight after r1 (the left pane still with no room, the right one asked for at the half's edge): the note
    # moves aside, left of the right pane's place, as little as it must
    app._see_pane_screen = (None, R5_RIGHT)
    clock[0] += 1
    ui.room_tick(app, ("no_room", ""), True)
    rect = layout.frame_rect(note)
    assert note.winfo_exists() and not covering(app, R5_RIGHT)
    assert rect[2] == R5_RIGHT[0] - layout.AWAY_PX and rect[1] == 300  # (its top kept)
    # r2: room beside the page again - the left pane asked for: the note goes by itself, the pane shows
    app._see_pane_screen = (R5_LEFT, R5_RIGHT)
    ui.room_tick(app, ("", ""), True)
    assert app._see_room_note is None and not note.winfo_exists()
    assert not covering(app, R5_LEFT) and not covering(app, R5_RIGHT)
    # once a session: no room again later brings no note again
    clock[0] += 60
    ui.room_tick(app, ("no_room", "no_room"), True)
    clock[0] += 60
    ui.room_tick(app, ("no_room", "no_room"), True)
    assert app._see_room_note is None


def test_the_setup_dialog_standing_in_for_the_right_pane_goes_once_it_is_back_and_never_covers_the_left_one(
        unmapped):
    from taslation.ui import see_menu as sm
    from taslation.ui.banner import PROBLEM_COLOURS

    app, clock = unmapped
    rows = [("The translator is not running.", PROBLEM_COLOURS, None)]
    app._show_banner = lambda: sm.show_banner(app, [] if ui.right_says(app) else rows)  # (`StatusMixin`'s rule)
    ui.room_tick(app, ("", "no_room"), False)  # the right pane with no room beside the page ...
    clock[0] += ui.NO_ROOM_S
    ui.room_tick(app, ("", "no_room"), False)  # ... NO_ROOM_S: its setup lines in their dialog
    banner = app._see_banner
    assert banner is not None and banner.winfo_exists() and not ui.right_says(app)
    centred(banner, 120)  # (over a narrow viewer at the screen's left edge)
    app._see_pane_screen = (R5_LEFT, None)  # (the left pane asked for: the dialog keeps clear of its place)
    clock[0] += 1
    ui.room_tick(app, ("", "no_room"), False)
    assert banner.winfo_exists() and not covering(app, R5_LEFT)
    # the room back: the dialog goes in the same tick, its lines back in the pane
    app._see_pane_screen = (R5_LEFT, R5_RIGHT)
    ui.room_tick(app, ("", ""), False)
    assert app._see_banner is None and not banner.winfo_exists() and ui.right_says(app)
    assert not covering(app, R5_RIGHT)
    # with the indicators switched off the dialog is no pane's stand-in: it stays where it was put
    app.settings.see_through_indicators = False
    app._show_banner()
    banner = app._see_banner
    centred(banner, 120)
    ui.room_tick(app, ("", "switched_off"), False)
    assert banner.clear_of() == "" and covering(app, R5_LEFT)
    banner.destroy()


def test_panes_tick_notes_where_on_the_screen_each_pane_is_asked_for(tmp_path, monkeypatch):
    from test_see_panes import SPREAD, FakeOver, fake_app

    class Placed(FakeOver):
        def client_origin(self):
            return (100, 50)

    monkeypatch.setattr(ui, "pane_on_screen", lambda box, origin: box)  # (whatever monitors this machine has)
    app = fake_app(tmp_path, _see_through=Placed())
    ui.panes_tick(app)
    (_l, left, *_), (_r, right, *_) = app._see_through.handed[-1]
    assert ui.pane_place(app, "left") == (left[0] + 100, left[1] + 50, left[2] + 100, left[3] + 50)
    assert ui.pane_place(app, "right") == (right[0] + 100, right[1] + 50, right[2] + 100, right[3] + 50)
    assert ui.pane_place(app, "bubble") is None
    app.settings.see_through_indicators = False  # (the right one asked for none: no place)
    ui.panes_tick(app)
    assert ui.pane_place(app, "right") is None and ui.pane_place(app, "left") is not None
    app._see_ground = None  # (no ground: neither)
    ui.panes_tick(app)
    assert ui.pane_place(app, "left") is None and pn.overlap(left, SPREAD) == 0


def test_a_window_is_moved_aside_of_a_panes_place_as_little_as_it_must_on_the_work_area():
    from taslation.ui.layout import AWAY_PX, aside

    box = (810, 120, 952, 900)
    assert aside((100, 300, 500, 400), box, WORK) == (100, 300)  # (clear of it already: where it is)
    assert aside((440, 300, 940, 400), box, WORK) == (810 - AWAY_PX - 500, 300)  # (left of it: the shorter move)
    assert aside((900, 300, 1400, 400), box, WORK) == (952 + AWAY_PX, 300)  # (right of it)
    assert aside((440, 300, 940, 400), box, (0, 0, 1000, 1040)) == (810 - AWAY_PX - 500, 300)
    assert aside((0, 300, 990, 400), box, (0, 0, 1000, 1040)) is None  # (no room either side: left as it is)
    assert aside((440, 1000, 940, 1100), box, WORK) == (440, 1000)  # (below the place: meets nothing)


def test_a_tip_goes_left_of_its_pane_where_the_right_side_would_lie_over_the_other_pane():
    from taslation.ui.tooltip import TIP_GAP, tip_beside

    other = (500, 100, 600, 700)  # (the right pane of a narrow viewer, the left pane's row at 300-450)
    row = (300, 200, 450, 230)
    assert tip_beside((200, 40), row, WORK) == (450 + TIP_GAP, 200)  # (as ever, with nothing to avoid)
    assert tip_beside((200, 40), row, WORK, other) == (300 - TIP_GAP - 200, 200)  # (left: clear of it)
    # no room on the left, the right side over the other pane: beyond that pane, clear of both
    assert tip_beside((200, 40), (8, 200, 150, 230), WORK, (160, 100, 300, 700)) == (300 + TIP_GAP, 200)


# ------------------------------------------------------------------ every row not all on show has its tip
# The owner's session: the right pane's status row said "11 lines translated (4 s). - 1 worth a look (with Reader
# mode off, Review > ..." and ended in "..." at its fourth line, and resting the pointer on it showed nothing (the
# tip was the control rows' alone). Every row whose words are not all on show is noted now where the pane cuts
# them, and the sentence on the lines worth a look has a row of its own, whole.
LONG_TITLE = "Sample Reader - Chapter 12: The Long Road Home (Part 3) - Sample Series, Volume 2 - Library"
LONG_BOOK = "A book whose name goes on and on " * 3 + "Volume 9"
BANNER = ("The translation program could not use the graphics card, so the translation runs on the processor and is "
          "slower; Restart the translator in File tries again.")
GUARD = "Offline guard: a connection to the internet was refused while TASlation was translating this page."
SOURCE = "長い吹き出しの日本語がずっと続いていく、とても長い台詞です。" * 3
TRANSLATION = "A long line of the bubble's translation that goes on well past the five lines a pane gives it. " * 2


def page_result(review=1, waiting=2):
    """A page as the window keeps it once read: 11 lines translated in 4 s, *review* of them worth a look, *waiting*
    not translated yet; its bubbles 60 px apart from (10, 10, 60, 60), each with a long Japanese line and its
    translation."""
    from PIL import Image

    from taslation.regions import PageResult

    frame = Image.new("RGB", (8, 8))
    regions = [SimpleNamespace(bbox=(10 + 60 * i, 10, 60 + 60 * i, 60), flags=("short",) if i < review else (),
                               status="translated" if i < 11 else "untranslated", source_text=SOURCE,
                               translated_text=TRANSLATION) for i in range(11 + waiting)]
    return PageResult(image=frame, original=frame, regions=regions, timings={"translate": 4.0}, cache_misses=1,
                      fingerprints=["a" * 16])


FONT = "Sample Hand Lettering"


def every_row(code, role="translator"):
    """The window as the panes read it in see-through mode with a row of every kind, most of them longer than a
    narrow pane shows (in the window language *code*, set in force): the left pane's controls; a setup line, the
    offline guard, the lines of another tab, the state, the pages left, the column, what the status line of the page
    on show says besides its routine (in the window's words, `StatusMixin._summary` and its font note: lines waiting,
    a suggested font missing), the pages gone by too fast, the plate of the lines worth a look; the foot (a page
    filling in, the mode, the translator, a viewer of a long title, the book's pages translated, the target language
    and a long book name)."""
    from taslation.capture import WindowInfo
    from taslation.ui.banner import PROBLEM_COLOURS
    from taslation.ui.status import StatusMixin

    from taslation.ui.side_model import SideModel

    i18n.set_language(code)
    result = page_result()
    model = SideModel()  # (four pages behind the reader, in the order of work, 40 lines to go; three gone by)
    for seq in range(1, 9):
        model.update(seq, "", "read", "missed" if seq in (5, 6, 7) else "waiting")
    model.show(8)
    model.set_backlog(4, 40, False, 0, 0.0, queue=(1, 2, 3, 4))
    return SimpleNamespace(
        _see_hidden=True, _see_through=None, auto_var=Var(True), lang_var=Var("Portuguese (Brazil)"),
        role_var=Var(role), last_result=result, _compute_where="gpu", book_var=Var(LONG_BOOK),
        selected=WindowInfo(hwnd=5, title=LONG_TITLE, class_name="Reader", pid=5, rect=(0, 0, 800, 600)),
        status_var=Var(StatusMixin._summary(result, role == "translator")), guard_var=Var(GUARD),
        _status_page=result.original,
        _font_note=lambda: i18n.tr(" - the suggested font \"{font}\" is not installed").format(font=FONT),
        _see_banner_rows=[(BANNER, PROBLEM_COLOURS, None)],
        _tab_away=True, _pick_trial=object(),
        _side=SimpleNamespace(slot=None, model=model, now=lambda: 0.0),
        _fill=SimpleNamespace(final=None, states=["lettered"] * 3 + ["read"] * 5, filled=3),
        _see_bubble=(id(result.original), (10, 10, 60, 60), 0.0, 0.0),
        settings=SimpleNamespace(see_through_indicators=True))


def drawn_words(monkeypatch):
    """What the panes write, (y, words) of each line drawn (`ImageDraw.text`, noted and drawn as ever)."""
    from PIL import ImageDraw

    said = []
    text = ImageDraw.ImageDraw.text

    def noted(self, xy, words, *args, **kwargs):
        said.append((xy[1], words))
        return text(self, xy, words, *args, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", noted)
    return said


def shown_and_noted(rows, width, code, dpi, said):
    """*rows* drawn *width* px wide (`pn.render`): for each row with words, (the row, the words its plate's lines say,
    without their spaces, the picture's cut at its plate)."""
    said.clear()
    picture = pn.render(rows, width, code, dpi, pn.DARK)
    out, y, gap = [], 0, pn.scaled(pn.ROW_GAP, dpi)
    for row, _face, _lines, h, _cut in pn._measure(rows, width, code, dpi):
        if row.text:  # (the column has no words of its own: its pages' are theirs)
            shown = "".join(words for at, words in said if y <= at < y + h).replace(" ", "").replace("\u00a0", "")
            out.append((row, shown, picture.cut_at(2, y + h // 2)))
        y += h + gap
    return out


@pytest.mark.skipif(not LANGUAGES, reason="none of the panes' fonts on this machine")
def test_every_row_whose_words_are_not_all_on_show_has_its_whole_words_noted_for_its_tip(english_after, monkeypatch):
    said = drawn_words(monkeypatch)
    cut_kinds, seen = set(), set()
    for code in [c for c in ("en", "ja", "de") if c in LANGUAGES]:
        app = every_row(code)
        changing, foot = ui.right_rows(app)
        kinds = {BANNER: "setup", GUARD: "guard", ui._(ui.TAB_AWAY): "tab", ui._(ui.PICK_AGAIN): "pick"}
        assert [r.name for r in changing] == ["", "", "", "", ui.STATE_ROW, ui.LEFT_ROW, "", "", "", ui.REVIEW_ROW]
        kinds.update(zip((r.text for r in changing[4:]), ("state", "left", "", "status", "missed", "review")))
        kinds.update(zip((r.text for r in foot), ("progress", "mode", "translator", "viewer", "pages", "book")))
        assert changing[6].kind == "stack" and changing[-1].kind == "open" and len(foot) == 6
        assert changing[7].text == (ui._("{n} line(s) not translated yet: press Translate.").format(n=2) + JOINER
                                    + ui._(" - the suggested font \"{font}\" is not installed").format(font=FONT)
                                    .strip(" -"))  # (the page's line less its routine: its seconds to the log)
        groups = {"left": ui.left_rows(app), "changing": changing, "foot": foot}
        # the words each row stands for, as the pane would say them whole: its own, but for the two its caller
        # shortens in the middle (the viewer's title, the book's name), told here from what the window has
        sources = {"viewer": ui._("Viewer: {title}").format(title=LONG_TITLE),
                   "book": f"{ui._language_shown(app)} · {LONG_BOOK}"}
        for dpi in (96, 144):
            for width in (pn.TEXT_LEAST, 100, 140, 200):
                for name, rows in groups.items():
                    for row, shown, at in shown_and_noted(rows, pn.scaled(width, dpi), code, dpi, said):
                        kind = "control" if row.kind not in ("text", "stack", "open") else kinds[row.text]
                        seen.add(kind)
                        words = sources.get(kind, row.text)
                        where = (code, dpi, width, kind, row.text)
                        if shown == words.replace(" ", ""):
                            assert at is None, where  # (all on show: no tip)
                        else:  # (a row cut, whatever cut it: its whole words noted at its plate)
                            assert at is not None and at[1] == words, where
                            cut_kinds.add(kind)
        if code == "en":  # (the title cut in the middle: its tip the pane's own row with the whole title)
            assert foot[3].whole == "Viewer: " + LONG_TITLE and "…" in foot[3].text
            assert foot[5].whole == "Portuguese (Brazil) · " + LONG_BOOK
    assert seen == {"control", "setup", "guard", "tab", "pick", "state", "left", "status", "missed", "review",
                    "progress", "mode", "translator", "viewer", "pages", "book"}
    assert {"control", "setup", "guard", "status", "translator", "viewer", "book"} <= cut_kinds


def right_pane_on_screen(app, width, at=(1700, 120)):
    """The right pane of *app*'s rows drawn *width* px wide in a column 1600 px high, shown on the screen at *at*: (its
    picture, its screen box); the window's memo of it as `panes_tick` leaves it."""
    changing, foot = ui.right_rows(app)
    picture = pn.render_column([], changing, foot, width, 1600, "en", 96, pn.DARK)
    app._see_pane_memo = {"right": (None, picture, (0, 0, *picture.size))}
    app._see_right_used = "right"
    return picture, (at[0], at[1], at[0] + picture.size[0], at[1] + picture.size[1])


@pytest.mark.parametrize("role", ["translator", "reader"], ids=["editing", "Reader mode"])
def test_a_status_row_cut_has_its_whole_words_in_a_tip_after_the_delay_and_a_row_whole_none(monkeypatch, english_after,
                                                                                            role):
    clock, pointer, made = [100.0], [None], []
    monkeypatch.setattr(ui.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(ui.window, "cursor_pos", lambda: pointer[0])
    monkeypatch.setattr(ui, "show_tip", lambda window, words, box, avoid=None: made.append((words, box, avoid))
                        or Shown())
    app = every_row("en", role)
    picture, screen = right_pane_on_screen(app, 100)
    left = (8, 120, 150, 900)
    over = SimpleNamespace(pane_shown=lambda side: screen if side == "right" else left)
    status = next(row.text for row in ui.right_rows(app)[0] if "press Translate" in row.text)
    (box, words), = [cut for cut in picture.cuts if cut[1] == status]  # (cut at its fourth line)
    middle = (screen[0] + 10, screen[1] + (box[1] + box[3]) // 2)
    assert picture.hit(10, (box[1] + box[3]) // 2) == ""  # (a text row: a click there goes to the viewer)
    pointer[0] = middle
    ui.tip_tick(app, over)
    clock[0] += 0.3
    ui.tip_tick(app, over)
    assert made == []  # (not before the delay)
    clock[0] += 0.25
    ui.tip_tick(app, over)
    assert made == [(status, (screen[0], screen[1] + box[1], screen[2], screen[1] + box[3]), left)]
    assert "press Translate" in made[0][0]  # (the words the pane cut)
    # a row whole: no tip however long the pointer rests on it; the plate of the lines worth a look in either mode
    tops, y = [], 0
    for plate in pn._measure(ui.right_rows(app)[0][:6], 100, "en", 96):  # (the rows above the column)
        tops.append((plate[0], y))
        y += plate[3] + pn.ROW_GAP
    whole = [(row, top) for row, top in tops if picture.cut_at(10, top + 5) is None]
    assert whole and ui.right_rows(app)[0][-1].name == ui.REVIEW_ROW
    for _row, top in whole:
        pointer[0] = (screen[0] + 10, screen[1] + top + 5)
        ui.tip_tick(app, over)
        clock[0] += 5
        ui.tip_tick(app, over)
        assert len(made) == 1 and app._see_tip is None


@pytest.mark.parametrize("work, left, right", [
    ((0, 0, 1920, 1040), (8, 120, 150, 900), (1770, 120, 1912, 900)),  # (a spread on a whole screen: left of its pane)
    ((0, 0, 1920, 1040), (8, 120, 150, 900), (810, 120, 952, 900)),  # (a viewer on the left half: right of its pane)
    ((0, 0, 800, 600), (8, 60, 150, 560), (420, 60, 562, 560)),  # (a small screen: wrapped narrower, between them)
], ids=["spread", "half", "small"])
def test_a_long_tip_is_wrapped_on_the_viewer_s_monitor_clear_of_both_panes_and_never_activated(hidden_root, monkeypatch,
                                                                                               work, left, right):
    import tkinter.font as tkfont

    from taslation.ui import tooltip

    shown = []
    monkeypatch.setattr(tooltip.ScreenTip, "_reveal", staticmethod(shown.append))
    monkeypatch.setattr(tooltip.layout, "work_area", lambda widget, x=None, y=None: work)
    words = ("11 line(s) translated in 4 s. - 2 line(s) not translated yet: press Translate. - the suggested font "
             "\"Sample Hand\" is not installed")
    row = (right[0], right[1] + 200, right[2], right[1] + 260)
    tip = tooltip.ScreenTip(hidden_root, words, row, left)
    window = tip.tip
    assert shown == [window] and window.state() == "withdrawn" and window.overrideredirect()  # (`show_quietly` alone)
    lines = str(window.winfo_children()[0].cget("text")).split("\n")
    wrap = min(tooltip.TIP_WRAP_PX, tooltip.tip_room(row, work, left) - tooltip.TIP_EDGE_PX)
    measure = tkfont.nametofont("TkDefaultFont").measure
    assert len(lines) > 1 and " ".join(lines) == words and all(measure(line) <= wrap for line in lines)
    x, y = window._placed_at
    placed = (x, y, x + window.winfo_reqwidth(), y + window.winfo_reqheight())
    assert work[0] <= placed[0] and placed[2] <= work[2] and work[1] <= placed[1] and placed[3] <= work[3]
    assert pn.overlap(placed, left) == 0 and pn.overlap(placed, right) == 0  # (neither pane's place)
    assert placed[1] == row[1]  # (level with its row)
    tip.hide()


# ------------------------------------------------------------------ the page's line: its routine to the log, a plate
@pytest.mark.parametrize("code", ["en", "ja", "de"])  # (German: the longest of the three)
def test_the_page_s_line_leaves_its_routine_to_the_log_and_its_lines_worth_a_look_to_a_plate_in_either_mode(
        code, english_after):
    from taslation.ui.status import StatusMixin

    if code not in LANGUAGES:
        pytest.skip(f"the panes' font for {code} is not on this machine")
    for role in ("translator", "reader"):
        i18n.set_language(code)
        result = page_result(review=1, waiting=0)
        app = every_row(code, role)
        app.status_var, app._see_banner_rows, app.guard_var, app._tab_away, app._side = (
            Var(StatusMixin._summary(result, role == "translator")), [], Var(""), False, None)
        app.last_result, app._status_page, app._fill, app._font_note = result, result.original, None, lambda: ""
        changing, foot = ui.right_rows(app)
        # (the page's line all routine: no row - its lines and seconds go to the log -; its line worth a look a plate)
        assert [row.name for row in changing] == [ui.STATE_ROW, ui.LEFT_ROW, ui.REVIEW_ROW], role
        assert changing[0].text == ui._(ui.STATE_WAITING) and changing[1].text == ui._(ui.LEFT_NONE)
        assert changing[2].kind == "open" and changing[2].text == ui._("Worth a look: 1 line")
        result = page_result(review=2, waiting=2)
        app.last_result, app._status_page = result, result.original
        app.status_var = Var(StatusMixin._summary(result, role == "translator"))
        changing, foot = ui.right_rows(app)
        assert [row.text for row in changing[2:]] == [
            ui._("{n} line(s) not translated yet: press Translate.").format(n=2),
            ui._("Worth a look: {n} lines").format(n=2)]
        app._result_on_show = lambda: False  # (another page on show: its lines worth a look not this one's)
        assert ui.REVIEW_ROW not in [row.name for row in ui.right_rows(app)[0]]
        del app._result_on_show
        for dpi in (96, 144):  # (the plate whole in the right pane's width, a place a click acts on)
            w = pn.scaled(200, dpi)
            picture = pn.render_column([], changing, foot, w, pn.scaled(1600, dpi), code, dpi, pn.DARK)
            assert picture is not None and changing[3].text not in {words for _box, words in picture.cuts}, dpi
            box = dict(picture.hits)[ui.REVIEW_ROW]
            assert picture.hit((box[0] + box[2]) // 2, (box[1] + box[3]) // 2) == ui.REVIEW_ROW


def test_the_page_s_head_sentence_goes_to_the_log_in_english_whatever_the_window_s_language(english_after, caplog):
    import logging

    from taslation.pipeline import summary
    from taslation.ui import jobs

    i18n.set_language("ja")
    result = page_result(review=2, waiting=0)
    with caplog.at_level(logging.INFO, logger=jobs.LOG.name):
        jobs._log_page(result)
        jobs._log_page(object())  # (no page: nothing raised)
    said = [r.getMessage() for r in caplog.records if r.name == jobs.LOG.name and r.levelno == logging.INFO]
    assert said == [f"the page: {summary(result)}"] and "worth a look" in said[0] and "translated" in said[0]


@pytest.mark.parametrize("role", ["translator", "reader"])
def test_a_click_on_either_plate_opens_what_it_names_in_either_mode_and_nothing_else_of_the_pane_acts(
        role, english_after, monkeypatch):
    from taslation.ui import new_names
    from taslation.ui.status import StatusMixin

    i18n.set_language("en")
    result = page_result(review=2, waiting=0)
    app = every_row("en", role)
    app.status_var, app._see_banner_rows, app.guard_var, app._tab_away, app._side = (
        Var(StatusMixin._summary(result, role == "translator")), [], Var(""), False, None)
    app.last_result, app._status_page, app._fill, app._font_note = result, result.original, None, lambda: ""
    opened = []
    app.open_review = lambda: opened.append(("review", role))  # (Review > Check translations (page)...)
    monkeypatch.setattr(new_names, "offer_row", lambda window, dpi=96, target_font="": pn.Row(
        new_names.ROW_NAME, "New names: 2", "open"))
    monkeypatch.setattr(new_names, "open_offer", lambda window: opened.append(("names", role)) or True)
    changing, foot = ui.right_rows(app)
    assert [row.name for row in changing][-2:] == [ui.REVIEW_ROW, new_names.ROW_NAME]  # (two plates, apart)
    assert all(row.kind == "open" for row in changing[-2:])
    picture = pn.render_column([], changing, foot, pn.scaled(200, 96), pn.scaled(1600, 96), "en", 96, pn.DARK)
    app._see_pane_memo, app._see_right_used, app._see_clicked = {"right": (None, picture, (0, 0))}, "right", []
    app._see_place_entry = None
    hits = dict(picture.hits)
    for name in (ui.REVIEW_ROW, new_names.ROW_NAME):
        box = hits[name]
        assert ui.pane_click(app, "right", (box[0] + box[2]) // 2, (box[1] + box[3]) // 2) == name
    assert opened == [("review", role), ("names", role)] and app._see_asked  # (the keys to what opens)
    rows = [box for name, box in picture.hits if name not in (ui.REVIEW_ROW, new_names.ROW_NAME)]
    assert rows == []  # (nothing else of the right pane takes a click: its other rows are words)
    assert ui.pane_click(app, "right", 5, 5) == "" and len(opened) == 2  # (the state row: words alone)


def test_a_row_cut_in_the_middle_is_cut_there_again_in_a_narrower_pane_not_at_its_end_too():
    face = pn.font("en", pn.scaled(pn.FONT_PX, 96))
    head, words = "Viewer: ", "Stand-in reader t2dd26a4bc3"
    wide = pn.middle_cut(words, pn.fits_line("en", 96))
    row = pn.Row("", head + wide, "text", lines=1, whole=head + words, middle=(head, words, ""))
    # (the narrowest pane: 96 px, or as wide as the font in use needs for the words' first and last character beside
    # the head - Segoe UI leaves that room at 96 px, DejaVu Sans at about 100)
    narrowest = max(96, pn._text_w(face, head + "S…3") + 2 * pn.scaled(pn.PAD, 96))
    for width in (150, 120, narrowest):
        (_row, _face, lines, _h, cut_off), = pn._measure([row], width, "en", 96)
        assert len(lines) == 1 and not cut_off and "..." not in lines[0] and lines[0].count("…") == 1, (width, lines)
        assert pn._text_w(face, lines[0]) <= width - 2 * pn.scaled(pn.PAD, 96), (width, lines)
        assert lines[0].startswith(head + "S") and lines[0].endswith("3"), (width, lines)
