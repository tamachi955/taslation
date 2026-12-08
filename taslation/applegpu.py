"""Apple silicon's GPU: what the one judgement at the start reads of it (`ocr.place.card_total`), and its name for the
System page, doctor and the log (`devices.gpu_name`).

On a Mac with Apple silicon the GPU has no memory of its own: it computes in the computer's memory, which the processor,
the system, the viewer and TASlation's own processor side use too. The judgement of the session (`ocr.place`: the card's
capacity alone, judged once at the start, nothing moved during the session, what other programs hold the person's
business) is the same rule as on an NVIDIA card; only its one figure, the capacity, is read otherwise: NVIDIA's driver
library is not there (`devices.nvml_memory_mib` answers 0 on macOS), and the figure is

    the smaller of Metal's working set for the GPU and two thirds of the computer's memory (`SHARE`).

Metal's working set is the GPU's ``recommendedMaxWorkingSetSize`` (`osys.macos.metal_gpu`): the most memory Metal
recommends a process keep in use on the GPU at once - the figure llama.cpp's Metal backend gives as the device's memory
and keeps the translation model's allocations within ("MTL0: Apple Paravirtual device (4778 MiB, 4778 MiB free)" on
GitHub's macOS runner, 2026-12-08, whose memory is 7,168 MiB: two thirds exactly). Apple's own figure is about two
thirds of the memory on the smaller Macs and three quarters on larger ones (not measured here). The share caps it at two
thirds of ``hw.memsize`` (`osys.macos.memory_bytes`) wherever Metal says more - on the larger Macs, and where a person
raised the GPU's wired limit for other programs (``sysctl iogpu.wired_limit_mb``) -, so that TASlation never counts on
more than two thirds of a memory its own processor side shares (the readers' copies on the processor, Python, the
window: 2.0 to 2.4 GB of the computer's memory beside the GPU's part, measured on Windows with 2.1.0). Both are figures
of the computer, the same at every start: nothing of the moment (free memory, other programs) goes into it.

What counts as Apple silicon's GPU here (`facts`): macOS on an arm64 processor (`osys.machine`), a Metal default
device that shares the computer's memory (``hasUnifiedMemory``) and a memory figure. An Intel Mac gets none (its
built-in GPU shares the memory too, but torch has no build for Intel Macs since its version 2.3, and the translation
program's build for them was never tried on a GPU), and so does a virtual machine without a GPU: nothing is judged
there, as on a computer without an NVIDIA GPU.

Read once a session, in this process, through ctypes (no package, nothing started: `osys.macos.metal_gpu` creates
Metal's default device, reads three of its properties and lets it go - nothing is computed or compiled on it, unlike
``llama-server --list-devices``, which took 27 s on the runner's virtual GPU) and kept; said once in the log. Speed and
correctness of the translation model on Metal and of the readers on MPS (`torchdev`) are NOT verified on a real Mac
(docs/DEVELOPMENT.md, "The GPU on a Mac")."""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass

LOG = logging.getLogger(__name__)

MiB = 1024 * 1024
SHARE = (2, 3)  # the most of the computer's memory the judgement counts for the GPU: two thirds (the docstring)
DEFAULT_NAME = "Apple GPU"  # a GPU that says no name


@dataclass(frozen=True)
class AppleGpu:
    """Apple silicon's GPU as read at the start: its *name*, Metal's working set for it in MiB (*working_set_mib*: 0
    where Metal does not say) and the computer's memory in MiB (*memory_mib*)."""

    name: str
    working_set_mib: int
    memory_mib: int

    @property
    def share_mib(self) -> int:
        """Two thirds of the computer's memory (`SHARE`), in MiB."""
        return self.memory_mib * SHARE[0] // SHARE[1]

    @property
    def capacity_mib(self) -> int:
        """THE FIGURE the judgement reads (`ocr.place.card_total`): the smaller of Metal's working set and the share;
        the share alone where Metal says no working set."""
        return min(self.working_set_mib, self.share_mib) if self.working_set_mib > 0 else self.share_mib


_lock = threading.Lock()
_facts: AppleGpu | None = None
_asked = False


def _read() -> AppleGpu | None:
    """Apple silicon's GPU read now (the module's docstring), None where there is none."""
    from . import osys

    if osys.family() != osys.MACOS or osys.machine() != osys.ARM64:  # (x86_64 under Rosetta too: no GPU counted)
        return None
    from .osys import macos

    gpu = macos.metal_gpu()
    memory = macos.memory_bytes()
    if gpu is None or not gpu.unified or not memory:
        return None
    return AppleGpu(str(gpu.name or "").strip() or DEFAULT_NAME, max(0, int(gpu.working_set)) // MiB,
                    int(memory) // MiB)


def facts() -> AppleGpu | None:
    """Apple silicon's GPU (`AppleGpu`), read the first time it is asked and kept for the session; None off macOS, on
    an Intel Mac, without a Metal GPU. Never raises."""
    global _facts, _asked
    with _lock:
        if not _asked:
            try:
                _facts = _read()
            except Exception as e:  # noqa: BLE001 - not read: as a computer without one
                LOG.info("Apple silicon's GPU could not be read (%s): nothing judged of it", type(e).__name__)
                _facts = None
            _asked = True
            if _facts is not None:
                LOG.info("Apple silicon's GPU: %s; Metal's working set %d MiB, the computer's memory %d MiB: %d MiB "
                         "counted for the GPU (the smaller of the working set and two thirds of the memory)",
                         _facts.name, _facts.working_set_mib, _facts.memory_mib, _facts.capacity_mib)
        return _facts


def capacity_mib() -> int | None:
    """The capacity the judgement reads on Apple silicon (`AppleGpu.capacity_mib`), None without its GPU."""
    found = facts()
    return found.capacity_mib if found is not None and found.capacity_mib > 0 else None


def name() -> str:
    """Apple silicon's GPU's name as Metal says it ("Apple M2"), "" without one."""
    found = facts()
    return found.name if found is not None else ""


def forget() -> None:
    """Nothing read (a new session in the same process: the tests)."""
    global _facts, _asked
    with _lock:
        _facts, _asked = None, False


__all__ = ["AppleGpu", "SHARE", "capacity_mib", "facts", "forget", "name"]
