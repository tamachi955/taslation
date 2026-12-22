"""A stand-in for the OCR helper process (`taslation.ocr.ggml.helper`) that computes nothing and goes wrong as it is
told (its argument), for tests/test_ggml_helper.py."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from taslation.ocr.ggml import wire  # noqa: E402


def main(how: str) -> None:
    source, sink = os.fdopen(os.dup(0), "rb", 0), os.fdopen(os.dup(1), "wb", 0)
    if sys.platform == "win32":
        import msvcrt

        msvcrt.setmode(source.fileno(), os.O_BINARY)
        msvcrt.setmode(sink.fileno(), os.O_BINARY)
    print("x" * 5000, file=sys.stderr)
    for i in range(1000):
        print("line", i, file=sys.stderr)
    sys.stderr.flush()
    if how == "no-start":
        os._exit(3)
    if how == "silent":
        time.sleep(60)
    wire.write(sink, 0, "device", {"name": "A stand-in", "integrated": False, "total_mib": 6144})
    while True:
        try:
            number, kind, values, arrays = wire.read(source)
        except wire.Closed:
            os._exit(0)
        if kind == "read" and how == "dies":
            os._exit(1)
        if kind == "read" and how == "hangs":
            time.sleep(60)
        if kind == "read" and how == "garbage":
            sink.write(b"not a frame at all, and long enough to be read as one")
            time.sleep(60)
        if kind == "read" and how == "other":
            number += 7
        if kind == "read" and how == "error":
            wire.write(sink, number, "error", {"error": "OSError: the device is lost"})
            os._exit(1)
        if kind == "read" and how == "environment":
            text = os.environ.get("GGML_VK_DISABLE_F16", "").encode()
            arrays = [np.frombuffer(text, np.uint8)]
        wire.write(sink, number, "done", {"weights_mib": 1.0, "graphs_mib": 0.0}, arrays)


main(sys.argv[1])
