"""The setup window of an installed package (`taslation.ui.dialogs.package_setup`), kept off the screen: what it
offers for the target language, the ticks its button waits for (beside it, not on the page that scrolls), the licence
recorded on that button only, a download that ends well, stops or fails (a stand-in run), and its fit on a 1366 x 768
screen at 100 and 200 % in every window language."""
from __future__ import annotations

import time
import tkinter as tk
from pathlib import Path

import pytest
from fake_engine import install_model

from taslation import package_setup
from taslation import translator_install as tinstall
from taslation.config import OCR_MODELS, Settings
from taslation.i18n import UI_LANGUAGES, set_language
from taslation.translate.models import PLAMO, QWEN
from taslation.ui import scaling
from taslation.ui.dialogs import package_setup as dlg

LOW = (0, 0, 1366, 728)  # the work area of a 1366 x 768 screen with its taskbar
FRAME = (8, 31)  # a window frame's border and its title bar with the top border


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr(tinstall, "free_gb", lambda folder: 100.0)
    monkeypatch.setattr(dlg, "work_area", lambda widget, x=None, y=None: LOW)
    monkeypatch.setattr(dlg, "frame_extents", lambda *_a: FRAME)
    return Settings(state_dir=tmp_path / "state", models_dir=tmp_path / "models")


class FakeRun:
    """A stand-in for `package_setup.SetupRun`: says how far it is, then ends as *state*; *then* runs before it ends
    (files put in place)."""

    def __init__(self, state="done", then=None):
        self.state, self.then = state, then
        self.on_progress = lambda data: None
        self.cancelled = False
        self.made: list[tuple] = []

    def __call__(self, language, ocr_agreed=False, plamo_agreed=False, page_models=False):
        self.made.append((language, ocr_agreed, plamo_agreed))
        self.pages = page_models
        return self

    def run(self):
        self.on_progress({"phase": "download", "done": 500_000_000, "total": 1_000_000_000})
        self.on_progress({"phase": "check", "done": 0, "total": 0})
        if self.then is not None:
            self.then()
        return tinstall.Outcome("cancelled" if self.cancelled else self.state)

    def cancel(self):
        self.cancelled = True


def _dialog(root, settings, language="English", run=None, opened=None):
    return dlg.SetupDialog(root, settings, language, show=False, make_run=run or FakeRun(),
                           opener=(opened.append if opened is not None else lambda url: None))


def _wait(root, dialog, until, seconds=10.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        root.update()
        if until():
            return
        time.sleep(0.01)
    raise AssertionError("the window did not get there")


def _texts(widget) -> str:
    """Every text under *widget* as one line: where a text wraps depends on the system's font."""
    said = []
    for child in widget.winfo_children():
        try:
            said.append(str(child.cget("text")))
        except tk.TclError:
            pass
        said.append(_texts(child))
    return " ".join(" ".join(said).split())


def _install_all(settings, monkeypatch, translator=PLAMO):
    for model in OCR_MODELS:
        for name in model.required:
            path = Path(settings.models_dir) / model.dirname / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"x")
    fonts = package_setup.fonts_dir(settings.models_dir)
    fonts.mkdir(parents=True, exist_ok=True)
    for name, _size in package_setup.FONT_FILES:
        (fonts / name).write_bytes(b"x")
    install_model(monkeypatch, settings.models_dir, translator)


def test_no_tick_is_ticked_and_the_button_waits_for_both(hidden_root, settings):
    d = _dialog(hidden_root, settings)
    assert d.state() == "withdrawn"
    assert not d.ocr_var.get() and not d.plamo_var.get()
    assert str(d.go_btn.cget("state")) == "disabled" and d.go_btn.cget("text") == "Agree and download"
    d.ocr_box.invoke()
    assert str(d.go_btn.cget("state")) == "disabled"  # (PLaMo's licence is not ticked yet)
    d.plamo_box.invoke()
    assert str(d.go_btn.cget("state")) == "normal"
    d.ocr_box.invoke()
    assert str(d.go_btn.cget("state")) == "disabled"
    text = _texts(d)
    assert "CC BY-NC-SA 4.0" in text and "PLaMo Community License" in text and "Noto Sans" in text
    assert "About 2." in text and "100.0 GB free now" in text
    assert d._first_focus() is d.ocr_box


def test_the_ticks_show_with_the_button_and_the_licences_stay_on_the_page(hidden_root, settings):
    """Both ticks are not on the page that scrolls but in the part of the window that never does, right above the
    totals and the button; the licences' texts, addresses and Open stay on the page. The keyboard goes from the page
    (its Open buttons) to the ticks, then the button, then Quit."""
    d = _dialog(hidden_root, settings)
    for box in (d.ocr_box, d.plamo_box):
        assert box.master is d.ticks and not d.page.holds(box)
    assert len(d.open_btns) == 1 + len(tinstall.PLAMO_LICENCE_URLS) and all(d.page.holds(b) for b in d.open_btns)
    page = _texts(d.body)
    assert "CC BY-NC-SA 4.0" in page and "PLaMo Community License" in page
    assert "CC BY-NC-SA 4.0" in " ".join(d.ocr_box.cget("text").split())  # (each tick names its licence)
    assert "PLaMo Community License" in " ".join(d.plamo_box.cget("text").split())
    frm = d.ticks.master
    packed = frm.pack_slaves()  # (from the bottom: the buttons, the reason, the bar, the progress, the totals, the
    assert packed.index(d.ticks) == packed.index(d.totals) + 1 and packed[-1] is d.page  # ticks; the page above)
    made = frm.winfo_children()  # (the order the keyboard goes in)
    assert made.index(d.lang_box.master) < made.index(d.page) < made.index(d.ticks) < made.index(d.go_btn.master)
    assert d.ticks.winfo_children() == [d.ocr_box, d.plamo_box]
    assert d.go_btn.master.winfo_children() == [d.go_btn, d.quit_btn]
    assert d._first_focus() is d.ocr_box


def test_the_ticks_stay_shown_during_a_download_and_plamo_s_is_not_asked_again(hidden_root, settings):
    run = FakeRun(state="failed")
    run.run = lambda: (time.sleep(0.3), tinstall.Outcome("failed"))[1]
    d = _dialog(hidden_root, settings, run=run)
    d.ocr_box.invoke()
    d.plamo_box.invoke()
    d.go_btn.invoke()
    assert d.running and d.ticks.winfo_manager() == "pack"  # (shown, and not to be changed while it runs)
    assert [str(box.cget("state")) for box in d.ticks.winfo_children()] == ["disabled", "disabled"]
    assert d.ocr_var.get() and d.plamo_var.get()
    _wait(hidden_root, d, lambda: d.outcome is not None)
    assert d.go_btn.cget("text") == "Try again" and str(d.go_btn.cget("state")) == "normal"
    assert d.plamo_box is None and d.ticks.winfo_children() == [d.ocr_box]  # (agreed on the press: not asked again)
    assert str(d.ocr_box.cget("state")) == "normal" and d.ocr_var.get() and d.ticks.winfo_manager() == "pack"
    d.go_btn.invoke()
    assert run.made == [("English", True, True), ("English", True, False)]
    _wait(hidden_root, d, lambda: not d.running)


def test_another_language_shows_its_model_and_its_size(hidden_root, settings):
    d = _dialog(hidden_root, settings)
    english = d.needs.total_bytes
    d.lang_box.current(dlg.LANGUAGES.index("Turkish"))
    d._on_language()
    assert d.language == "Turkish" and d.needs.switch.needed == QWEN and d.plamo_box is None
    assert d.needs.total_bytes == english - PLAMO.size_bytes + QWEN.size_bytes
    assert "Qwen3.5 4B" in _texts(d) and "PLaMo Community License" not in _texts(d)
    d.ocr_box.invoke()
    assert str(d.go_btn.cget("state")) == "normal"


def test_the_licence_is_recorded_on_the_button_alone_and_the_run_is_told(hidden_root, settings, monkeypatch):
    run = FakeRun(then=lambda: _install_all(settings, monkeypatch))
    d = _dialog(hidden_root, settings, run=run)
    d.ocr_box.invoke()
    d.plamo_box.invoke()
    assert not tinstall.has_agreed(settings.state_dir)  # (a tick records nothing)
    d.go_btn.invoke()
    assert tinstall.has_agreed(settings.state_dir)
    assert tinstall.load_record(settings.state_dir)["agreed"][tinstall.PLAMO_LICENCE]["where"] == "window"
    assert run.made == [("English", True, True)]
    _wait(hidden_root, d, lambda: d.done)
    assert not d.winfo_exists() and d.language == "English"
    assert dlg.DOWNLOADING.format(done="0.5", total="1.0") in d.lines and "Checking the download..." in d.lines


def test_a_licence_agreed_before_is_not_asked_and_not_passed(hidden_root, settings):
    tinstall.record_agreement(settings.state_dir, "install")
    run = FakeRun(state="failed")
    d = _dialog(hidden_root, settings, run=run)
    assert d.plamo_box is None
    d.ocr_box.invoke()
    d.go_btn.invoke()
    assert run.made == [("English", True, False)]


@pytest.mark.parametrize("state, reason", [("cancelled", dlg.STOPPED), ("failed", dlg.FAILED),
                                           ("no_room", dlg.NO_ROOM), ("refused", dlg.REFUSED)])
def test_a_download_that_did_not_end_well_leaves_the_window_with_try_again(hidden_root, settings, state, reason):
    run = FakeRun(state=state)
    d = _dialog(hidden_root, settings, language="Turkish", run=run)
    d.ocr_box.invoke()
    d.go_btn.invoke()
    assert str(d.lang_box.cget("state")) == "disabled" and d.quit_btn.cget("text") == "Cancel"
    _wait(hidden_root, d, lambda: d.outcome is not None)
    assert d.winfo_exists() and not d.done
    assert d.reason.cget("text").replace("\n", " ") == reason
    assert d.go_btn.cget("text") == "Try again" and str(d.go_btn.cget("state")) == "normal"
    assert d.ocr_var.get()  # (the tick stays as the person left it)
    assert str(d.lang_box.cget("state")) == "readonly" and d.quit_btn.cget("text") == "Quit"
    d.go_btn.invoke()  # (Try again: the same run once more)
    assert len(run.made) == 2


def test_cancel_stops_the_run_and_quit_closes(hidden_root, settings):
    run = FakeRun()
    run.run = lambda: (time.sleep(0.3), tinstall.Outcome("cancelled" if run.cancelled else "done"))[1]
    d = _dialog(hidden_root, settings, language="Turkish", run=run)
    assert d.bind("<Escape>")  # (Escape does what Cancel does: a key event never reaches a window off the screen)
    d.ocr_box.invoke()
    d.go_btn.invoke()
    d.quit_btn.invoke()  # (Cancel while it runs: the window stays)
    assert run.cancelled and d.winfo_exists() and str(d.quit_btn.cget("state")) == "disabled"
    _wait(hidden_root, d, lambda: d.outcome is not None)
    assert d.reason.cget("text").replace("\n", " ") == dlg.STOPPED
    d.quit_btn.invoke()
    assert not d.winfo_exists() and not d.done


def test_nothing_missing_is_one_ok(hidden_root, settings, monkeypatch):
    _install_all(settings, monkeypatch)
    d = _dialog(hidden_root, settings)
    assert d.needs.empty and d.ocr_box is None and d.go_btn.cget("text") == "OK"
    assert d.ticks.winfo_manager() == ""  # (no tick asked: no room kept for them)
    d.go_btn.invoke()
    assert d.done and not d.winfo_exists()


def test_return_presses_the_button_that_has_the_keyboard_else_the_window_s(hidden_root, settings):
    d = _dialog(hidden_root, settings, language="Turkish")
    pressed = []
    d._go = lambda: pressed.append("go")
    d._return(type("Event", (), {"widget": d.ocr_box})())
    assert pressed == ["go"]
    d._return(type("Event", (), {"widget": d.quit_btn})())
    assert not d.winfo_exists()  # (Return on Quit quits)


def test_open_hands_the_licence_s_address_to_the_browser(hidden_root, settings):
    opened: list[str] = []
    d = _dialog(hidden_root, settings, opened=opened)
    for button in d.open_btns:
        button.invoke()
    assert opened == [package_setup.OCR_LICENCE_URL, *tinstall.PLAMO_LICENCE_URLS]


def test_every_text_of_the_window_is_in_every_language():
    from taslation.i18n import CATALOGS
    from taslation.ui.dialogs.translator_model import LICENCE_TEXT

    texts = (dlg.TITLE, dlg.INTRO, dlg.OCR_TEXT, dlg.OCR_TICK, dlg.PLAMO_TICK, dlg.FONTS_TEXT, dlg.TOTALS,
             dlg.DOWNLOADING, dlg.STOPPED, dlg.FAILED, dlg.NO_ROOM, dlg.REFUSED, LICENCE_TEXT, "To:", "Open",
             "Try again", "Quit", "Cancel", "OK", "Download", "Agree and download", "Checking the download...",
             "The full licence, in English and in Japanese:",
             "The translation model for {language} is installed already.")
    for lang in UI_LANGUAGES:
        if lang != "en":
            assert not [text for text in texts if text not in CATALOGS[lang]], lang


@pytest.fixture
def scaled_root(hidden_root, monkeypatch):
    before = float(hidden_root.tk.call("tk", "scaling"))
    monkeypatch.setattr(scaling, "window_dpi", lambda widget: None)
    yield hidden_root
    hidden_root.tk.call("tk", "scaling", before)
    scaling.refresh_fonts(hidden_root)
    set_language("en")


@pytest.mark.parametrize("scale", [1.0, 2.0])
def test_it_fits_a_low_screen_in_every_language(scaled_root, settings, scale):
    """The part that never scrolls (the language, both ticks, the totals, the progress, the longest reason, the
    buttons) and at least LEAST_LINES lines of the page on a 1366 x 768 screen, in every window language."""
    from taslation.i18n import _

    scaling.apply_scale(scaled_root, scale, dpi=96)
    for lang in UI_LANGUAGES:
        set_language(lang)
        d = _dialog(scaled_root, settings)
        d.tell(_(dlg.REFUSED))  # (the longest reason too)
        d.update_idletasks()
        height = d.winfo_reqheight() + FRAME[1] + FRAME[0]
        width = d.winfo_reqwidth() + 2 * FRAME[0]
        page = d.page.canvas.winfo_reqheight()
        assert height <= LOW[3] and width <= LOW[2], (lang, scale, width, height)
        assert page >= dlg.LEAST_LINES * d._line, (lang, scale, page)
        assert d.ocr_box is not None and d.plamo_box is not None
        if scale == 2.0:
            assert d.page.scrolls(), lang  # (the page scrolls there; the ticks and the buttons stay)
        d.destroy()


# ------------------------------------------------------------------ the layout model and LaMa
@pytest.fixture
def pages(monkeypatch):
    """What `package_setup.missing_page_models` says: both, until `.clear()`."""
    missing = list(package_setup.PAGE_MODELS)
    monkeypatch.setattr(package_setup, "missing_page_models", lambda _settings: tuple(missing))
    return missing


def test_the_window_names_them_and_their_licences_without_a_tick(hidden_root, settings, pages):
    d = _dialog(hidden_root, settings, run=FakeRun())
    text = _texts(d)
    assert "comic-text-and-bubble-detector, tagged Apache-2.0, and LaMa, MIT" in text
    assert f"(about {sum(m.mb for m in package_setup.PAGE_MODELS)} MB)" in text
    assert d._must() == [d.ocr_var, d.plamo_var] and d.quit_btn.cget("text") == "Quit"
    d.destroy()


def test_alone_they_are_downloaded_or_the_start_goes_on_without_them(hidden_root, settings, monkeypatch, pages):
    _install_all(settings, monkeypatch)
    d = _dialog(hidden_root, settings)
    assert d.go_btn.cget("text") == "Download" and str(d.go_btn.cget("state")) == "normal"
    assert d.quit_btn.cget("text") == "Close" and not package_setup.offered(settings.state_dir)
    d.quit_btn.invoke()
    assert d.done and package_setup.offered(settings.state_dir)
    run = FakeRun(then=pages.clear)
    d = _dialog(hidden_root, settings, run=run)
    d.go_btn.invoke()
    _wait(hidden_root, d, lambda: d.done)
    assert run.pages is True


def test_their_download_failing_keeps_nothing_from_starting(hidden_root, settings, monkeypatch, pages):
    run = FakeRun(then=lambda: _install_all(settings, monkeypatch))  # (all but the two came)
    d = _dialog(hidden_root, settings, run=run)
    d.ocr_box.invoke()
    d.plamo_box.invoke()
    d.go_btn.invoke()
    _wait(hidden_root, d, lambda: d.done)
    assert run.pages is True and package_setup.offered(settings.state_dir)


def test_a_cancel_in_their_download_leaves_the_window_with_close(hidden_root, settings, monkeypatch, pages):
    _install_all(settings, monkeypatch)
    d = _dialog(hidden_root, settings, run=FakeRun("cancelled"))
    d.go_btn.invoke()
    _wait(hidden_root, d, lambda: d.outcome is not None)
    assert not d.done and d.quit_btn.cget("text") == "Close" and d.go_btn.cget("text") == "Try again"
    d.quit_btn.invoke()
    assert d.done
