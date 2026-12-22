"""The ggml networks in a process of their own for tests/test_ggml_networks.py, on ggml's processor backend: torch's
OpenMP and ggml's cannot share a process, and the helper has no torch either."""
from __future__ import annotations

import sys
from pathlib import Path


def answer(pipe, engine: str) -> None:
    """Networks asked for over *pipe* - (network, model folder, options, method, arguments) - and what they gave, or
    the exception; None ends it."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from taslation.ocr.ggml import charspot, cpt, lama, layout, lib, nar

    library = lib.Library(engine, lib.CPU)
    library.open()
    made: dict = {}
    while (asked := pipe.recv()) is not None:
        name, folder, options, method, arguments = asked
        try:
            key = (name, folder, repr(options))
            if key not in made:
                network = {"nar": nar.Nar, "charspot": charspot.Charspot, "cpt": cpt.Cpt,
                           "layout": layout.Layout, "lama": lama.Lama}[name]
                made[key] = network(library, Path(folder), **options)
            pipe.send((getattr(made[key], method)(*arguments), "torch" in sys.modules))
        except Exception as e:  # noqa: BLE001 - the test says it
            pipe.send((repr(e), "torch" in sys.modules))
