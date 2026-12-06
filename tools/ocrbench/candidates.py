"""The candidate readers (DEVELOPER TOOL, NOT PART OF THE APPLICATION): other published OCR models, registered by the
modules that rebuild them. Each loads its weights from ``<candidates>/<folder>/`` and fails with a plain message
when they are not there.

``TASLATION_OCR_EXTRA`` (``ocr_knockout.py --extra``) names a folder of more such modules (``cand_*.py``, importing
this package as ``ocrbench``, as the tool imports it) kept outside the repository: a rebuild whose upstream code
carries a licence the repository cannot take is kept there."""

from __future__ import annotations

import importlib
import importlib.util
import os
import sys
from pathlib import Path

# the modules that register candidates; one that cannot be imported (a library missing) leaves its readers out
MODULES = ("cand_charspot", "cand_nar", "cand_ved", "cand_tiny", "cand_hayai", "cand_baberu", "cand_paddlevl")

for _name in MODULES:
    try:
        importlib.import_module(f"{__package__}.{_name}")
    except ModuleNotFoundError as e:
        if e.name != f"{__package__}.{_name}":
            raise

if os.environ.get("TASLATION_OCR_EXTRA"):
    for _path in sorted(Path(os.environ["TASLATION_OCR_EXTRA"]).glob("cand_*.py")):
        _full = f"{__package__}.extra_{_path.stem}"
        _spec = importlib.util.spec_from_file_location(_full, _path)
        _module = importlib.util.module_from_spec(_spec)
        sys.modules[_full] = _module
        _spec.loader.exec_module(_module)
