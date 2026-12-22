"""The helper process: ``python -m taslation.ocr.ggml.helper BACKEND FOLDER``, started by `taslation.ocr.ggml.client`
and by nothing else. It computes the OCR readers' networks with the ggml DLLs of the engine folder FOLDER, so that an
error on which ggml ends its process ends this one and not the window's, and so that a read asks nothing of the
interpreter the window's other threads share.

It reads frames (`wire`) from its standard input and answers each on its standard output, in order:

* at its start, unasked, "device" (*name*, *integrated*, *total_mib*) or "error" - before anything is on the device;
* "load" (*network*, *folder*, *half*): the network's weights put on the device; "done" with what is held there;
* "read" (*network*) with a crop's arrays: "done" with the network's;
* "warm" (*network*, *sizes*): one pass over an empty crop of those sizes, so that the device has compiled what a
  crop of them needs before a page has one; "done";
* "wake" (*stages*): work that keeps the device ready, by the layout model (`gpuwake`); "done".

What fails is answered with "error" (*error*, the exception's type and text) and ends the process: what the device
holds is not known then. The end of its input - the program closed it, or is gone - ends it too.

Three of them run beside each other: `EXACT` (charspot and CPT) and `FAST` (nar), for ggml reads their difference from
the environment as it opens a device - `EXACT` is told not to compute in half floats -, and `PAGE`, as exact, for the
models of a whole page (LaMa, the layout model), so that a pass of theirs of some hundred
milliseconds never holds a crop's read.

No torch is imported, the network guard is in force (`taslation.netguard`), nothing is written to the disk; what ggml
says goes to the standard error, which the program keeps in its debug log, and holds nothing of a page."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

import numpy as np

from . import wire

EXACT, FAST, PAGE = "exact", "fast", "page"
NO_HALF_FLOATS = "GGML_VK_DISABLE_F16"  # ggml-vulkan's: set in the environment of EXACT and PAGE
# ggml-vulkan's, set in every helper's environment: no shader written for each group of operations a graph joins. Such a
# shader is one per shape: charspot's usual ones took 650 compilations and some 30 s of a GTX 1660 Ti's first minute, and
# a page's first crop of a shape 0.1-0.5 s, against 0.03-0.06 s and passes 3-7 % slower without them (2026-12-22).
# And none of the shaders readied that only the translation model's quantized matrices use.
SWITCHES = {"GGML_VK_DISABLE_CODEGEN": "1", "TASLATION_VK_PRECOMPILE": "0"}
NAR, CHARSPOT, CPT, LAYOUT, LAMA = "nar", "charspot", "cpt", "layout", "lama"
SEM_QUIET = 0x8003  # SetErrorMode: no box for a missing disk, a crash or a file that does not open


class Networks:
    """The networks loaded on one device."""

    def __init__(self, library: Any):
        self.library = library
        self.held: dict[str, Any] = {}

    def load(self, network: str, folder: str, half: bool) -> dict[str, float]:
        self.library.open()
        if network == NAR:
            from .nar import Nar

            self.held[network] = Nar(self.library, Path(folder), half)
        elif network == CHARSPOT:
            from .charspot import Charspot

            self.held[network] = Charspot(self.library, Path(folder))
        elif network == CPT:
            from .cpt import Cpt

            self.held[network] = Cpt(self.library, Path(folder))
        elif network == LAYOUT:
            from .layout import Layout

            self.held[network] = Layout(self.library, Path(folder))
        elif network == LAMA:
            from .lama import Lama

            self.held[network] = Lama(self.library, Path(folder))
        else:
            raise ValueError("no such network")
        return self.sizes()

    def sizes(self) -> dict[str, float]:
        return {"weights_mib": sum(n.mib for n in self.held.values()), "graphs_mib": self.library.arena_mib}

    def read(self, network: str, arrays: list[np.ndarray], h: int = 0, w: int = 0, raw: bool = False
             ) -> list[np.ndarray]:
        net = self.held[network]
        if network == NAR:
            return [net.read(arrays[0], h, w)]
        if network == CHARSPOT:
            return list(net.read(arrays[0]))
        if network == LAYOUT:
            return net.read(arrays[0])
        if network == LAMA:
            return [np.ascontiguousarray((net.raw if raw else net.read)(*arrays))]
        return [np.asarray(net.read(*arrays), np.int32)]

    def warm(self, network: str, sizes: list[int]) -> None:
        net = self.held[network]
        if network == LAYOUT:
            net.read(np.zeros((*sizes, 3), np.uint8))
        elif network == LAMA:
            net.raw(np.zeros((*sizes, 3), np.uint8), np.ones(sizes, np.uint8))
        if network == NAR:
            h, w = sizes
            net.read(np.zeros((h * w, 588), np.float32), h, w)
        elif network == CHARSPOT and len(sizes) == 2:
            net.maps(np.zeros((3, *sizes), np.uint8))
        elif network == CHARSPOT:
            n, = sizes
            net.tail.get(n).run(np.zeros((n, 4 * net.arch["emb"]), np.float32), np.ones((n, 4), np.float32))


def _said(error: BaseException) -> str:
    return f"{type(error).__name__}: {error}"[:300]


def serve(source: Any, sink: Any, backend: str, folder: str) -> int:
    """The frames of *source* answered on *sink* until it ends; the process's exit code."""
    from .lib import Library

    number = 0
    try:
        library = Library(folder, backend)
        networks, device = Networks(library), library.device
        wire.write(sink, number, "device", {"name": device.name, "integrated": device.integrated,
                                            "total_mib": device.total_mib})
        while True:
            try:
                number, kind, values, arrays = wire.read(source)
            except wire.Closed:
                return 0
            if kind == "read":
                wire.write(sink, number, "done", {}, networks.read(arrays=arrays, **values))
            elif kind == "warm":
                networks.warm(**values)
                wire.write(sink, number, "done", networks.sizes())
            elif kind == "wake":
                networks.held[LAYOUT].wake(**values)
                wire.write(sink, number, "done")
            elif kind == "load":
                wire.write(sink, number, "done", networks.load(**values))
            else:
                raise ValueError("no such request")
    except Exception as e:  # noqa: BLE001 - said to the program, which reads on the processor from then on
        # (a C++ exception out of the DLLs comes here too: ctypes makes an OSError of it on Windows)
        try:
            wire.write(sink, number, "error", {"error": _said(e)})
        except OSError:
            pass
        return 1


def _own_pipes() -> tuple[Any, Any]:
    """The pipes the program gave, the standard output's place taken by the standard error: what a library prints
    goes there, never between the frames."""
    if sys.platform == "win32":
        import msvcrt

        for fd in (0, 1):
            msvcrt.setmode(fd, os.O_BINARY)
    answers = os.dup(1)
    os.dup2(2, 1)
    if sys.platform == "win32":
        msvcrt.setmode(answers, os.O_BINARY)
    return os.fdopen(0, "rb", 0, closefd=False), os.fdopen(answers, "wb", 0)


def main(arguments: list[str]) -> int:
    from ... import netguard

    netguard.install()
    if sys.platform == "win32":
        import ctypes

        ctypes.WinDLL("kernel32").SetErrorMode(SEM_QUIET)
    backend, folder = arguments
    return serve(*_own_pipes(), backend, folder)


if __name__ == "__main__":
    code = main(sys.argv[1:])
    sys.stderr.flush()
    os._exit(code)  # (no teardown of the device's libraries: the system takes back what the process held)
