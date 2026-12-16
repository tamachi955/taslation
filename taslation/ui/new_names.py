"""A name the translations brought that the series sheet does not have yet, offered to the sheet (the owner's decision
of 2026-12-05). Measured that day on the sample pages: a character entered in the sheet with their name's rendering
and their sex made every "Mr." said of a woman "Ms." and kept the name spelt alike from page to page, at no cost in
time - but a reader does not know that it pays, and has to open the dictionary and type the name.

* What is new (`new_names`, `waiting`): a name the book's lines have shown with its rendering (`renderings.BookNames`
  of the pipeline: a name before an honorific rendered with it, or a reading in brackets; memory only, one book) that
  the series sheet in use (the pipeline's, `Pipeline.glossary`) has neither as a character's name, nor as a term, nor
  among the names it renders already (the forms a character uses for others, the parts of its names that
  `terms.name_words` knows), nor among the names the reader declined (`annotations.Glossary.not_names`, kept in the
  sheet's own file: for this series and language, across restarts), nor answered in this session (``_new_names_done``:
  the pipeline takes the sheet written again in the worker, a moment later). Names are compared as the term check
  finds them (`terms.fold_kana` from two characters on). With no book, a name that names no book, or a sheet that is
  not the book's in the boxes (another book or language, not taken by the pipeline yet), nothing is offered - there is
  no sheet to write to, as `TranslatorMixin._propose_renderings` has it.
* The offer never gets in the reader's way: one quiet row at the end of the right pane's changing rows (`offer_row`,
  `seethrough.right_rows`) - the right pane holds the indicators, and this says what the translations found, as the
  status line and the lines on the pages behind do there; the left pane holds the controls, rows that stay where the
  reader learnt them. "New name: 柚葉 = Yuzuha", or "New names: 3" with several. It takes a click as the bubble's
  plates do (the right pane takes clicks on its plates alone) and opens no box, takes no focus and lies over nothing
  by itself. Its words are cut to one line of the pane (the whole in a tip) and set in a font that draws them all
  (`panes.covers`: the window's, the Japanese one, the target language's); where none does, the rendering alone.
* A click on it (`open_offer`, `seethrough.PANE_ACTIONS`, as a request of the reader's: the box takes the keys) opens
  `dialogs.new_names.NewNameDialog` on the names waiting then, each with the person's sex as the book's own Japanese
  lines suggest it (`sex_guesses`, `sexguess.guess`: the lines the book's names were looked for in, with the speakers
  of the page on show, `book_lines`; memory only, text only) - a proposal the box shows chosen with what it went by,
  never written without Add. Add to the series dictionary writes a character of the name with the rendering and the
  sex chosen (`add_name`: the sheet opened and saved as `_propose_renderings` does it, a character of that name the
  reader made meanwhile keeping its facts and getting only those it lacks), and the sheet in use is taken again in
  the worker (`TranslatorMixin._refresh_premises`), so that the next pages are translated with it; lines already
  translated are not asked again by themselves (the bubble's Ask again, the circular arrow's Translate again do that).
  Not a person's name keeps the name in the sheet's declined names (`decline_name`). Later leaves the offer as it is.

Nothing here is logged or printed: the names go to the reader's own window and the sheet only."""

from __future__ import annotations

from typing import Any, Iterable, Sequence

from .. import panes as pn
from .. import seethrough as st
from ..annotations import CharacterSheet, Glossary
from ..bookid import generic_book_name
from ..i18n import _
from ..i18n import current as ui_language
from ..names import language_key
from ..notes import legacy_series_key, series_key, sheet_key
from ..sexguess import Guess, guess
from ..terms import FOLD_MIN_CHARS, fold_kana, name_words

ROW_NAME = "new_names"  # the right pane's row (`seethrough.PANE_ACTIONS`)
ONE = "New name: {name} = {rendering}"
ONE_PLAIN = "New name: {rendering}"  # (where no font of the panes draws the name as the book writes it)
SEVERAL = "New names: {n}"
ADDED = "{name} is in the series dictionary now; the pages translated from here on use it."
DECLINED = "{name} is not offered again for this series."


def _key(name: str) -> str:
    """A name as it is compared: through the kana fold from FOLD_MIN_CHARS characters on (`terms.find_term`)."""
    name = name.strip()
    return fold_kana(name) if len(name) >= FOLD_MIN_CHARS else name


def known_names(sheet: Glossary) -> set[str]:
    """The names the sheet *sheet* has (`_key`): its characters' names, its terms, the names its characters' forms
    for others stand for and the name parts it renders (`terms.name_words`), and the names declined (`not_names`)."""
    names = [c.name for c in sheet.characters] + [e.term for e in sheet.entries]
    names += [ja for c in sheet.characters for ja in c.addresses]
    names += list(name_words(sheet)[0])
    names += list(sheet.not_names)
    return {_key(n) for n in names if n and n.strip()}


def new_names(held: dict[str, str], sheet: Glossary | None, done: Iterable[str] = ()) -> list[tuple[str, str]]:
    """(the name as the book writes it, its rendering) for each name *held* (`renderings.BookNames.held`, in the order
    it was found) that *sheet* does not have (`known_names`) and that is not one of *done* (answered already)."""
    if sheet is None:
        return []
    known = known_names(sheet) | {_key(n) for n in done if n}
    return [(name, rendering) for name, rendering in held.items()
            if name.strip() and rendering.strip() and _key(name) not in known]


def _get(var: Any) -> str:
    try:
        value = var.get() if var is not None else ""
    except Exception:  # noqa: BLE001 - (a box going with the window)
        return ""
    return str(value or "")


def in_use(window: Any) -> tuple[str, str, Glossary, Any] | None:
    """(the book, the target language, the series sheet the pipeline translates it with, the book's names) while the
    pipeline's sheet is that of the book and language in the boxes; None otherwise (no book, a name that names no
    book, no pipeline yet, another book's or language's sheet: nothing to offer, nothing to write to)."""
    book = _get(getattr(window, "book_var", None)).strip()
    language = _get(getattr(window, "lang_var", None)).strip() or "English"
    pipeline = getattr(window, "pipeline", None)
    if not book or generic_book_name(book) or pipeline is None:
        return None
    sheet, names = getattr(pipeline, "glossary", None), getattr(pipeline, "book_names", None)
    if not isinstance(sheet, Glossary) or names is None:
        return None
    if sheet.series not in (series_key(book), legacy_series_key(book)):
        return None
    if language_key(sheet.language) != language_key(language):
        return None
    return book, language, sheet, names


def _done(window: Any) -> set[tuple[str, str, str]]:
    """The names answered in this session: (series, language, name)."""
    done = getattr(window, "_new_names_done", None)
    if done is None:
        done = set()
        window._new_names_done = done
    return done


def waiting(window: Any) -> list[tuple[str, str]]:
    """The names new to the sheet in use (`in_use`, `new_names`), found again only when the book's names changed, the
    pipeline took another sheet or the reader answered for one (asked at every tick of the panes: what is held is
    copied and compared, at most `renderings.KEPT_NAMES` names; the sheet is looked through only then)."""
    found = in_use(window)
    if found is None:
        return []
    book, language, sheet, names = found
    done = _done(window)
    try:
        held = dict(names.held)
    except Exception:  # noqa: BLE001 - (names as a test makes them, or none: nothing offered)
        return []
    lang = language_key(language)
    key = (book, lang, len(done))
    memo = getattr(window, "_new_names_memo", None)
    if memo is not None and memo[0] == key and memo[1] is sheet and memo[2] == held:
        return list(memo[3])
    out = new_names(held, sheet, (name for series, at, name in done if series == sheet.series and at == lang))
    window._new_names_memo = (key, sheet, held, out)
    return list(out)


def offer_row(window: Any, dpi: int = st.BASE_DPI, target_font: str = "") -> pn.Row | None:
    """The right pane's row that offers the names waiting (`waiting`; None for none): "New name: {name} =
    {rendering}" for one, "New names: {n}" for several, a button that opens their dialog (`open_offer`). Its words are
    set in the first font of the panes that draws them all (`panes.covers`): the window's language's, the Japanese
    one, *target_font* (the target language's, `seethrough.TARGET_FONTS`); where none draws the name as the book writes
    it, the rendering alone. Cut to one line of the pane, so that the pane keeps its width (the whole in a tip:
    `Row.whole`)."""
    names = waiting(window)
    if not names:
        return None
    if len(names) == 1:
        name, rendering = names[0]
        texts = [_(ONE).format(name=name, rendering=rendering), _(ONE_PLAIN).format(rendering=rendering)]
    else:
        texts = [_(SEVERAL).format(n=len(names))]
    own = ui_language()
    fonts = list(dict.fromkeys(f for f in (own, "ja", target_font) if f))
    chosen = next(((text, lang) for text in texts for lang in fonts if pn.covers(lang, text)), (texts[0], own))
    text, lang = chosen
    face = pn.font(lang, st.scaled(pn.FONT_PX, dpi))
    shown = pn.cut(face, text, st.scaled(pn.INDICATORS_W, dpi) - 2 * st.scaled(pn.PAD, dpi))
    return pn.Row(ROW_NAME, shown, "button", lang="" if lang == own else lang, whole=text if shown != text else "")


def _plain(text: Any) -> str:
    """A line as it is compared: its spaces and line breaks taken out (a translator may have joined its lines with a
    space: `plamo.one_line`)."""
    return "".join(str(text or "").split())


def book_lines(window: Any, names: Any) -> list[tuple[str, str]]:
    """(a Japanese line of the book translated in this session, its speaker or "") for each line once (`_plain`): the
    lines the book's names (*names*, `renderings.BookNames`) were looked for in - the (line, translation) pairs it
    learnt from (`BookNames.state`), which keep no speaker -, and the translated regions of the page on show
    (``last_result``), which give their lines' speakers, and a line given without the model (`linememo`) that the
    names never saw. Memory only, text only: nothing is read from disk, and nothing kept."""
    lines: dict[str, str] = {}
    try:
        learnt = names.state()[2]
    except Exception:  # noqa: BLE001 - (names as a test makes them, or none: the page on show alone)
        learnt = ()
    for source in sorted({str(pair[0]) for pair in learnt}):
        key = _plain(source)
        if key:
            lines.setdefault(key, "")
    result = getattr(window, "last_result", None)
    for region in list(getattr(result, "regions", None) or ()):
        if getattr(region, "status", "") != "translated":
            continue
        key = _plain(getattr(region, "source_text", ""))
        speaker = str(getattr(region, "speaker", "") or "").strip()
        if key and (speaker or key not in lines):
            lines[key] = speaker
    return list(lines.items())


def sex_guesses(window: Any, names: Sequence[tuple[str, str]], book_names: Any) -> dict[str, Guess]:
    """The sex of each person of *names* ((the name as the book writes it, its rendering)) as the book's lines suggest
    it (`sexguess.guess` over `book_lines`), by name: a proposal for the dialog to show chosen, never written by
    itself."""
    if not names:
        return {}
    lines = book_lines(window, book_names)
    return {name: guess(name, lines, rendering) for name, rendering in names}


def open_offer(window: Any) -> bool:
    """The row clicked: the dialog of the names waiting (`dialogs.new_names.NewNameDialog`), each with the sex its
    lines suggest (`sex_guesses`), or the one open brought up. False when none is waiting (nothing opens)."""
    from .dialogs.new_names import NewNameDialog

    dialog = getattr(window, "_new_name_dialog", None)
    try:
        if dialog is not None and not dialog.closed and dialog.winfo_exists():
            dialog.lift()
            dialog.focus_set()
            return True
    except Exception:  # noqa: BLE001 - (one gone with the window: a new one)
        pass
    found, names = in_use(window), waiting(window)
    if found is None or not names:
        return False
    book, language, sheet, book_names = found
    window._new_name_dialog = NewNameDialog(
        window, names, sheet.series, language,
        on_add=lambda name, rendering, gender: add_name(window, book, language, name, rendering, gender),
        on_decline=lambda name: decline_name(window, book, language, name),
        guesses=sex_guesses(window, names, book_names))
    return True


def _open_sheet(window: Any, book: str, language: str) -> Glossary | None:
    """The series sheet of *book* in *language* as its store has it now; None, and the status line says why, when it
    cannot be opened (its file locked, or another series' name)."""
    try:
        return window.glossary_store.open(sheet_key(window.glossary_store, book), language)
    except OSError as e:
        window.say("Could not open the series dictionary: {error}", error=e)
        return None


def _saved(window: Any, sheet: Glossary) -> bool:
    try:
        sheet.save()
    except OSError as e:
        window.say("Could not save the series dictionary: {error}", error=e)
        return False
    return True


def add_name(window: Any, book: str, language: str, name: str, rendering: str, gender: str) -> bool:
    """*name* put in the series sheet of *book* in *language* as a character with *rendering* and *gender* (one of
    `annotations.GENDERS`), the sheet saved and the pipeline's taken again in the worker; one of that name there by
    now (the reader's, made meanwhile) keeps its facts and gets only those it lacks. False when the sheet could not be
    opened or saved (said in the status line)."""
    sheet = _open_sheet(window, book, language)
    if sheet is None:
        return False
    person = CharacterSheet.from_json({"name": name, "rendering": rendering, "gender": gender})
    existing = next((c for c in sheet.characters if c.name == person.name), None)
    if existing is None:
        sheet.set_character(person)
    else:
        existing.fill_from(person)
    if not _saved(window, sheet):
        return False
    _done(window).add((sheet.series, language_key(language), name))
    window._jobs.put(lambda: window._refresh_premises(book, language))
    window.say(ADDED, name=name)
    return True


def decline_name(window: Any, book: str, language: str, name: str) -> bool:
    """*name* kept in the series sheet of *book* in *language* as no person's name (`Glossary.decline`): never
    offered again for that series and language. False when the sheet could not be opened or saved."""
    sheet = _open_sheet(window, book, language)
    if sheet is None:
        return False
    if sheet.decline(name) and not _saved(window, sheet):
        return False
    _done(window).add((sheet.series, language_key(language), name))
    window.say(DECLINED, name=name)
    return True


__all__ = ["ADDED", "DECLINED", "ONE", "ONE_PLAIN", "ROW_NAME", "SEVERAL", "add_name", "book_lines", "decline_name",
           "in_use", "known_names", "new_names", "offer_row", "open_offer", "sex_guesses", "waiting"]
