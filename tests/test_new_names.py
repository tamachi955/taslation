"""A name the translations brought that the series sheet lacks, offered to the sheet (`ui.new_names`): which names are
new (the sheet has it as a character, as a term, among the names it renders, declined - or not), the right pane's
row that offers them (its words, its count, its font, its plate), what a click opens and that nothing opens by itself,
the dialog's answers (`dialogs.new_names`), what Add writes (a character with its rendering and sex, the sheet in use
taken again), the declined names kept in the sheet's own file across a restart, and the sex the book's lines suggest
(the lines gathered, the choice shown selected with what it went by, written only by Add). Headless: fake windows, a
scratch store, the dialog on the hidden root."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from taslation import panes as pn
from taslation.annotations import GENDERS, CharacterSheet, Glossary, GlossaryStore
from taslation.i18n import CATALOGS, set_language
from taslation.locales.features import new_names as texts
from taslation.notes import series_key, sheet_key
from taslation.sexguess import NO_GUESS, Evidence, Guess
from taslation.translate.renderings import BookNames
from taslation.ui import new_names as nn
from taslation.ui import seethrough as ui
from taslation.ui.dialogs import new_names as dialog_mod
from taslation.ui.dialogs.new_names import NewNameDialog

from test_see_panes import Var, fake_app

BOOK = "Sample 3"
PAIRS = [("柚葉さん、おはよう", "Morning, Yuzuha-san."), ("竜司くん！", "Ryuji-kun!"),
         ("芦藤（あしふじ）が来た", "Ashifuji is here."), ("ピヨちゃんだ", "It's Piyo-chan."),
         ("季和さんは？", "Where's Kiwa-san?")]


def names_from(pairs=PAIRS) -> BookNames:
    names = BookNames()
    for source, translation in pairs:
        names.learn(source, translation)
    return names


class Window:
    """The parts of the window the offer uses: the boxes, the pipeline's sheet and names, the store, the worker."""

    def __init__(self, sheets: GlossaryStore, book: str = BOOK, language: str = "English", names=None):
        self.glossary_store = sheets
        self.book_var, self.lang_var = Var(book), Var(language)
        self.pipeline = SimpleNamespace(glossary=sheets.open(sheet_key(sheets, book), language),
                                        book_names=names if names is not None else names_from())
        self.said: list[tuple[str, dict]] = []
        self.refreshed: list[tuple[str, str]] = []
        self._jobs = SimpleNamespace(put=lambda job: job())

    def say(self, key, **values):
        self.said.append((key, values))

    def _refresh_premises(self, book, language):  # (the worker: the pipeline takes the sheet again)
        self.refreshed.append((book, language))
        self.pipeline.glossary = self.glossary_store.open(sheet_key(self.glossary_store, book), language)


@pytest.fixture
def sheets(tmp_path):
    return GlossaryStore(tmp_path / "glossary")


def sheet_of(sheets, language="English") -> Glossary:
    return sheets.open(sheet_key(sheets, BOOK), language)


# ------------------------------------------------------------------ which names are new
def test_a_name_is_new_unless_the_sheet_has_it_as_a_character_a_term_a_name_it_renders_or_a_declined_one():
    held = names_from().held
    assert list(held) == ["柚葉", "竜司", "芦藤", "ピヨ", "季和"]
    sheet = Glossary("x.json", "Sample")
    assert nn.new_names(held, sheet) == list(held.items())  # (in the order the book showed them)
    sheet.set_character(CharacterSheet(name="竜司", rendering="Ryūji"))  # a character
    sheet.set("芦藤", "Ashifuji")  # a term
    sheet.set_character(CharacterSheet(name="樫戸朔", rendering="Kashido Saku", addresses={"季和": "Kiwa"}))
    sheet.decline("柚葉")  # declined: no person's name
    assert nn.new_names(held, sheet) == [("ピヨ", "Piyo")]
    sheet.set_character(CharacterSheet(name="ピョ", rendering="Pyo"))  # (the OCR's ピヨ for ピョ: one name)
    assert nn.new_names(held, sheet) == []
    assert nn.new_names(held, Glossary("x.json", "Sample"), done=["柚葉", "竜司"])[0] == ("芦藤", "Ashifuji")
    assert nn.new_names(held, None) == []


def test_nothing_is_offered_without_a_book_a_sheet_of_its_own_or_a_pipeline(sheets):
    window = Window(sheets)
    assert window.pipeline.glossary.series == series_key(BOOK) and len(nn.waiting(window)) == 5
    window.book_var.set("")
    assert nn.waiting(window) == [] and nn.offer_row(window) is None
    window.book_var.set("Another series 2")  # (the pipeline still holds the sheet of the book before)
    assert nn.waiting(window) == []
    window.book_var.set(BOOK)
    window.lang_var.set("German")  # (the boxes say another language than the sheet in use)
    assert nn.waiting(window) == []
    window.lang_var.set("English")
    window.pipeline.glossary = None
    assert nn.waiting(window) == []
    window.pipeline = None
    assert nn.waiting(window) == [] and not nn.open_offer(window)


# ------------------------------------------------------------------ the row
def test_the_row_offers_one_name_with_its_rendering_or_counts_several(sheets, monkeypatch):
    monkeypatch.setattr(pn, "covers", lambda lang, text: True)
    window = Window(sheets, names=names_from(PAIRS[:1]))
    row = nn.offer_row(window)
    assert (row.name, row.kind, row.text, row.whole) == ("new_names", "button", "New name: 柚葉 = Yuzuha", "")
    window.pipeline.book_names.learn(*PAIRS[1])
    row = nn.offer_row(window)
    assert row.text == "New names: 2" and row.lang == ""
    set_language("ja")
    try:
        assert nn.offer_row(window).text == "新しい名前: 2 個"
    finally:
        set_language("en")


def test_the_row_is_set_in_a_font_that_draws_it_and_cut_to_one_line_of_the_pane(sheets, monkeypatch):
    window = Window(sheets, names=names_from([("柚葉さん", "Yuzuha-san")]))
    drawn = {"en": "", "ja": "柚葉"}  # (what each font draws beyond the Latin letters)
    monkeypatch.setattr(pn, "covers", lambda lang, text: all(ch.isascii() or ch in drawn.get(lang, "") for ch in text))
    row = nn.offer_row(window)
    assert row.text == "New name: 柚葉 = Yuzuha" and row.lang == "ja"  # (the window's font lacks the kanji)
    drawn["ja"] = ""  # (no font draws the name as the book writes it: the rendering alone)
    row = nn.offer_row(window)
    assert row.text == "New name: Yuzuha" and row.lang == ""
    long = names_from([("柚葉さん", "Yuzuha" * 12 + "-san")])
    window.pipeline.book_names = long
    monkeypatch.setattr(pn, "covers", lambda lang, text: True)
    row = nn.offer_row(window)
    assert row.text.endswith("...") and row.whole == "New name: 柚葉 = " + "Yuzuha" * 12
    assert pn.width_for([row], "en", 96, fill=True) == pn.INDICATORS_W  # (the pane keeps its width)


def test_the_row_comes_last_among_the_right_panes_changing_rows_and_a_click_on_it_asks_for_the_dialog(
        tmp_path, sheets, monkeypatch, hidden_root):
    opened: list[float] = []
    monkeypatch.setattr(nn, "open_offer", lambda app: opened.append(app._see_asked) or True)
    window = Window(sheets)
    app = fake_app(tmp_path, book_var=window.book_var, glossary_store=sheets, pipeline=window.pipeline)
    before = list(hidden_root.winfo_children())
    changing, _foot = ui.right_rows(app)
    assert changing[-1].name == "new_names" and changing[-1].text == "New names: 5"
    ui.panes_tick(app)
    right = app._see_through.handed[-1][1]
    picture = app._see_pane_memo[app._see_right_used][1]
    box = dict(picture.hits)["new_names"]
    assert right[2] == (box,)  # (the right pane takes a click on that plate alone)
    assert opened == [] and list(hidden_root.winfo_children()) == before  # (nothing opened by itself)
    assert getattr(app, "_new_name_dialog", None) is None
    app._see_through.clicks = [("right", (box[0] + box[2]) // 2, (box[1] + box[3]) // 2, 0.0)]
    ui.panes_tick(app)
    assert len(opened) == 1 and opened[0] > 0  # (asked for: the dialog takes the keys as it shows)
    assert [n for _t, n in app._see_clicked] == ["new_names"]


def test_the_offer_opens_no_dialog_by_itself_after_a_page_and_none_when_nothing_waits(sheets, hidden_root):
    window = Window(sheets, names=BookNames())
    window.pipeline.book_names.learn(*PAIRS[0])  # (a page brought a name: only the row says so)
    assert nn.offer_row(window) is not None and not hidden_root.winfo_children()
    sheet = sheet_of(sheets)
    sheet.decline("柚葉")
    sheet.save()
    window._refresh_premises(BOOK, "English")
    assert nn.waiting(window) == [] and not nn.open_offer(window)


# ------------------------------------------------------------------ the answers
def test_add_puts_a_character_with_its_rendering_and_sex_in_the_sheet_and_the_sheet_is_taken_again(sheets):
    window = Window(sheets)
    assert nn.add_name(window, BOOK, "English", "柚葉", "Yuzuha", "female")
    person = sheet_of(sheets).get_character("柚葉")
    assert (person.name, person.rendering, person.gender) == ("柚葉", "Yuzuha", "female")
    assert window.refreshed == [(BOOK, "English")] and window.pipeline.glossary.get_character("柚葉") is not None
    assert "柚葉" not in dict(nn.waiting(window))
    assert window.said[-1] == (nn.ADDED, {"name": "柚葉"})
    assert "- 柚葉 = Yuzuha (female)" in window.pipeline.glossary.format()  # (what the model is told)
    assert nn.add_name(window, BOOK, "English", "竜司", "Ryuji", "")  # (sex not stated: no gender)
    assert sheet_of(sheets).get_character("竜司").gender == ""


def test_a_name_added_waits_no_more_before_the_worker_took_the_sheet_again(sheets):
    window = Window(sheets)
    window._jobs = SimpleNamespace(put=lambda job: None)  # (the worker busy with a page)
    assert nn.add_name(window, BOOK, "English", "柚葉", "Yuzuha", "male")
    assert "柚葉" not in dict(nn.waiting(window))


def test_a_character_made_meanwhile_keeps_its_facts_and_gets_those_it_lacks(sheets):
    sheet = sheet_of(sheets)
    sheet.set_character(CharacterSheet(name="柚葉", rendering="Yuzuha", role="the heroine"))
    sheet.save()
    window = Window(sheets)
    assert nn.add_name(window, BOOK, "English", "柚葉", "Yusuha", "female")
    person = sheet_of(sheets).get_character("柚葉")
    assert (person.rendering, person.role, person.gender) == ("Yuzuha", "the heroine", "female")


def test_a_declined_name_is_kept_in_the_sheet_and_not_offered_again_after_a_restart(sheets):
    window = Window(sheets)
    assert nn.decline_name(window, BOOK, "English", "芦藤")
    assert window.said[-1] == (nn.DECLINED, {"name": "芦藤"}) and "芦藤" not in dict(nn.waiting(window))
    assert sheet_of(sheets).not_names == ["芦藤"] and sheet_of(sheets).get_character("芦藤") is None
    restarted = Window(sheets)  # (a new session: the sheet from its file, the book's names found again)
    assert "芦藤" not in dict(nn.waiting(restarted)) and "柚葉" in dict(nn.waiting(restarted))
    assert "芦藤" not in restarted.pipeline.glossary.format()  # (never told to the model)
    other = Window(sheets, language="German")  # (another language's sheet: offered there)
    assert "芦藤" in dict(nn.waiting(other))


def test_a_sheet_that_cannot_be_opened_is_said_and_the_offer_stays(sheets, monkeypatch):
    window = Window(sheets)

    def locked(*_a, **_k):
        raise PermissionError("locked")

    monkeypatch.setattr(sheets, "open", locked)
    assert not nn.add_name(window, BOOK, "English", "柚葉", "Yuzuha", "female")
    assert not nn.decline_name(window, BOOK, "English", "柚葉")
    assert window.said[-1][0] == "Could not open the series dictionary: {error}" and "柚葉" in dict(nn.waiting(window))


# ------------------------------------------------------------------ the declined names in the sheet's file
def test_the_declined_names_are_written_only_once_there_is_one_and_join_on_a_merge(sheets):
    sheet = sheet_of(sheets)
    assert "not_names" not in sheet.to_json()  # (a sheet without any is written as before)
    assert sheet.decline("芦藤") and not sheet.decline("芦藤") and sheet.to_json()["not_names"] == ["芦藤"]
    assert sheet.is_empty and sheet.format() == ""  # (they tell the model nothing)
    other = Glossary("y.json", "Sample")
    other.decline("鳥居")
    assert sheet.merge(other) == 0 and sheet.not_names == ["芦藤", "鳥居"]
    back = Glossary.from_json({**sheet.to_json(), "not_names": ["a", 3, "", "a"]}, sheet.path)
    assert back.not_names == ["a", "3"]


# ------------------------------------------------------------------ the dialog
def test_the_dialog_goes_through_the_names_and_gives_each_answer(hidden_root):
    added, declined = [], []
    d = NewNameDialog(hidden_root, [("柚葉", "Yuzuha"), ("芦藤", "Ashifuji"), ("竜司", "Ryuji")], "Sample", "English",
                      on_add=lambda *a: added.append(a) or True, on_decline=lambda n: declined.append(n) or True)
    assert d.name_entry.instate(["readonly"]) and d.name_var.get() == "柚葉" and d.rendering_var.get() == "Yuzuha"
    assert str(d.counter.cget("text")) == "Name 1 of 3" and d.gender_var.get() == ""
    assert [str(r.cget("text")) for r in d.gender_radios] == ["(not set)", "Female", "Male", "Genderless"]
    d.rendering_var.set("Yuzuha ")
    d.gender_var.set("female")
    d.add()
    assert added == [("柚葉", "Yuzuha", "female")] and d.name_var.get() == "芦藤" and d.gender_var.get() == ""
    d.decline()
    assert declined == ["芦藤"] and str(d.counter.cget("text")) == "Name 3 of 3"
    d.later()  # (the last one: the dialog closes, the name keeps its offer)
    assert d.closed and not d.winfo_exists() and len(added) == 1


def test_an_answer_that_could_not_be_written_keeps_the_dialog_on_that_name(hidden_root):
    d = NewNameDialog(hidden_root, [("柚葉", "Yuzuha")], "Sample", "English", on_add=lambda *a: False,
                      on_decline=lambda n: False)
    assert str(d.counter.cget("text")) == ""  # (one name: no counter)
    d.add()
    d.decline()
    assert not d.closed and d.name_var.get() == "柚葉"
    d.close()
    assert d.closed


def test_the_click_opens_the_dialog_on_the_names_waiting_and_its_add_writes_the_sheet(sheets, hidden_root,
                                                                                        monkeypatch):
    window = Window(sheets, names=names_from(PAIRS[:2]))
    opened: list[NewNameDialog] = []

    def made(_master, *a, **k):  # (the fake window is no Tk widget: the hidden root is the dialog's parent)
        opened.append(NewNameDialog(hidden_root, *a, **k))
        return opened[-1]

    monkeypatch.setattr(dialog_mod, "NewNameDialog", made)
    assert nn.open_offer(window)
    (d,) = opened
    assert window._new_name_dialog is d and d.names == [("柚葉", "Yuzuha"), ("竜司", "Ryuji")]
    assert nn.open_offer(window) and len(opened) == 1  # (the one open brought up)
    d.gender_var.set("female")
    d.add()
    assert sheet_of(sheets).get_character("柚葉").gender == "female" and d.name_var.get() == "竜司"
    d.close()


# ------------------------------------------------------------------ the sex the book's lines suggest
GUESSES = {"柚葉": Guess("female", Evidence("柚葉お嬢様", 2)), "竜司": Guess("male", Evidence("俺", 1))}


def regions(*specs):
    """The page on show's regions: (status, Japanese, speaker) each."""
    return SimpleNamespace(regions=[SimpleNamespace(status=s, source_text=t, speaker=p) for s, t, p in specs])


def test_a_guessed_sex_is_chosen_when_its_name_is_shown_with_one_line_that_says_what_it_went_by(hidden_root):
    d = NewNameDialog(hidden_root, [("柚葉", "Yuzuha"), ("竜司", "Ryuji"), ("芦藤", "Ashifuji")], "Sample", "English",
                      on_add=lambda *a: True, on_decline=lambda n: True, guesses=GUESSES)
    assert d.gender_var.get() == "female" and d.guess_note.winfo_manager() == "grid"
    assert str(d.guess_note.cget("text")) == "Guessed from the book: 柚葉お嬢様 (in 2 line(s)). Please check."
    d.later()  # (each name its own guess and line)
    assert d.gender_var.get() == "male" and str(d.guess_note.cget("text")).startswith("Guessed from the book: 俺 (in 1 ")
    d.later()  # (a name with no guess: "(not set)" and no line, as before)
    assert d.gender_var.get() == "" and str(d.guess_note.cget("text")) == "" and d.guess_note.winfo_manager() == ""
    d.close()
    set_language("ja")
    try:
        d = NewNameDialog(hidden_root, [("柚葉", "Yuzuha")], "Sample", "English", on_add=lambda *a: True,
                          on_decline=lambda n: True, guesses=GUESSES)
        assert str(d.guess_note.cget("text")) == "本の台詞から推測: 柚葉お嬢様（2 行）。確かめてください。"
        d.close()
    finally:
        set_language("en")


def test_without_a_guess_the_box_shows_not_set_and_no_line_as_before(hidden_root):
    for guesses in (None, {}, {"柚葉": NO_GUESS}, {"芦藤": GUESSES["柚葉"]}):
        d = NewNameDialog(hidden_root, [("柚葉", "Yuzuha")], "Sample", "English", on_add=lambda *a: True,
                          on_decline=lambda n: True, guesses=guesses)
        assert d.gender_var.get() == "" and d.guess_note.winfo_manager() == "", guesses
        assert str(d.guess_note.cget("text")) == ""
        d.close()


def test_a_guess_is_written_only_by_add_and_the_readers_choice_wins_over_it(hidden_root):
    added, declined = [], []
    guesses = {**GUESSES, "芦藤": Guess("male", Evidence("芦藤くん", 2))}
    d = NewNameDialog(hidden_root, [("柚葉", "Yuzuha"), ("竜司", "Ryuji"), ("芦藤", "Ashifuji")], "Sample", "English",
                      on_add=lambda *a: added.append(a) or True, on_decline=lambda n: declined.append(n) or True,
                      guesses=guesses)
    d.later()  # (Later: the guessed female goes nowhere)
    assert added == [] and d.name_var.get() == "竜司"
    d.gender_var.set("")  # (the reader takes the guess back: not stated)
    d.add()
    assert added == [("竜司", "Ryuji", "")]
    d.decline()  # (no person's name: the guessed male goes nowhere)
    assert declined == ["芦藤"] and len(added) == 1 and d.closed
    d = NewNameDialog(hidden_root, [("柚葉", "Yuzuha")], "Sample", "English",
                      on_add=lambda *a: added.append(a) or True, on_decline=lambda n: True, guesses=GUESSES)
    d.gender_var.set("genderless")  # (another choice)
    d.add()
    assert added[-1] == ("柚葉", "Yuzuha", "genderless")
    d = NewNameDialog(hidden_root, [("柚葉", "Yuzuha")], "Sample", "English",
                      on_add=lambda *a: added.append(a) or True, on_decline=lambda n: True, guesses=GUESSES)
    d.close()  # (Esc, the close button)
    assert len(added) == 2
    d = NewNameDialog(hidden_root, [("柚葉", "Yuzuha")], "Sample", "English",
                      on_add=lambda *a: added.append(a) or True, on_decline=lambda n: True, guesses=GUESSES)
    d.add()  # (Add as proposed)
    assert added[-1] == ("柚葉", "Yuzuha", "female")


def test_the_lines_are_the_books_translated_ones_each_once_with_the_speakers_of_the_page_on_show(sheets):
    names = BookNames()
    names.learn("柚葉ちゃん 来て", "Come, Yuzuha-chan.")  # (a line joined with a space, as a translator asks it)
    names.learn("柚葉ちゃん 来て", "Yuzuha-chan, come here.")  # (asked again: still one line)
    names.learn("芦藤だ", "It's Ashifuji.")
    window = Window(sheets, names=names)
    assert nn.book_lines(window, names) == [("柚葉ちゃん来て", ""), ("芦藤だ", "")]
    window.last_result = regions(("translated", "柚葉ちゃん\n来て", "竜司"), ("untranslated", "柚葉ちゃん！", ""),
                                 ("dropped", "柚葉ちゃんだ", ""))
    assert nn.book_lines(window, names) == [("柚葉ちゃん来て", "竜司"), ("芦藤だ", "")]
    assert nn.sex_guesses(window, [("柚葉", "Yuzuha")], names) == {"柚葉": NO_GUESS}  # (one line: one point)
    window.last_result.regions.append(SimpleNamespace(status="translated", source_text="柚葉お嬢様", speaker=""))
    assert nn.book_lines(window, names)[-1] == ("柚葉お嬢様", "")  # (given without the model: the names never saw it)
    assert nn.sex_guesses(window, [("柚葉", "Yuzuha")], names)["柚葉"] == Guess("female", Evidence("柚葉お嬢様", 1))
    assert nn.book_lines(window, SimpleNamespace()) == [("柚葉ちゃん来て", "竜司"), ("柚葉お嬢様", "")]
    assert nn.sex_guesses(window, [], names) == {}


def test_the_click_offers_each_name_with_the_sex_its_lines_suggest_and_add_writes_what_is_chosen(sheets, hidden_root,
                                                                                                  monkeypatch):
    lady = [("柚葉お嬢様、お茶です", "Your tea, Lady Yuzuha."), ("柚葉お嬢様！", "Lady Yuzuha!")]
    window = Window(sheets, names=names_from(PAIRS[:2] + lady))
    window.last_result = regions(("translated", "俺が\n行く", "竜司"), ("dropped", "あたしが行く", "竜司"))
    opened: list[NewNameDialog] = []

    def made(_master, *a, **k):
        opened.append(NewNameDialog(hidden_root, *a, **k))
        return opened[-1]

    monkeypatch.setattr(dialog_mod, "NewNameDialog", made)
    assert nn.open_offer(window)
    (d,) = opened
    assert d.names == [("柚葉", "Yuzuha"), ("竜司", "Ryuji")]
    assert d.guesses == {"柚葉": Guess("female", Evidence("柚葉お嬢様", 2)), "竜司": Guess("male", Evidence("俺", 1))}
    assert d.gender_var.get() == "female" and "柚葉お嬢様" in str(d.guess_note.cget("text"))
    assert sheet_of(sheets).get_character("柚葉") is None  # (shown, not written)
    d.add()
    assert sheet_of(sheets).get_character("柚葉").gender == "female"
    assert d.name_var.get() == "竜司" and d.gender_var.get() == "male"
    d.later()
    assert d.closed and sheet_of(sheets).get_character("竜司") is None


# ------------------------------------------------------------------ words
def test_the_sex_is_kept_as_the_words_the_sheet_already_has_for_it():
    assert GENDERS == ("", "female", "male", "genderless")
    assert set(dialog_mod.GENDER_WORDS) == set(GENDERS)


def test_every_new_word_is_in_every_language():
    languages = set(CATALOGS) - {"en"}
    shown = [nn.ONE, nn.ONE_PLAIN, nn.SEVERAL, nn.ADDED, nn.DECLINED, dialog_mod.ABOUT, dialog_mod.COUNTER,
             dialog_mod.ADD, dialog_mod.NOT_A_NAME, *dialog_mod.GENDER_WORDS.values(), dialog_mod.LATER,
             dialog_mod.GUESSED, "Name (as in the book)", "Rendering", "Gender",
             "Series dictionary - {series} [{language}]"]
    for key in shown:
        for lang in languages:
            assert CATALOGS[lang].get(key, "").strip(), (lang, key)
    for key, by_language in texts.TEXTS.items():
        assert set(by_language) == languages, key
