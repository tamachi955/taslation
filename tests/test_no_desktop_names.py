"""The owner's condition for the window's part on Linux: no branch per desktop. TASlation tells exactly two things
apart there - the kind of session (X11 or Wayland: `osys.display_session`, `cli.window_part_preflight`) and, in a
Wayland session, whether the compositor offers the layer shell's global (`capture.wayland`) - and never which desktop
or compositor runs. So that no such branch can come in unseen, the product's code does not even name one.

The rule, as this test checks it:

* The product's code is every Python file under ``taslation/`` and the two scripts a person runs, ``TASlation.sh``
  and ``install.sh`` - code, strings, comments and docstrings alike. The documents (``docs/``, the READMEs), the
  tests, ``tools/`` (the Wayland probe starts each compositor by name) and the workflows may name them.
* The variables that name the desktop (`DESKTOP_VARIABLES`: ``XDG_CURRENT_DESKTOP``, ``XDG_SESSION_DESKTOP``,
  ``DESKTOP_SESSION`` and the like a compositor sets for its own clients) appear nowhere in it: not read, not named.
* No desktop's and no compositor's name (`NAMES`, in the spellings listed - case matters, so that an ordinary word
  such as "mate" or a gloss is not taken for one) appears as a word of its own in it ("-" and "." part words; "_"
  does not, so a protocol's identifier such as ``zwlr_layer_shell_v1`` is one word).
* Exactly the phrases of `ALLOWED` are let through, each in its own file: the name of another program the product
  names to the person or starts, which carries a desktop's name in its own ("GNOME Keyring", a keyring the person may
  have to start; "gnome-terminal", one of the terminals the update is run in), and one English gloss of the sound-word
  table. A new one is added here on purpose, never by a pattern."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ("TASlation.sh", "install.sh")

NAMES = (
    "GNOME", "Gnome", "gnome", "KDE", "kde", "Plasma", "plasmashell", "KWin", "Kwin", "kwin", "kwin_wayland",
    "Mutter", "mutter", "Sway", "sway", "swaymsg", "wlroots", "Weston", "weston", "Hyprland", "hyprland", "COSMIC",
    "Xfce", "XFCE", "xfce", "xfwm", "xfwm4", "Cinnamon", "MATE", "LXQt", "LXDE", "Budgie", "Wayfire", "wayfire",
    "labwc", "niri", "Openbox", "openbox", "Metacity", "metacity", "Compiz", "compiz", "Deepin", "deepin",
)
DESKTOP_VARIABLES = ("XDG_CURRENT_DESKTOP", "XDG_SESSION_DESKTOP", "DESKTOP_SESSION", "KDE_FULL_SESSION",
                     "GNOME_DESKTOP_SESSION_ID", "SWAYSOCK", "HYPRLAND_INSTANCE_SIGNATURE")
# (the file, relative to the repository; "*": any file) -> the phrases let through there (see the module)
ALLOWED: dict[str, tuple[str, ...]] = {
    "*": ("GNOME Keyring",),
    "taslation/ui/updates.py": ('"gnome-terminal"',),
    "taslation/soundwords.py": ("Sway | swaying",),
}

_NAME = re.compile(r"(?<![\w])(?:" + "|".join(re.escape(n) for n in sorted(NAMES, key=len, reverse=True))
                   + r")(?![\w])")
_VARIABLE = re.compile("|".join(DESKTOP_VARIABLES))


def product_files() -> list[Path]:
    return sorted((ROOT / "taslation").rglob("*.py")) + [ROOT / name for name in SCRIPTS]


def offences(path: Path) -> list[str]:
    """The lines of *path* that break the rule (see the module), as "file:line: text"."""
    relative = path.relative_to(ROOT).as_posix()
    allowed = ALLOWED["*"] + ALLOWED.get(relative, ())
    found = []
    for number, line in enumerate(path.read_text("utf-8").splitlines(), 1):
        if _VARIABLE.search(line):
            found.append(f"{relative}:{number}: {line.strip()}")
            continue
        for phrase in allowed:
            line = line.replace(phrase, " ")
        if _NAME.search(line):
            found.append(f"{relative}:{number}: {line.strip()}")
    return found


def test_the_products_code_names_no_desktop_and_reads_no_desktop_variable():
    files = product_files()
    assert len(files) > 100 and all(path.exists() for path in files)
    found = [line for path in files for line in offences(path)]
    assert not found, "\n".join(found)


def test_the_rule_catches_what_it_is_for(tmp_path, monkeypatch):
    monkeypatch.setattr(sys.modules[__name__], "ROOT", tmp_path)
    (tmp_path / "taslation").mkdir()
    lines = {
        'if os.environ.get("XDG_CURRENT_DESKTOP") == "x":': True,  # (read)
        "# DESKTOP_SESSION tells it": True,  # (named, in a comment)
        'compositor = "kwin_wayland"': True,
        "# as Mutter does": True,
        "run(['swaymsg', 'reload'])": True,
        "on gnome-shell the layer is X11's": True,  # ("-" parts words)
        "zwlr_layer_shell_v1 offered": False,  # (a protocol's identifier: one word)
        "the wlr-layer-shell protocol": False,  # ("wlr" alone is no compositor)
        "a desktop keyring (GNOME Keyring) running": False,  # (allowed everywhere)
        "check mate": False,  # (an ordinary word: case matters)
    }
    for text, wrong in lines.items():
        path = tmp_path / "taslation" / "probe.py"
        path.write_text(text + "\n", "utf-8")
        assert bool(offences(path)) is wrong, text
