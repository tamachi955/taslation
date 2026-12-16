"""What TASlation's working parts say (`taslation.messages`) in the window's languages other than English.

One module per language (``ja.py``, ``es.py``, ..., ``zh_tw.py`` for "zh-tw", ``ko.py``, ``th.py``), each a ``TEMPLATES`` dict
from every code of `taslation.messages.TEMPLATES` (the follow-ups included) to its template in that language:

* the same placeholders as the English template; a count may carry the language's own ``{n:one|many}`` words
  where the language agrees a noun with two forms, and is phrased so that it needs no agreement where the language
  has none or more than two forms (Japanese, Chinese, Korean, Vietnamese, Indonesian, Turkish, Thai; Russian, Polish);
* the register of the window (Japanese desu/masu, German Sie, French vous, Spanish tú, ...) and the names of the
  window's buttons and menus exactly as that language's window catalog (`taslation.i18n`) has them;
* params, commands (``ollama pull ...``, ``python setup_models.py``), URLs, model names and TASlation as they are.

Each module has a ``TEMPLATES_ELSEWHERE`` dict too: for every code of `taslation.messages.TEMPLATES_ELSEWHERE` (those
whose Windows text names install.cmd), its template on Linux and macOS - install.sh, run in a terminal in TASlation's
folder (`taslation.systemtexts`) -, a whole sentence of its own with the placeholders of Windows' template. And
``TEMPLATES_WORDS`` and ``TEMPLATES_MAC_WORDS``: for the codes of `taslation.messages.TEMPLATES_WORDS` (those whose
Windows text names a part of Windows: the PC, a Windows user), the text of Linux and macOS, and macOS's own where the
Mac has its own word (`taslation.messages.TEMPLATES_MAC_WORDS`). And ``TEMPLATES_PACKAGED``: for the codes of
`taslation.messages.TEMPLATES_PACKAGED`, the text an installed package says in place of Windows' (no install.cmd
comes with it: `taslation.systemtexts`).

``catalog(lang)`` gives the catalog `taslation.messages.render` takes, for a window language code, on the system that
runs (``catalog(lang, system)`` for another one: `taslation.osys.family`'s names).
"""

from __future__ import annotations

import importlib

from ..messages import english_templates
from ..systemtexts import layered

LANGUAGES: tuple[str, ...] = ("ja", "es", "pt", "fr", "de", "it", "nl", "pl", "ru", "tr", "id", "vi", "zh", "zh-tw", "ko", "th")


def _language(lang: str | None) -> str:
    """*lang* as the window names its languages: lower case, a hyphen ("zh_TW" is "zh-tw")."""
    return str(lang or "").strip().lower().replace("_", "-")


def catalog(lang: str | None, system: str | None = None) -> dict[str, str]:
    """{code: template} for every code of `taslation.messages.TEMPLATES`, in the window language *lang* ("ja",
    "zh-tw", ...); English for "en" and for a language that has no module here. On *system* (`osys.family`'s name;
    the one that runs when None): off Windows the codes of ``TEMPLATES_ELSEWHERE`` and ``TEMPLATES_WORDS`` take the
    language's template of Linux and macOS, those of ``TEMPLATES_MAC_WORDS`` macOS's own there
    (`taslation.systemtexts.layered`; `taslation.messages.english_templates` in English). A new dict on every call."""
    english = english_templates(system)
    code = _language(lang)
    if code not in LANGUAGES:
        return english
    module = importlib.import_module(f"{__name__}.{code.replace('-', '_')}")
    texts = layered(module.TEMPLATES, module.TEMPLATES_ELSEWHERE, module.TEMPLATES_WORDS, module.TEMPLATES_MAC_WORDS,
                    system, module.TEMPLATES_PACKAGED)
    return {key: texts.get(key) or text for key, text in english.items()}


__all__ = ["LANGUAGES", "catalog"]
