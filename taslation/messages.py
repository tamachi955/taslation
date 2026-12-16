"""Messages: what TASlation's working parts tell the reader, as a stable code and its parameters.

Everything the pipeline, the OCR engine, the translator, the window capture and the health checks say - a status
line, a note, an error - is a `Message`: a dotted, stable *code* (for example ``pipeline.translated``) and its
*params* (plain numbers and short strings: page counts, seconds, a window title, a model name, a URL, a key name;
never the text of a book). A param may itself be a `Message` (the error that made a request fail).

The contract, for a window or anything else that shows them:

* ``message.code`` names what is said; ``PARAMS[code]`` lists the params its producers always supply (the
  registry; tests check that every code the package produces is registered and that each producer supplies
  exactly those params). ``message.params`` is a read-only mapping.
* A window maps ``code`` to a template of its own (same placeholders, in its language) and formats it with
  the params; `render` does exactly that for a catalog ``{code: template}``, the English template wherever the
  catalog has none, nested Messages rendered with the same catalog.
* Some codes are followed by a second sentence when one of their params is set (non-zero, non-empty):
  ``FOLLOW_UPS[code]`` lists (param, follow-up code) pairs; the follow-up takes its params from the message.
  `Message.sentences` gives the message and its follow-ups; each is rendered with its own code's template
  and they are joined with `JOINER`. `render` does that too.
* ``str(message)`` is the English text: ``TEMPLATES[code]`` formatted with the params, with its follow-ups.
  `Message` is a ``str`` subclass holding that text, so code that knows nothing of codes (today's window,
  the CLI, a log line) uses it as the string it always got.
* A few codes say a step of Windows' own (install.cmd): on Linux and macOS their English template is
  ``TEMPLATES_ELSEWHERE[code]`` (install.sh in a terminal), read at the Message's making and at each `render`
  (`english_templates`; the languages' catalogs do the same: `taslation.message_texts.catalog`; one rule for both,
  `taslation.systemtexts.layered`). Those that name a part of Windows (the PC, a Windows user) take
  ``TEMPLATES_WORDS[code]`` there, and ``TEMPLATES_MAC_WORDS[code]`` on macOS where the Mac has its own word. The code
  and its params are the same on every system. In an installed package (TRIAL, `taslation.packaged.packaged`:
  Windows alone), which has no install.cmd, those that send the reader to install.cmd take ``TEMPLATES_PACKAGED[code]``
  (its setup window at the next start, File > Download model, Windows' repair of the package).

Templates use ``str.format`` fields. Two additions: a format spec with a bar, ``{n:entry|entries}``, renders the
number and the singular or plural word ("1 entry", "3 entries"); a missing param or one of the wrong type never
raises (the field is shown as it is), so a message can never break the work it reports on.
"""

from __future__ import annotations

import string
import types
from typing import Any, Mapping

from .systemtexts import layered, on_windows  # (on_windows: `systemtexts.on_windows`, by this name here too)

JOINER = " - "  # between a message and its follow-ups

# --- the registry ----------------------------------------------------------------------------------------
# code -> the params its producers always supply. Grouped by producer: translate/sequence.py, capture, pipeline.py,
# translate/chat.py and translate/llama_http.py (the ``ollama.*`` codes keep the names they had while Ollama served
# the models), translate/base.py, ocr/charspot.py, health.py.
PARAMS: dict[str, tuple[str, ...]] = {
    # translate/sequence.py: a reply that could not be used, and the notes of the requests (the codes' names are older
    # than the backlog)
    "batch.reply_unusable": (),
    "batch.note_gave_up": ("units",),
    "batch.note_retry_failed": ("bubbles", "error"),
    "batch.note_retry_unusable": ("bubbles",),
    "batch.note_unit_failed": ("unit", "error"),
    "batch.note_incomplete": ("incomplete", "units"),
    "batch.note_unit_incomplete": ("unit",),
    # window capture (CaptureError.message)
    "viewer.gone": (),
    "viewer.no_area": (),
    "viewer.windows_only": (),
    "viewer.api_failed": ("call",),
    "viewer.window_api_failed": ("call", "hwnd"),
    "viewer.empty_rect": (),
    "viewer.error": ("detail",),
    # capture/wayland/desktop.py: the shared window in a Wayland session - not full screen, the sharing's states
    "viewer.wayland_full_screen": (),
    "viewer.wayland_asking": (),
    "viewer.wayland_stopped": (),
    "viewer.wayland_not_shared": (),
    "viewer.wayland_no_portal": (),
    "viewer.wayland_no_window_source": (),
    "viewer.wayland_share_failed": (),
    # capture/wayland/desktop.py: stage 2 - the viewer's window found on the screen shared with it
    "viewer.wayland_asking_both": (),
    "viewer.wayland_asking_screen": (),
    "viewer.wayland_fill_or_share": (),
    "viewer.wayland_not_found": (),
    "viewer.wayland_screen_only": (),
    "viewer.wayland_screen_unseen": (),
    # pipeline: the stages of a page (the progress callback)
    "pipeline.stage_finding": (),
    "pipeline.stage_reading": ("done", "total"),
    "pipeline.stage_translating": ("bubbles", "translator"),
    "pipeline.stage_rendering": (),
    # pipeline: a page's outcome (PageResult.error, pipeline.summary)
    "pipeline.no_translator": (),
    "pipeline.cancelled": (),
    "pipeline.from_cache": ("bubbles", "seconds", "cached", "new", "review", "error"),
    "pipeline.translated": ("bubbles", "seconds", "cached", "new", "review", "error"),
    "pipeline.to_review": ("review",),
    "pipeline.page_error": ("error",),
    "pipeline.no_content": (),
    "pipeline.no_text": (),
    # the translator (TranslationError.message)
    "ollama.unreachable": ("url",),
    "ollama.model_missing": ("model",),
    "ollama.http_error": ("status", "path", "detail"),
    "ollama.timeout": ("seconds",),
    "ollama.connection_failed": ("url",),
    "ollama.bad_json": ("path",),
    "ollama.reported_error": ("path", "detail"),
    "ollama.broke_off": ("path",),
    "ollama.bad_answer": ("chars",),
    "ollama.not_loopback": ("url",),
    "ollama.slow": ("seconds",),
    "ollama.no_answer": ("seconds",),
    "ollama.restarting": (),
    "ollama.not_answering": (),
    "ollama.loaded": ("model", "seconds"),
    "ollama.loading": ("model",),
    "ollama.gpu_unusable": (),
    "translator.failed": ("detail",),
    # the model the target language chooses (translate/models.py, health.check, translate/plamo.py)
    "translator.model_missing": ("model", "name", "language"),
    "translator.other_model": ("model", "name", "language", "used"),
    "plamo.cannot_write": ("language",),
    # OCR (ModelNotInstalled.message)
    "ocr.model_missing": ("path",),
    "ocr.error": ("detail",),
    "ocr.one_reader": (),
    "layout.classical": (),
    # health checks (health.check)
    "health.ollama_not_installed": (),
    "health.ollama_no_answer": (),
    "health.engine_library_missing": ("library",),  # (a library file's name, "libgomp.so.1": Linux, the BSDs)
    "health.ocr_missing": ("path",),
    # a rename refused (RenameRefused.message)
    "rename.unreadable": ("path", "folder"),
    "rename.busy": ("path",),
    "rename.in_way": ("path", "folder"),
    "rename.no_name": (),
    "rename.same_name": ("book",),
    # the saved files protected at rest for this Windows user (protect.py at the start, names.set_aside)
    "store.protected": ("files",),
    "store.not_protected": ("files",),
    "store.not_here": ("files",),
    "store.set_aside": ("path",),
}

# code -> its English text; the fallback for a window without a template of its own for the code
TEMPLATES: dict[str, str] = {
    "batch.reply_unusable": "the model's reply could not be used",
    "batch.note_gave_up": ("{units} page unit(s) gave up after repeated failures; they are translated when their page "
                           "is read"),
    "batch.note_retry_failed": "request for {bubbles:line|lines} failed ({error}); retrying in two halves",
    "batch.note_retry_unusable": "request for {bubbles:line|lines} came back unusable; retrying in two halves",
    "batch.note_unit_failed": "page unit {unit}: {error}; it is translated when its page is read",
    "batch.note_incomplete": "{incomplete} of {units} page unit(s) came back incomplete; asking again for those",
    "batch.note_unit_incomplete": ("page unit {unit}: incomplete translation; what is missing is translated when its "
                                   "page is read"),
    "viewer.gone": "TASlation cannot see the viewer's window. Check it is open and not minimised.",
    "viewer.no_area": "TASlation cannot see the viewer's window. Check it is open and not minimised.",
    "viewer.windows_only": "window capture is only available on Windows",
    "viewer.api_failed": "TASlation cannot see the viewer's window. Check it is open and not minimised.",
    "viewer.window_api_failed": "TASlation cannot see the viewer's window. Check it is open and not minimised.",
    "viewer.empty_rect": "TASlation cannot see the viewer's window. Check it is open and not minimised.",
    "viewer.error": "{detail}",
    "viewer.wayland_full_screen": ("Let the viewer fill the whole screen: under Wayland TASlation reads it only while "
                                  "it fills the screen."),
    "viewer.wayland_asking": "Choose the viewer's window in the desktop's sharing dialog.",
    "viewer.wayland_stopped": ("The viewer's window is no longer shared. Choose the viewer again in TASlation to "
                              "share it."),
    "viewer.wayland_not_shared": "No window was shared. Choose the viewer again in TASlation to share it.",
    "viewer.wayland_no_portal": "This desktop has no screen-sharing portal, which TASlation needs under Wayland.",
    "viewer.wayland_no_window_source": ("This desktop shares whole screens only, not one window, which TASlation "
                                       "needs under Wayland."),
    "viewer.wayland_share_failed": ("The desktop did not share the window. Choose the viewer again in TASlation to "
                                   "try again."),
    "viewer.wayland_asking_both": ("Choose the viewer's window in the desktop's sharing dialog, and the screen it is on "
                                  "as well unless the viewer is to fill the whole screen."),
    "viewer.wayland_asking_screen": ("Choose the screen the viewer is on in the desktop's sharing dialog: TASlation "
                                    "only looks there for where its window is."),
    "viewer.wayland_fill_or_share": ("Let the viewer fill the whole screen, or choose the viewer again in TASlation to "
                                    "share the screen it is on as well: TASlation then finds its window there."),
    "viewer.wayland_not_found": ("TASlation cannot find the viewer's window on the shared screen. Check that it is on "
                                "that screen and that nothing covers it."),
    "viewer.wayland_screen_only": ("Only a screen was shared, not the viewer's window. Choose the viewer again in "
                                  "TASlation and choose its window in the dialog."),
    "viewer.wayland_screen_unseen": ("TASlation receives no picture of the shared screen, so it cannot find the "
                                    "viewer's window on it. Let the viewer fill the whole screen: TASlation then "
                                    "reads it without the screen."),
    "pipeline.stage_finding": "Finding bubbles...",
    "pipeline.stage_reading": "Reading text {done}/{total}...",
    "pipeline.stage_translating": "Translating {bubbles} bubble(s) with {translator}...",
    "pipeline.stage_rendering": "Rendering...",
    "pipeline.no_translator": "no translator configured",
    "pipeline.cancelled": "cancelled",
    "pipeline.from_cache": "{bubbles} line(s) shown from earlier translations.",
    "pipeline.translated": "{bubbles} line(s) translated in {seconds:.0f} s.",
    "pipeline.to_review": "{review} worth a look: Review > Check translations (page)...",
    "pipeline.page_error": "{error}",
    "pipeline.no_content": ("No page found in the viewer. Check the book is open, or use File > Set the reading area "
                            "by hand..."),
    "pipeline.no_text": "No text on this page.",
    "ollama.unreachable": ("TASlation could not reach the translation program. Press Translate in a moment; it "
                           "starts it by itself."),
    "ollama.model_missing": "The translation model {model} is not installed. Run install.cmd again to install it.",
    "ollama.http_error": "The translation program refused ({status}). Press Translate to try again; if it repeats, restart your PC.",
    "ollama.timeout": "The translation took too long. Press Translate to try again.",
    "ollama.connection_failed": "The translation program stopped answering. Press Translate to try again.",
    "ollama.bad_json": "The translation program gave an answer TASlation could not use. Press Translate to try again.",
    "ollama.reported_error": "The translation program gave an answer TASlation could not use. Press Translate to try again.",
    "ollama.broke_off": "The translation program gave an answer TASlation could not use. Press Translate to try again.",
    "ollama.bad_answer": "The translation program gave an answer TASlation could not use. Press Translate to try again.",
    "ollama.not_loopback": ("The translation program's address must be a loopback http address (this computer), got "
                            "{url!r}"),
    "ollama.slow": "The translation program is slow to answer (it may still be loading). Stop cancels this page.",
    "ollama.no_answer": "The translation program did not answer for {seconds:.0f} s, so TASlation asks it again.",
    "ollama.restarting": "The translation program still does not answer, so TASlation starts it again...",
    "ollama.not_answering": ("The translation program on this computer does not answer. Restart it (or restart "
                             "TASlation), then press Translate."),
    "ollama.loaded": "Translator ready.",
    "ollama.loading": "Getting the translator ready...",
    "ollama.gpu_unusable": ("The translation runs on the processor, because the translation program could not use "
                            "the graphics card (its driver may be too old). Translating is slower."),
    "translator.failed": "{detail}",
    "translator.model_missing": ("The translation model for this language, {name}, is not installed. Run install.cmd "
                                 "again to install it."),
    "translator.other_model": ("The translation model for this language, {name}, is not installed; translating with "
                               "{used} for now. Run install.cmd again to install {name}."),
    "plamo.cannot_write": ("The model chosen in the settings cannot translate into this language. Remove translator_model "
                           "from the settings file, and TASlation chooses the right model by itself."),
    "ocr.model_missing": ("The part that reads Japanese is missing. Double-click install.cmd in the TASlation folder. "
                          "Pages already translated still show."),
    "ocr.error": "{detail}",
    "ocr.one_reader": "The Japanese reader is running in its basic form. Double-click install.cmd to read better.",
    "layout.classical": "Lettering on the drawing is looked for in the basic way. Double-click install.cmd to find more of it.",
    "health.ollama_not_installed": ("The translation program is not installed. Double-click install.cmd in the "
                                    "TASlation folder."),
    "health.ollama_no_answer": ("The translation program did not start. Restart your PC, then open TASlation again. "
                                "Pages already translated can still be read."),
    "health.engine_library_missing": ("The translation program cannot start: the system library {library} is "
                                      "missing. Install it with your system's package manager, then open TASlation "
                                      "again. Pages already translated can still be read."),
    "health.ocr_missing": ("The part that reads Japanese is missing. Double-click install.cmd in the TASlation folder. "
                           "Pages already translated still show."),
    "rename.unreadable": "{path} cannot be read. Move it out of {folder}, then try again.",
    "rename.busy": "{path} cannot be opened now. Close the program that holds it, then try again.",
    "rename.in_way": "{path} is in the way. Move it out of {folder}, then try again.",
    "rename.no_name": "That name names no book; give the book its own name.",
    "rename.same_name": "The book is called {book} already.",
    "store.protected": ("Protected {files:saved file|saved files}: from now on only this Windows user can open them, on "
                        "this computer."),
    "store.not_protected": ("{files:saved file|saved files} could not be protected yet: another program holds them. "
                            "TASlation tries again at the next start."),
    "store.not_here": ("{files:saved file|saved files} cannot be opened by this Windows user on this computer: saved by "
                       "another Windows user or on another computer, or damaged. TASlation never writes over them: such "
                       "a book starts afresh, and its file is kept beside it under a new name. To bring a book's "
                       "translations here, export them where they were saved (File > Translation bookshelf... > "
                       "Export translations...) and import that file here (Import...)."),
    "store.set_aside": ("A saved file of this book cannot be opened by this Windows user on this computer: saved by "
                        "another Windows user or on another computer, or damaged. It is kept as {path}, and the book "
                        "starts afresh here. To bring its translations here, export them where they were saved (File > "
                        "Translation bookshelf... > Export translations...) and import that file here (Import...)."),
}

# code -> its English text on Linux and macOS, for the codes whose Windows text names install.cmd: there TASlation is
# installed again with install.sh, run in a terminal in its folder (`taslation.systemtexts`). The same placeholders as
# Windows' template; `english_templates` and the language modules of `taslation.message_texts` (their own
# ``TEMPLATES_ELSEWHERE``) put them in place of Windows' where another system runs.
TEMPLATES_ELSEWHERE: dict[str, str] = {
    "ollama.model_missing": ("The translation model {model} is not installed. To install it, open a terminal in the "
                             "TASlation folder and run ./install.sh again."),
    "translator.model_missing": ("The translation model for this language, {name}, is not installed. To install it, "
                                 "open a terminal in the TASlation folder and run ./install.sh again."),
    "translator.other_model": ("The translation model for this language, {name}, is not installed; translating with "
                               "{used} for now. To install {name}, open a terminal in the TASlation folder and run "
                               "./install.sh again."),
    "ocr.model_missing": ("The part that reads Japanese is missing. Open a terminal in the TASlation folder and run "
                          "./install.sh. Pages already translated still show."),
    "ocr.one_reader": ("The Japanese reader is running in its basic form. To read better, open a terminal in the "
                       "TASlation folder and run ./install.sh."),
    "layout.classical": ("Lettering on the drawing is looked for in the basic way. To find more of it, open a terminal "
                         "in the TASlation folder and run ./install.sh."),
    "health.ollama_not_installed": ("The translation program is not installed. Open a terminal in the TASlation folder "
                                    "and run ./install.sh."),
    "health.ocr_missing": ("The part that reads Japanese is missing. Open a terminal in the TASlation folder and run "
                           "./install.sh. Pages already translated still show."),
}

# code -> its English text on Linux and macOS, for the codes whose Windows text names a part of Windows rather than a
# file: "your PC" (your computer) and a Windows user (a user, whose keyring keeps the key of the saved files:
# `taslation.protect`). `TEMPLATES_MAC_WORDS`: macOS's own ("your Mac"). The language modules of
# `taslation.message_texts` have both (`TEMPLATES_WORDS`, `TEMPLATES_MAC_WORDS`; `taslation.systemtexts`).
TEMPLATES_WORDS: dict[str, str] = {
    "ollama.http_error": ("The translation program refused ({status}). Press Translate to try again; if it repeats, "
                          "restart your computer."),
    "health.ollama_no_answer": ("The translation program did not start. Restart your computer, then open TASlation "
                                "again. Pages already translated can still be read."),
    "store.protected": ("Protected {files:saved file|saved files}: from now on only this user can open them, on this "
                        "computer."),
    "store.not_here": ("{files:saved file|saved files} cannot be opened by this user on this computer: saved by "
                       "another user or on another computer, or damaged. TASlation never writes over them: such a book "
                       "starts afresh, and its file is kept beside it under a new name. To bring a book's translations "
                       "here, export them where they were saved (File > Translation bookshelf... > Export "
                       "translations...) and import that file here (Import...)."),
    "store.set_aside": ("A saved file of this book cannot be opened by this user on this computer: saved by another "
                        "user or on another computer, or damaged. It is kept as {path}, and the book starts afresh "
                        "here. To bring its translations here, export them where they were saved (File > Translation "
                        "bookshelf... > Export translations...) and import that file here (Import...)."),
}
TEMPLATES_MAC_WORDS: dict[str, str] = {
    "ollama.http_error": ("The translation program refused ({status}). Press Translate to try again; if it repeats, "
                          "restart your Mac."),
    "health.ollama_no_answer": ("The translation program did not start. Restart your Mac, then open TASlation again. "
                                "Pages already translated can still be read."),
}

# code -> its English text in an installed package (TRIAL, `taslation.packaged.packaged`; Windows alone), for the codes
# whose Windows text sends the reader to install.cmd, which a package does not have: the models it lacks come from its
# setup window at the start (`taslation.package_setup`; it offers the translation model the setting names too), the
# one the target language chose from File > Download model as well (the setup banner's button), a part of the
# program from Windows' repair or a new install of the package. Each language's module of `taslation.message_texts`
# has them too (``TEMPLATES_PACKAGED``; `taslation.systemtexts.layered`).
TEMPLATES_PACKAGED: dict[str, str] = {
    "ollama.model_missing": ("The translation model {model} is not installed. Close TASlation and start it again: it "
                             "then offers to download it."),
    "translator.model_missing": ("The translation model for this language, {name}, is not installed. File > Download "
                                 "model installs it."),
    "translator.other_model": ("The translation model for this language, {name}, is not installed; translating with "
                               "{used} for now. File > Download model installs {name}."),
    "ocr.model_missing": ("The part that reads Japanese is missing. Close TASlation and start it again: it then offers "
                          "to download it. Pages already translated still show."),
    "ocr.one_reader": ("The Japanese reader is running in its basic form. Close TASlation and start it again: it then "
                       "offers to download what is missing."),
    "layout.classical": "Lettering on the drawing is looked for in the basic way.",
    "health.ollama_not_installed": ("The translation program is missing from TASlation's files. Repair or reinstall "
                                    "TASlation in Settings > Apps."),
    "health.ocr_missing": ("The part that reads Japanese is missing. Close TASlation and start it again: it then offers "
                           "to download it. Pages already translated still show."),
}

# code -> (param, follow-up code): the follow-up's sentence comes after the message when the param is set
FOLLOW_UPS: dict[str, tuple[tuple[str, str], ...]] = {
    "pipeline.from_cache": (("review", "pipeline.to_review"), ("error", "pipeline.page_error")),
    "pipeline.translated": (("review", "pipeline.to_review"), ("error", "pipeline.page_error")),
}

class _Formatter(string.Formatter):
    """str.format that never raises: a missing field shows as it is, a param of the wrong type for its format
    spec as plain text; ``{n:one|many}`` gives the number and the word; a nested Message is rendered with the
    same catalog."""

    def __init__(self, catalog: Mapping[str, str] | None):
        super().__init__()
        self.catalog = catalog

    def get_value(self, key: Any, args: Any, kwargs: Mapping[str, Any]) -> Any:
        if isinstance(key, str) and key in kwargs:
            return kwargs[key]
        return _Missing(key)

    def convert_field(self, value: Any, conversion: str | None) -> Any:
        if isinstance(value, _Missing):
            return value
        if isinstance(value, Message):
            value = render(value, self.catalog)
        try:
            return super().convert_field(value, conversion)
        except ValueError:
            return value

    def format_field(self, value: Any, format_spec: str) -> str:
        if isinstance(value, _Missing):
            return "{" + str(value.key) + (":" + format_spec if format_spec else "") + "}"
        if "|" in format_spec:
            one, _, many = format_spec.partition("|")
            return f"{value} {one if value == 1 else many}"
        try:
            return format(value, format_spec)
        except (TypeError, ValueError):
            return str(value)


class _Missing:
    def __init__(self, key: Any):
        self.key = key


def _format(template: str, params: Mapping[str, Any], catalog: Mapping[str, str] | None) -> str:
    try:
        return _Formatter(catalog).vformat(template, (), params)
    except (ValueError, IndexError, KeyError, AttributeError, TypeError):  # a malformed template
        return template


def english_templates(system: str | None = None) -> dict[str, str]:
    """{code: English template} on *system* (`osys.family`'s name; the one that runs when None): `TEMPLATES` on
    Windows, with `TEMPLATES_ELSEWHERE` and `TEMPLATES_WORDS` in place of Windows' texts on every other system and
    `TEMPLATES_MAC_WORDS` over them on macOS (`systemtexts.layered`); `TEMPLATES_PACKAGED` over Windows' in an
    installed package. A new dict on every call; as a catalog for `render` it gives one system's English on any system
    (what the tests compare)."""
    return dict(layered(TEMPLATES, TEMPLATES_ELSEWHERE, TEMPLATES_WORDS, TEMPLATES_MAC_WORDS, system,
                        TEMPLATES_PACKAGED))


def _english(code: str) -> str | None:
    """*code*'s English template on the system that runs (`english_templates`, without the copy; the package's marker
    looked at only for a code of `TEMPLATES_PACKAGED`)."""
    return layered(TEMPLATES, TEMPLATES_ELSEWHERE, TEMPLATES_WORDS, TEMPLATES_MAC_WORDS, None,
                   TEMPLATES_PACKAGED if code in TEMPLATES_PACKAGED else None).get(code)


def _own_text(code: str, params: Mapping[str, Any], catalog: Mapping[str, str] | None) -> str:
    """The message's own sentence (without follow-ups): the catalog's template, else the English one of the system
    that runs (`english_templates`)."""
    template = (catalog or {}).get(code) or _english(code)
    if template is None:  # an unknown code: say what there is
        shown = ", ".join(f"{k}={v}" for k, v in params.items())
        return code + (f" ({shown})" if shown else "")
    return _format(template, params, catalog)


def render(message: "Message | str", catalog: Mapping[str, str] | None = None) -> str:
    """*message* in a catalog of templates (code -> template with the same placeholders), the English template
    for every code the catalog lacks, with its follow-ups joined by `JOINER`; a plain string as it is."""
    if not isinstance(message, Message):
        return str(message)
    return JOINER.join(_own_text(s.code, s.params, catalog) for s in message.sentences())


class Message(str):
    """A status line, a reason or an error: a stable dotted *code* and its *params*; as a string, its English
    text (`render` with no catalog). Immutable; equal to a string with the same text."""

    code: str
    params: Mapping[str, Any]

    def __new__(cls, code: str, params: Mapping[str, Any] | None = None, /, **kwargs: Any) -> "Message":
        merged = dict(params or {})
        merged.update(kwargs)
        frozen = types.MappingProxyType(merged)
        text = JOINER.join(_own_text(c, p, None) for c, p in _sentences(code, frozen))
        self = super().__new__(cls, text)
        object.__setattr__(self, "code", code)
        object.__setattr__(self, "params", frozen)
        return self

    def __setattr__(self, name: str, value: Any) -> None:
        raise AttributeError("a Message cannot be changed")

    def __delattr__(self, name: str) -> None:
        raise AttributeError("a Message cannot be changed")

    def __reduce__(self) -> tuple[Any, ...]:
        return (Message, (self.code, dict(self.params)))

    def __repr__(self) -> str:
        return f"Message({self.code!r}, {dict(self.params)!r})"

    def sentences(self) -> list["Message"]:
        """The message, then the follow-ups whose params are set (`FOLLOW_UPS`): each to be rendered with its own
        code's template and joined with `JOINER`."""
        out: list[Message] = [self]
        for code, params in _sentences(self.code, self.params)[1:]:
            out.append(Message(code, params))
        return out


def _sentences(code: str, params: Mapping[str, Any]) -> list[tuple[str, Mapping[str, Any]]]:
    out: list[tuple[str, Mapping[str, Any]]] = [(code, params)]
    for param, follow in FOLLOW_UPS.get(code, ()):
        if params.get(param):
            out.append((follow, {k: params[k] for k in PARAMS.get(follow, ()) if k in params}))
    return out


def as_message(value: Any, code: str) -> Message:
    """*value* when it is a Message already; otherwise a Message of *code* (a ``{detail}`` code) carrying its text,
    so ``str()`` of the result is the text it was given."""
    if isinstance(value, Message):
        return value
    return Message(code, detail="" if value is None else str(value))


def message_of(error: BaseException | str | None, code: str = "translator.failed") -> Message:
    """The Message an exception carries (its ``.message``), a Message as it is, or one of *code* made of the
    text."""
    if isinstance(error, Message):
        return error
    if error is None:
        return Message(code, detail="")
    carried = getattr(error, "message", None)
    if isinstance(carried, Message):
        return carried
    return as_message(str(error), code)


class Cancelled(Exception):
    """The work was cancelled (its ``cancel`` event was set): raised by the pipeline between stages and by a
    translator in the middle of a request. Nothing it was doing reached the cache. Not a TranslationError, so a
    handler of failed requests never takes it for one."""

    def __init__(self, message: Message | str | None = None):
        self.message = message if isinstance(message, Message) else Message("pipeline.cancelled")
        super().__init__(self.message)


def check_cancel(cancel: Any) -> None:
    """Raise `Cancelled` once *cancel* (a ``threading.Event``, or anything with its ``is_set``; None: never) is set.
    Here, beside `Cancelled`, so that what the pipeline calls - the layout model's pass over the page units
    (`detect.layout.LayoutModel.boxes`), the classical detectors - stops where the pipeline does, without importing
    the pipeline (`pipeline.check_cancel` is this one)."""
    if cancel is not None and cancel.is_set():
        raise Cancelled()
