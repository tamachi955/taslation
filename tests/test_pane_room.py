"""The side panes on the screens a book is read on (`panes.width_for`'s *cut*, `ui.seethrough`): for every window
language and the frames listed - a whole screen at the monitor's own scale, a two-page spread in its middle
round(1.406 x height) px wide - which step each pane ends in by the program's own rows and rules: whole ("full": as
it was before the cut), narrower with its words cut with an ellipsis or wrapped ("cut"), or hidden. Where a pane
fitted before, nothing of it changes, to the pixel; a row cut keeps CUT_CHARS characters and its square button, toggle's
box and arrowhead whole, and its whole words come in a tip beside the pane; a pane hidden a while for lack of room
brings the note of the menu's key (the left one, once a session) or sends the setup's lines to their dialog (the right
one). Synthetic frames, the system's fonts where the machine has them (a language whose first font is missing is
left out); no window is shown, the pointer is never read (its reading is put in its place).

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
                           for text in (row.text, *row.alike) for piece in pn._pieces(text)), (code, size, scale)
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
    least = max(2 * pn.PAD + square + pn.cut_least(face, "Translate"),
                2 * pn.PAD + pn.TOGGLE_PX + 6 + pn.cut_least(face, "Auto-translate"),
                2 * pn.PAD + pn.LIST_MARK_PX + pn.cut_least(face, "Portuguese (Brazil)"))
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
    assert narrow is not None and narrow.size[0] == pn.TEXT_LEAST and narrow.cuts == ()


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
    from taslation.ui import shortcuts

    app = SimpleNamespace(_see_through=SimpleNamespace(key_state=lambda name: "held"))
    assert shortcuts.current().of("open_menu") and ui.room_note(app) == ui.NO_ROOM.format(key="Ctrl+F2")
    monkeypatch.setattr(shortcuts, "_CURRENT", [shortcuts.Keymap().with_key("open_menu", "Shift+F7")])
    assert ui.room_note(app) == ui.NO_ROOM.format(key=shortcuts.key_text("Shift+F7"))
    app._see_through = SimpleNamespace(key_state=lambda name: "refused")  # (another program holds it)
    assert ui.room_note(app) == ui.NO_ROOM_BUTTON
    monkeypatch.setattr(shortcuts, "_CURRENT", [shortcuts.Keymap().with_key("open_menu", None)])
    app._see_through = None
    assert ui.room_note(app) == ui.NO_ROOM_BUTTON  # (no key)
    i18n.set_language("ja")
    assert ui.room_note(app) == i18n.tr(ui.NO_ROOM_BUTTON) != ui.NO_ROOM_BUTTON
    monkeypatch.setattr(shortcuts, "_CURRENT", [shortcuts.Keymap()])
    assert "Ctrl+F2" in ui.room_note(app) and ui.room_note(app) != ui.NO_ROOM.format(key="Ctrl+F2")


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
    assert tip_beside((200, 40), (8, 200, 150, 230), WORK, (160, 100, 300, 700)) == (150 + TIP_GAP, 200)  # (no room
    # on the left: beside the pane as before)
