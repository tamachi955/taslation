"""What install.sh reads and keeps of a person's answers (EXPERIMENTAL, as the Linux and macOS port), as install.ps1
does on Windows with its own lines (Get-SettingsFile, Get-UpdateCheck, Save-UpdateCheck, Get-TargetLanguage):

* the taslation.toml the answers are in (`settings_file`): this folder's where it has one, else the one in TASlation's
  own folder (``TASLATION_STATE_DIR``, the file's ``state_dir``, ~/.taslation) - the file an update leaves alone;
* whether TASlation may look for a new version when it starts (`update_check`: "off", "daily", or "" while nobody
  has answered), asked once per installation and kept there (`keep_update_check`, through `config.write_settings`:
  the file's notes and other lines stay);
* the language translated into that is offered (`target_language`): taslation.toml's (which decides: not asked),
  else the window's last one (ui.json), else English.

install.sh runs ``python -m taslation.install_answers COMMAND ROOT`` with the program files' Python. Nothing here
reaches the network or starts a program."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from .config import CONFIG_FILENAME, ConfigError, write_settings

UPDATE_CHECK_VALUES = ("off", "daily")


def _table(path: Path) -> dict:
    import tomllib

    try:
        with open(path, "rb") as f:
            data = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError):
        return {}
    if isinstance(data.get("taslation"), dict):
        data = data["taslation"]
    return data


def state_dir(root: Path) -> Path:
    """TASlation's own folder as install.ps1's Get-StateDir finds it: the variable, else this folder's taslation.toml's
    ``state_dir``, else ~/.taslation."""
    for name in ("TASLATION_STATE_DIR", "SELFTRANS_STATE_DIR"):
        if os.environ.get(name):
            return Path(os.environ[name]).expanduser()
    here = Path(root) / CONFIG_FILENAME
    configured = _table(here).get("state_dir") if here.is_file() else None
    if isinstance(configured, str) and configured:
        return Path(configured).expanduser()
    return Path.home() / ".taslation"


def settings_file(root: Path) -> Path:
    """This folder's taslation.toml where there is one, else the state folder's (made when an answer is kept)."""
    here = Path(root) / CONFIG_FILENAME
    return here if here.is_file() else state_dir(root) / CONFIG_FILENAME


def update_check(root: Path) -> str:
    """update_check as the settings file sets it, "" while nobody has answered."""
    path = settings_file(root)
    value = _table(path).get("update_check") if path.is_file() else None
    return value if value in UPDATE_CHECK_VALUES else ""


def keep_update_check(root: Path, value: str) -> Path:
    """*value* kept as update_check in the settings file; the file. ConfigError where it cannot be kept."""
    if value not in UPDATE_CHECK_VALUES:
        raise ConfigError(f"update_check must be one of {', '.join(UPDATE_CHECK_VALUES)}")
    return write_settings(settings_file(root), {"update_check": value}, example=Path(root) / "taslation.toml.example")


def target_language(root: Path) -> tuple[str, str]:
    """The language offered to translate into, and where it comes from: "taslation.toml" (it decides), "the window"
    (its last one) or "built-in" (English)."""
    here = settings_file(root)
    configured = _table(here).get("target_language") if here.is_file() else None
    if isinstance(configured, str) and configured.strip():
        return configured.strip(), "taslation.toml"
    try:
        saved = json.loads((state_dir(root) / "ui.json").read_text("utf-8")).get("translation", {}).get("language")
    except (OSError, ValueError, AttributeError):
        saved = None
    if isinstance(saved, str) and saved.strip():
        return saved.strip(), "the window"
    return "English", "built-in"


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) < 2 or args[0] not in ("update-check", "keep-update-check", "language", "settings-file"):
        print("usage: python -m taslation.install_answers update-check|keep-update-check VALUE|language|settings-file"
              " ROOT", file=sys.stderr)
        return 2
    command, root = args[0], Path(args[-1])
    if command == "update-check":
        print(update_check(root))
    elif command == "settings-file":
        print(settings_file(root))
    elif command == "language":
        name, source = target_language(root)
        print(f"{name}\t{source}")
    else:
        if len(args) != 3:
            return 2
        try:
            print(keep_update_check(root, args[1]))
        except (ConfigError, OSError) as e:
            print(str(e), file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
