"""The English README, manual, installation and legal texts beside their Japanese originals, and the README in every
other language of the window (docs/DEVELOPMENT.md, "The README and the manual")."""
import codecs
import re
from collections import Counter
from pathlib import Path

import pytest

from taslation.i18n import UI_LANGUAGES

ROOT = Path(__file__).resolve().parent.parent
PAIRS = (("README.md", "README.ja.md"), ("docs/MANUAL.md", "docs/MANUAL.ja.md"),
         ("docs/INSTALL.md", "docs/INSTALL.ja.md"), ("docs/LEGAL.md", "docs/LEGAL.ja.md"))
# the README in each language of the window but English and Japanese, translated from README.ja.md: in docs/readme
TRANSLATED = tuple(code for code in UI_LANGUAGES if code not in ("en", "ja"))
MACHINE = "Machine-translated; no native review."
CREDIT = "Built with PLaMo"  # the credit PLaMo's licence asks for (translator_install.CREDIT)
LINK = re.compile(r"\[([^\]]*)\]\(([^)\s]+)\)")
INLINE_CODE = re.compile(r"`([^`]+)`")
ROW_SEPARATOR = " · "


def _readme(code: str) -> Path:
    """The README in the window's language *code*: English and Japanese at the top, where GitHub shows them."""
    return ROOT / {"en": "README.md", "ja": "README.ja.md"}.get(code, f"docs/readme/README.{code}.md")


def _prose(path: Path) -> list[str]:
    """The lines outside the code blocks."""
    lines, fence = [], False
    for line in path.read_text("utf-8").splitlines():
        if line.startswith("```"):
            fence = not fence
        elif not fence:
            lines.append(line)
    return lines


def _levels(path: Path) -> list[int]:
    """The heading levels in order, outside the code blocks."""
    return [len(m.group(1)) for line in _prose(path) if (m := re.match(r"(#{1,6}) ", line))]


def _target(path: Path, target: str) -> str:
    """A link's target: an address as it is, a file of the repository by its path from the top (its anchor dropped)."""
    if re.match(r"[a-z]+:", target):
        return target
    return (path.parent / target.split("#")[0]).resolve().relative_to(ROOT).as_posix()


def _links(path: Path) -> list[tuple[str, str]]:
    """The (text, target) of every link outside the code blocks, in order."""
    return [(m.group(1), _target(path, m.group(2))) for line in _prose(path) for m in LINK.finditer(line)]


def _table_rows(path: Path) -> list[int]:
    """The number of cells of every table row, in order."""
    return [line.strip().strip("|").count("|") + 1 for line in _prose(path) if line.startswith("|")]


def _language_row(path: Path) -> list[tuple[str, str]]:
    """The links of the row of languages near the top: every README's own name and file."""
    for line in path.read_text("utf-8").splitlines()[:8]:
        parts = line.split(ROW_SEPARATOR)
        if len(parts) > 2 and all(LINK.fullmatch(part) for part in parts):
            return [(LINK.fullmatch(part).group(1), _target(path, LINK.fullmatch(part).group(2))) for part in parts]
    return []


@pytest.mark.parametrize("english, japanese", PAIRS)
def test_each_english_text_stands_beside_its_japanese_original(english, japanese):
    en, ja = ROOT / english, ROOT / japanese
    en_head = en.read_text("utf-8").splitlines()[:6]
    ja_head = ja.read_text("utf-8").splitlines()[:4]
    assert f"日本語: [{ja.name}]({ja.name})" in en_head
    assert f"English: [{en.name}]({en.name})" in ja_head
    assert any("is the original, and it prevails where the two differ" in line for line in en_head)
    assert _levels(en) == _levels(ja)  # the same headings in the same order


@pytest.mark.parametrize("code", UI_LANGUAGES)
def test_every_readme_lists_the_readme_of_every_language_of_the_window(code):
    # by the names the window's language list shows, in its order: a new language of the window without its README
    # fails here, in every file
    readme = _readme(code)
    assert readme.is_file(), f"no README for the window's language {code}: {readme.relative_to(ROOT).as_posix()}"
    expected = [(name, _readme(each).relative_to(ROOT).as_posix()) for each, name in UI_LANGUAGES.items()]
    assert _language_row(readme) == expected
    raw = readme.read_bytes()
    assert not raw.startswith(codecs.BOM_UTF8)
    for _text, target in _links(readme):  # every link into the repository leads to a file that is there
        assert re.match(r"[a-z]+:", target) or (ROOT / target).is_file(), target


@pytest.mark.parametrize("code", TRANSLATED)
def test_each_translated_readme_has_the_shape_of_the_japanese_original(code):
    # the structure only, not the meaning: a change to README.ja.md goes into every translation in the same commit
    readme, ja, en = _readme(code), ROOT / "README.ja.md", ROOT / "README.md"
    head = readme.read_text("utf-8").splitlines()[:6]
    notice = [line for line in head if MACHINE in line]
    assert notice and "](../../README.ja.md)" in notice[0]  # says that it is a translation and the Japanese prevails
    assert _levels(readme) == _levels(ja)  # the same headings in the same order
    assert _table_rows(readme) == _table_rows(ja)  # the same tables, row for row
    assert sum(line.startswith("```") for line in readme.read_text("utf-8").splitlines()) == sum(
        line.startswith("```") for line in ja.read_text("utf-8").splitlines())  # the same code blocks
    # commands, file names and keys untranslated: the same inline code, as often
    assert Counter(c for line in _prose(readme) for c in INLINE_CODE.findall(line)) == Counter(
        c for line in _prose(ja) for c in INLINE_CODE.findall(line))
    # the same links as the English README (whose manual, installation and legal links are those of the English texts)
    assert {target for _text, target in _links(readme)} == {target for _text, target in _links(en)}
    bare = sorted(line for line in _prose(readme) if re.fullmatch(r"https://\S+", line))
    assert bare == sorted(line for line in _prose(ja) if re.fullmatch(r"https://\S+", line))  # the video, on its own
    assert CREDIT in readme.read_text("utf-8")


def test_the_japanese_readme_links_the_japanese_texts_where_the_english_links_the_english():
    ja = {target for _text, target in _links(ROOT / "README.ja.md")}
    en = {target for _text, target in _links(ROOT / "README.md")}
    assert {re.sub(r"^(docs/[A-Z_]+)\.ja\.md$", r"\1.md", target) for target in ja} == en
