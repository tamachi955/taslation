"""The window part's seam (`taslation.capture`): what is outside the package reaches the system's services through its
names alone - `desktop`, `stream`, `layer`, `keys` and the functions it exports - and never imports one of the
system's modules itself, so that another system brings its own behind the same names (stage 2 of the port,
docs/DEVELOPMENT.md "Other operating systems: where the port stands")."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

import taslation
from taslation import capture

PACKAGE = Path(taslation.__file__).resolve().parent
SYSTEM_MODULES = ("windows", "wgc", "seethrough", "turnkeys")


def _imports_of_system_modules(path: Path) -> list[str]:
    """Each import in *path* of one of the system's modules of the capture package (`SYSTEM_MODULES`), as written:
    ``from ..capture.windows import x``, ``from ..capture import seethrough``, ``import taslation.capture.wgc``."""
    tree = ast.parse(path.read_text(encoding="utf-8"), str(path))
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            module = node.module or ""
            parts = module.split(".")
            if parts[-2:-1] == ["capture"] and parts[-1] in SYSTEM_MODULES:
                found.append(f"from {'.' * node.level}{module} import ...")
            elif parts[-1:] == ["capture"]:
                found += [f"from {'.' * node.level}{module} import {a.name}" for a in node.names
                          if a.name in SYSTEM_MODULES]
        elif isinstance(node, ast.Import):
            found += [f"import {a.name}" for a in node.names
                      if a.name.split(".")[-2:-1] == ["capture"] and a.name.split(".")[-1] in SYSTEM_MODULES]
    return found


def test_nothing_outside_the_package_imports_a_system_module_of_it():
    outside = [p for p in PACKAGE.rglob("*.py") if (PACKAGE / "capture") not in p.parents]
    assert len(outside) > 100  # (the whole package was looked at)
    found = {str(p.relative_to(PACKAGE)): names for p in outside if (names := _imports_of_system_modules(p))}
    assert found == {}


def test_the_check_finds_each_way_of_writing_such_an_import(tmp_path):
    sample = tmp_path / "sample.py"
    sample.write_text("from ..capture.windows import window_rect\nfrom ..capture import seethrough as window\n"
                      "import taslation.capture.wgc\nfrom ..capture import layer, window_rect\n"
                      "from . import windows\n", encoding="utf-8")
    assert _imports_of_system_modules(sample) == ["from ..capture.windows import ...",
                                                  "from ..capture import seethrough", "import taslation.capture.wgc"]


def test_the_services_are_the_system_s_modules():
    for name in capture.SERVICES:
        module = getattr(capture, name)
        assert module.__name__ == "taslation.capture" + capture.SERVICES[name]
        assert getattr(capture, name) is module  # (one module object, whoever asks)
    from taslation.capture import keys, layer

    assert layer is sys.modules["taslation.capture.seethrough"] and keys is sys.modules["taslation.capture.turnkeys"]
    with pytest.raises(AttributeError):
        capture.no_such_service  # noqa: B018
