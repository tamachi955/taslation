"""The region editor on the screen: with Formatting and Adjust... open, no control of its formatting bar beyond the
editor's right edge in any interface language at 100 % and 150 %, nor the region as TASlation draws it and as the page
has it (side by side; one above the other for a wide region), the editor never taller than the screen it is told, Save
on it, and Reset formatting where it was before Adjust... opened (window tests: GitHub's runners). The arithmetic that
keeps it on the screen needs no window."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from taslation.i18n import UI_LANGUAGES, set_language
from taslation.ui import scaling
from taslation.ui.dialogs import fitting, review

SCREEN = 700  # the height of a low screen the tests tell the editor (a 768 px one less its taskbar)


# ------------------------------------------------------------------ the arithmetic, window-free
def test_the_middle_part_gets_the_screen_less_the_rest_of_the_editor():
    assert review.body_room(768, 200, 39) == 768 - 39 - review.EDITOR_MARGIN - 200
    assert review.body_room(768, 200, 39, margin=0) == 768 - 39 - 200
    assert review.body_room(400, 300, 39) == review.BODY_LEAST  # (however low the screen, a few lines show)
    assert review.body_room(1440, 200, 39) > review.body_room(720, 200, 39)  # (a taller screen: more of it shows)


def test_an_editor_grown_at_the_screen_s_bottom_moves_up_and_no_further():
    assert review.top_within(100, 400, 0, 728) == 100  # (whole on the screen: left where it is)
    assert review.top_within(500, 400, 0, 728) == 328  # (its bottom on the work area's)
    assert review.top_within(500, 900, 40, 728) == 40  # (taller than the screen: its title bar stays on it)
    assert review.top_within(10, 100, 40, 728) == 40


def test_a_part_s_content_fills_only_a_view_larger_than_it_asks_for():
    assert fitting.stretched(400, 1) == 0  # (not on the screen yet: as large as it asks)
    assert fitting.stretched(400, 400) == 0
    assert fitting.stretched(400, 380) == 0  # (a smaller view cuts it off or scrolls it; never squeezes it)
    assert fitting.stretched(400, 520) == 520


# ------------------------------------------------------------------ the editor on the screen (runners)
@pytest.fixture
def scaled_root(hidden_root, monkeypatch):
    """The hidden root, its scaling put back afterwards (other tests measure in it)."""
    before = float(hidden_root.tk.call("tk", "scaling"))
    monkeypatch.setattr(scaling, "window_dpi", lambda widget: None)
    yield hidden_root
    hidden_root.tk.call("tk", "scaling", before)
    scaling.refresh_fonts(hidden_root)
    set_language("en")


def _full_editor(root, size=(190, 191)):
    """An editor with everything it can show: the region as TASlation draws it beside the page's (pictures of *size*),
    a note and a line on where the line came from, Ask again, Previous and Next, Copy and Paste format, the report."""
    import numpy as np
    from PIL import Image

    from taslation.pipeline import manual_region
    from taslation.ui import formats

    region = manual_region(np.full((300, 400, 3), 255, np.uint8), (20, 20, 198, 199))
    region.status, region.translated_text, region.font_size = "translated", "Nice weather today, huh?", 31
    region.source_text = "いい天気だね"
    return review.EditBubbleDialog(root, region, ["Ken"], on_save=lambda data: None, on_drop=lambda: None,
                                   on_ask=lambda mode, answer: False, place=(3, 12),
                                   on_preview=lambda *a, **k: None, on_step=lambda *a: None,
                                   clip=formats.FormatClip(), on_report=lambda with_text: None,
                                   note="A line the window says once, long enough to wrap in the editor's width.",
                                   came_from="From an imported file: Someone, 2026-12-11",
                                   crop=Image.new("RGB", size, "white"), lettered=Image.new("RGB", size, "gray"))


def _within(d, widgets, code, scale) -> None:
    """*widgets* lie within the editor's width and the part of the middle that shows."""
    left, right = d.winfo_rootx(), d.winfo_rootx() + d.winfo_width()
    seen = d.body.canvas.winfo_rootx() + d.body.canvas.winfo_width()
    for w in widgets:
        assert left <= w.winfo_rootx() and w.winfo_rootx() + w.winfo_width() <= min(right, seen), \
            (code, scale, _words(w), w.winfo_rootx() + w.winfo_width(), right, seen)


def _on_screen(d) -> None:
    """The editor shown (its master, the hidden root, never is: as a transient of it, it would stay hidden too)."""
    d.wm_transient("")
    d.geometry("+0+0")
    d.deiconify()
    d.update()


def _shown(widget) -> list:
    found, stack = [], list(widget.winfo_children())
    while stack:
        w = stack.pop()
        if w.winfo_ismapped():
            found.append(w)
            stack.extend(w.winfo_children())
    return found


def _words(widget) -> str:
    try:
        return f"{widget.winfo_class()} {widget.cget('text')!r}"
    except Exception:  # (a frame, a box: no text)
        return widget.winfo_class()


@pytest.mark.parametrize("scale", [1.0, 1.5])
def test_the_editor_keeps_within_its_width_and_the_screen_in_every_language(scaled_root, scale):
    scaling.apply_scale(scaled_root, scale, dpi=96)
    # Windows never maps a window made while its root is hidden (it stays 1 x 1): the root is shown, tiny, for the
    # time of this test, and hidden again.
    scaled_root.geometry("1x1+0+0")
    scaled_root.deiconify()
    scaled_root.update()
    try:
        _every_language(scaled_root, scale)
    finally:
        scaled_root.withdraw()


def _every_language(scaled_root, scale) -> None:
    for code in UI_LANGUAGES:
        set_language(code)
        d = _full_editor(scaled_root)
        try:
            d.fit_height(SCREEN)
            _on_screen(d)
            if not d.bar.winfo_manager():
                d.format_btn.invoke()
                d.update()
            bar_width = d.bar.winfo_width()
            reset = (d.reset_btn.winfo_rootx() - d.bar.winfo_rootx(), d.reset_btn.winfo_rooty() - d.bar.winfo_rooty())
            d.drawn.adjust_btn.invoke()
            d.update()
            assert d.drawn.adjust.winfo_ismapped() and d.drawn.letter_btns["larger"].winfo_ismapped(), code
            left, right = d.winfo_rootx(), d.winfo_rootx() + d.winfo_width()
            _within(d, _shown(d.bar), code, scale)  # (the middle part cuts off the rest)
            # the Erase row on the first screen and the line under it, whole in every language
            _within(d, [*_shown(d.erase_bar), d.drawn.erase_label, d.erased_label], code, scale)
            assert d.erase_bar.winfo_ismapped() and d.erased_label.winfo_ismapped() and d.erased_var.get(), code
            # the region as TASlation draws it on the left of the page's, both in the editor's width
            assert not d.stacked and d.lettered_label.winfo_rootx() < d.crop_label.winfo_rootx(), (code, scale)
            _within(d, (d.lettered_label, d.crop_label), code, scale)
            # never taller than the screen it is told; the middle part scrolls, Save and Cancel stay on it
            assert d.winfo_reqheight() <= SCREEN and d.winfo_height() <= SCREEN, (code, scale, d.winfo_reqheight())
            assert d.body.scrolls(), (code, scale)
            top, bottom = d.winfo_rooty(), d.winfo_rooty() + d.winfo_height()
            for button in (d.save_btn, *d.step_btns.values()):
                assert button.winfo_ismapped() and not d.body.holds(button), (code, scale)
                assert top <= button.winfo_rooty() and button.winfo_rooty() + button.winfo_height() <= bottom, \
                    (code, scale, _words(button))
                assert left <= button.winfo_rootx() and button.winfo_rootx() + button.winfo_width() <= right, \
                    (code, scale, _words(button))
            # Reset formatting stays where it was, above Adjust...'s panel (the bar's last group)
            assert d.bar.groups[-1] is d.drawn.adjust_group, code
            assert d.reset_btn.winfo_rooty() < d.drawn.adjust.winfo_rooty(), code
            if d.bar.winfo_width() == bar_width:
                assert (d.reset_btn.winfo_rootx() - d.bar.winfo_rootx(),
                        d.reset_btn.winfo_rooty() - d.bar.winfo_rooty()) == reset, code
            # the wheel over the middle part scrolls it; folded again, Adjust...'s panel leaves no room behind
            d.body.canvas.yview_moveto(0)
            assert fitting.wheel_scrolls(d.body, SimpleNamespace(widget=d.content, delta=-120)), code
            assert d.body.canvas.yview()[0] > 0, code
            assert not fitting.wheel_scrolls(d.body, SimpleNamespace(widget=d.text, delta=-120))  # (the box's own)
            d.drawn.adjust_btn.invoke()
            d.update()
            assert d.drawn.adjust_group.winfo_reqheight() <= 1, code
        finally:
            d.destroy()
    # a wide region: as drawn above the page's, both in the editor's width, no taller than the page's alone was
    d = _full_editor(scaled_root, size=(900, 90))
    try:
        d.fit_height(SCREEN)
        _on_screen(d)
        assert d.stacked and d.lettered_label.winfo_rooty() < d.crop_label.winfo_rooty(), scale
        _within(d, (d.lettered_label, d.crop_label), "wide", scale)
        assert d.pictures.winfo_height() <= review.CROP_ROOM[1] + 2 * review.PICTURE_FRAME + review.PICTURE_GAP
        assert d.save_btn.winfo_ismapped(), scale
    finally:
        d.destroy()
