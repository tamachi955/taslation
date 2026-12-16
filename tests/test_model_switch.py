"""The window's offer of the translation model a language needs (`ui.model_switch`): the question in plain words (the
size to download, the room freed), PLaMo's licence agreed to first, the model no longer needed removed after the
install, the language put back after a no, the setup check's ``translator.model_missing`` leading to the offer once;
and the two dialogs (`ui.dialogs.translator_model`), TASlation's own, no system message box."""

from __future__ import annotations

import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from taslation import translator_install as ti
from taslation.i18n import CATALOGS, set_language
from taslation.messages import Message
from taslation.translate.models import PLAMO, QWEN
from taslation.ui import model_switch as ms
from taslation.ui.dialogs import translator_model as tm


class Var:
    def __init__(self, value: str):
        self.value = value

    def get(self) -> str:
        return self.value

    def set(self, value: str) -> None:
        self.value = value


class Window(ms.ModelSwitchMixin):
    """The parts of the window the offer uses: the settings, the "To:" box, the status line, `after`."""

    def __init__(self, tmp: Path, models: list[str] | None, language: str = "English"):
        self.settings = SimpleNamespace(translator_model="auto", state_dir=tmp / "state", models_dir=tmp / "models")
        self.models = models
        self.lang_var = Var(language)
        self.statuses: list[str] = []
        self.kept: list[str] = []
        self.later: list = []

    def _models_now(self):
        return self.models

    def status(self, text):
        self.statuses.append(str(text))

    def _target_chosen(self):
        self.kept.append(self.lang_var.get())

    def after(self, _ms, callback):
        self.later.append(callback)

    def wait_window(self, _w):
        pass


@pytest.fixture
def boxes(monkeypatch):
    """The questions asked and told (answered from ``answers`` by a piece of their text, else no), the licence (agreed
    or not), the install (its outcome; *after* run as the dialog runs it), the models removed (``removable`` False:
    their files are held)."""
    seen = SimpleNamespace(asked=[], told=[], answers={}, agree=True, outcome="done", installs=[], removed=[],
                           removable=True)

    def ask(_parent, text, yes=None, no=None, *, no_first=False, **_k):
        seen.asked.append((text, yes, no, no_first))
        return next((a for piece, a in seen.answers.items() if piece in text), False)

    def tell(_parent, text, **_k):
        seen.told.append(text)

    class Licence:
        def __init__(self, _master):
            self.agreed = seen.agree

    class Install:
        def __init__(self, _master, model, installer, after=None):
            seen.installs.append((model, installer))
            self.outcome = ti.Outcome(seen.outcome)
            self.after_result = after() if (after and seen.outcome == "done") else None

    monkeypatch.setattr(ms, "ask", ask)
    monkeypatch.setattr(ms, "tell", tell)
    monkeypatch.setattr(ms, "LicenceDialog", Licence)
    monkeypatch.setattr(ms, "InstallDialog", Install)

    def remove(model, models_dir):
        if seen.removable:
            seen.removed.append(model.id)
        return seen.removable

    monkeypatch.setattr(ti, "remove_model", remove)
    return seen


def test_from_qwen_to_plamo_one_question_and_the_licence(tmp_path, boxes):
    w = Window(tmp_path, [QWEN.id], "English")
    boxes.answers = {"needs the translation model": True}
    assert w._translator_ready("English", "Turkish")
    text, yes, no, _first = boxes.asked[0]
    assert len(boxes.asked) == 1 and (yes, no) == ("Download", "Not now")
    assert "PLaMo 3 Translate 2B" in text and "about 1.8 GB" in text
    assert "Qwen3.5 4B is not needed for English and is then removed, which frees about 2.7 GB." in text
    assert ti.has_agreed(tmp_path / "state")  # the licence's agreement written down
    assert boxes.removed == [QWEN.id]
    assert boxes.installs[0][0] == "PLaMo 3 Translate 2B" and boxes.installs[0][1].language == "English"
    assert w.statuses[-1].startswith("PLaMo 3 Translate 2B is installed.") and "Qwen3.5 4B was removed" in w.statuses[-1]


def test_a_model_file_still_held_is_not_said_to_be_removed(tmp_path, boxes):
    """(a server of another TASlation serving it: the file stays, and the status line does not say it went)"""
    w = Window(tmp_path, [QWEN.id], "English")
    boxes.answers = {"needs the translation model": True}
    boxes.removable = False
    assert w._translator_ready("English", "Turkish")
    assert len(boxes.asked) == 1 and boxes.removed == []
    assert w.statuses[-1].startswith("PLaMo 3 Translate 2B is installed.") and "was removed" not in w.statuses[-1]


def test_to_turkish_plamo_goes_with_the_one_yes_and_no_licence(tmp_path, boxes):
    w = Window(tmp_path, [PLAMO.id], "Turkish")
    boxes.answers = {"needs the translation model": True}
    boxes.agree = False  # (never shown: Qwen has no licence step)
    assert w._translator_ready("Turkish", "English")
    assert "Qwen3.5 4B" in boxes.asked[0][0] and "about 2.7 GB" in boxes.asked[0][0]
    assert "PLaMo 3 Translate 2B is not needed for Turkish" in boxes.asked[0][0]
    assert boxes.removed == [PLAMO.id] and len(boxes.asked) == 1


def test_a_no_puts_the_language_before_back(tmp_path, boxes):
    w = Window(tmp_path, [PLAMO.id], "Turkish")
    assert not w._translator_ready("Turkish", "English")
    assert w.lang_var.get() == "English" and w.kept == ["English"]
    assert w.statuses == ["The language stays English: Turkish needs Qwen3.5 4B, which is not installed."]
    assert boxes.installs == []


def test_a_no_with_nothing_to_go_back_to_says_translation_is_off(tmp_path, boxes):
    w = Window(tmp_path, [], "German")
    assert not w._translator_ready("German", "French")  # French has no model either
    assert w.lang_var.get() == "German"
    assert w.statuses[-1].startswith("Translation is off: German needs PLaMo 3 Translate 2B")


def test_no_to_the_licence_downloads_nothing(tmp_path, boxes):
    w = Window(tmp_path, [QWEN.id], "English")
    boxes.answers = {"needs the translation model": True}
    boxes.agree = False
    assert not w._translator_ready("English", "Turkish")
    assert boxes.installs == [] and not ti.has_agreed(tmp_path / "state")
    # Qwen writes English too and translates it meanwhile (translate.models.choose): the language stays, as the
    # banner's translator.other_model says
    assert w.lang_var.get() == "English"
    assert "translating with Qwen3.5 4B for now" in w.statuses[-1]


def test_no_puts_the_language_back_when_nothing_stands_in(tmp_path, boxes):
    w = Window(tmp_path, [PLAMO.id], "Turkish")
    boxes.answers = {"needs the translation model": False}
    assert not w._translator_ready("Turkish", "English")
    assert w.lang_var.get() == "English" and boxes.installs == []


def test_one_offer_when_the_box_and_the_setup_check_both_find_the_model_missing(tmp_path, boxes):
    w = Window(tmp_path, [PLAMO.id], "Turkish")
    boxes.answers = {"needs the translation model": False}
    w._model_missing_seen([_missing("Turkish")])  # the check the "To:" box started came back first
    assert not w._translator_ready("Turkish", "English")
    for call in list(w.later):
        call()
    assert len(boxes.asked) == 1


def test_a_model_taslation_does_not_know_in_the_settings_is_never_offered(tmp_path, boxes):
    w = Window(tmp_path, [], "English")
    w.settings.translator_model = "gemma3:4b"
    assert w._translator_ready("Turkish", "English")
    w._model_missing_seen([_missing("Turkish")])
    for call in list(w.later):
        call()
    assert boxes.asked == []


def test_a_licence_agreed_before_is_not_shown_again(tmp_path, boxes, monkeypatch):
    ti.record_agreement(tmp_path / "state", "install")
    monkeypatch.setattr(ms, "LicenceDialog", lambda _m: pytest.fail("the licence again"))
    w = Window(tmp_path, [], "English")
    boxes.answers = {"needs the translation model": True}
    assert w._translator_ready("English")


@pytest.mark.parametrize("outcome, said", [("cancelled", "Stopped. Nothing was left on the disk."),
                                           ("failed", "Check the network and the disk space, and try again."),
                                           ("no_room", "too little disk space"),
                                           ("refused", "Trying again will not help: update TASlation")])
def test_an_install_that_did_not_end_well_says_so_and_puts_the_language_back(tmp_path, boxes, outcome, said):
    w = Window(tmp_path, [PLAMO.id], "Turkish")
    boxes.answers = {"needs the translation model": True}
    boxes.outcome = outcome
    assert not w._translator_ready("Turkish", "English")
    assert said in boxes.told[-1] and boxes.removed == []  # nothing is removed before the new one is there
    assert w.lang_var.get() == "English"
    if outcome == "refused":  # a file the server refuses: no advice to try again
        assert "network" not in boxes.told[-1] and "issues page" in boxes.told[-1]


def test_a_model_that_is_there_or_a_models_folder_not_looked_at_asks_nothing(tmp_path, boxes):
    assert Window(tmp_path, [PLAMO.id])._translator_ready("French", "English")
    assert Window(tmp_path, None)._translator_ready("Turkish", "English")  # (the request will say what is wrong)
    assert boxes.asked == []


def _missing(language: str) -> Message:
    """What the setup check says (`translate.models.missing_message`, the runtime's own)."""
    from taslation.translate.models import missing_message, model_for_language

    return missing_message(model_for_language(language), language)


def test_the_setup_check_leads_to_the_offer_once(tmp_path, boxes):
    w = Window(tmp_path, [], "English")
    w._model_missing_seen([_missing("English")])
    w._model_missing_seen([_missing("English")])
    assert len(w.later) == 1
    w.later.pop()()
    assert len(boxes.asked) == 1 and "PLaMo 3 Translate 2B" in boxes.asked[0][0]
    w._model_missing_seen([_missing("English")])
    assert w.later == []  # asked once: the status line says the rest


def test_every_string_of_the_offer_is_in_every_language():
    from taslation.locales.features import translator_models

    for key in translator_models.TEXTS:
        for code, catalog in CATALOGS.items():
            if code != "en":
                assert catalog.get(key), (code, key)
    assert tm.LICENCE_TEXT in translator_models.TEXTS


def test_the_licence_in_the_window_is_the_revised_one_with_its_articles_in_every_language():
    from taslation.locales.features import translator_models

    text = tm.LICENCE_TEXT
    assert ti.PLAMO_LICENCE_REVISED in text and text.count("•") == 5
    for words in ("non-commercial use is free", "(article 3)", "18 or older", "(article 2)",
                  "what comes out of it", "no rights to other people's works (article 9)",
                  "without a note that it is PLaMo's output", "a book or another long publication",
                  "make it public for training or in a form usable for training, you must tell them",
                  "models trained on it fall under this licence (article 5)", "without any warranty",
                  "(article 7)"):
        assert words in text, words
    assert "only with a clear note" not in text  # (the text before the revision of 2026-11-09)
    assert "make it public, you must tell them" not in text  # (... and before that of 2026-11-17)
    for code, translated in translator_models.TEXTS[text].items():
        head, *bullets = translated.split("•")
        assert "2026" in head and "17" in head and len(bullets) == 5, code
        for bullet, article in zip(bullets, "32957"):  # each point with its article, as in English
            assert article in bullet, (code, article)


# ---- the dialogs


def test_the_licence_waits_for_the_tick(hidden_root):
    dialog = tm.LicenceDialog(hidden_root)
    try:
        assert str(dialog.agree_btn.cget("state")) == "disabled" and not dialog.tick.get()
        dialog._agree()
        assert not dialog.agreed and dialog.winfo_exists()
        assert dialog.urls == list(ti.PLAMO_LICENCE_URLS)
        assert "article 5" in dialog.text and "18" in dialog.text
        dialog.tick_box.invoke()
        assert str(dialog.agree_btn.cget("state")) == "normal"
        dialog.agree_btn.invoke()
        assert dialog.agreed and not dialog.winfo_exists()
    finally:
        if dialog.winfo_exists():
            dialog.destroy()


def test_the_licence_speaks_the_window_s_language(hidden_root):
    set_language("ja")
    dialog = tm.LicenceDialog(hidden_root)
    try:
        assert dialog.title() == CATALOGS["ja"]["The licence of PLaMo"] and dialog.text == CATALOGS["ja"][tm.LICENCE_TEXT]
        dialog._cancel()
        assert not dialog.agreed
    finally:
        if dialog.winfo_exists():
            dialog.destroy()


class FakeInstaller:
    def __init__(self, steps, end="done", hold: threading.Event | None = None):
        self.steps, self.end, self.hold = steps, end, hold
        self.on_progress = None
        self.cancelled = threading.Event()

    def run(self):
        for step in self.steps:
            self.on_progress(step)
        if self.hold is not None:
            self.cancelled.wait(5)
            return ti.Outcome("cancelled")
        return ti.Outcome(self.end)

    def cancel(self):
        self.cancelled.set()


def _wait(dialog, root, seconds=10.0):
    end = time.monotonic() + seconds
    while dialog.winfo_exists() and time.monotonic() < end:
        root.update()
        time.sleep(0.02)


def test_the_install_dialog_shows_how_far_and_ends_with_the_outcome(hidden_root):
    gb = PLAMO.size_bytes
    installer = FakeInstaller([{"phase": "download", "done": gb // 2, "total": gb}, {"phase": "check"},
                               {"phase": "done"}])
    after = []
    dialog = tm.InstallDialog(hidden_root, "PLaMo 3 Translate 2B", installer, after=lambda: after.append(1) or True)
    _wait(dialog, hidden_root)
    assert not dialog.winfo_exists() and dialog.outcome.state == "done" and dialog.after_result is True
    assert dialog.lines == ["Downloading PLaMo 3 Translate 2B: 0.9 of 1.8 GB", "Checking the download..."]


def test_cancel_stops_the_install_and_the_dialog_waits_for_its_cleanup(hidden_root):
    total = QWEN.size_bytes
    installer = FakeInstaller([{"phase": "download", "done": total * 3 // 10, "total": total}],
                              hold=threading.Event())
    dialog = tm.InstallDialog(hidden_root, "Qwen3.5 4B", installer, after=lambda: pytest.fail("after a cancel"))
    hidden_root.update()
    dialog.cancel_btn.invoke()
    assert installer.cancelled.is_set() and str(dialog.cancel_btn.cget("state")) == "disabled"
    _wait(dialog, hidden_root)
    assert dialog.outcome.state == "cancelled" and dialog.lines[0] == "Downloading Qwen3.5 4B: 0.8 of 2.7 GB"


def test_the_dialogs_are_taslation_s_own():
    text = Path(tm.__file__).read_text("utf-8") + Path(ms.__file__).read_text("utf-8")
    assert "messagebox" not in text
