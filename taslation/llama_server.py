"""llama.cpp's server, ``llama-server.exe``, started by TASlation itself: one process serving one GGUF model on a port
of 127.0.0.1, for as long as TASlation needs it - since 2.0.0 the translation engine of every translator (Ollama is no
longer used). The translators (`taslation.translate.chat`, `taslation.translate.plamo`) get their engine from
`taslation.translate.models.engine_for` (one per process and state folder) and ask the server it serves through
`taslation.translate.llama_http`; the window and the commands end every engine with `finish_all`. What the module
took over from the former Ollama starter (the record of the server TASlation started and of who uses it, the named
mutex, the adoption of a server a crashed TASlation left, the Win32 process helpers, the stop, the yielding of the
backlog's work, `finish_all`) was proven there first.

The program (`find_engine`): ``llama-server.exe`` under ``<app folder>\\engine\\`` - beside it, or in a subfolder (the
official ZIPs unpack flat, into a folder named after the build, or into ``engine`` itself) -, or the path a setting
names (`find_engine`'s *explicit*). Its GPU backend (`find_backend`): ``ggml-cuda.dll`` beside the program (a flat
CUDA build), or in a subfolder of the program's folder (``cuda_v13`` and the like: the newest name first).

The Vulkan build (`engine_kind` "vulkan": ``ggml-vulkan.dll`` beside the program, no ``ggml-cuda.dll``): measured on
2026-12-02 on an NVIDIA card alone, where it ran with ``-ngl 99`` as the CUDA build does (PLaMo 173 ms a line against
149, the same answers); nothing measured on a computer without an NVIDIA card. Its launch differs in two things: the KV
cache is ``q8_0`` on the GPU whatever the card (`default_kv_cache`), and its environment names no backend (llama.cpp
finds it beside the program). Whether a launch asks for the GPU is `taslation.translate.models.on_gpu`'s (the Vulkan
build on the GPU without an NVIDIA card too, nothing judged of the card's memory); whether the GPU then works is this
module's fallback alone, as for CUDA: a server that ends during its start, or whose log says it found no device, is
served on the processor. The log's words of the Vulkan build are in one table, `VULKAN_LOG`, not verified.

The Metal build (`engine_kind` "metal": ``libggml-metal.dylib`` beside the program): the pinned release's one build for
macOS on Apple silicon (the pin's macos-arm64 "cpu" variant: it is the processor's build and Metal's in one). On the GPU
its launch is the CUDA build's and the Vulkan build's - every layer offloaded (``-ngl 99``) and no device named:
llama.cpp offloads to its one GPU device, which it lists as ``MTL0`` (on GitHub's macOS runner, 2026-12-08: "MTL0:
Apple Paravirtual device (4778 MiB, 4778 MiB free)", beside "BLAS: Accelerate", the processor's matrix library); on the
processor ``-ngl 0`` and ``-dev none``, as for the others. Its KV cache is ``q8_0`` on the GPU, as the Vulkan build's
(`default_kv_cache`), and nothing is set in its environment (`child_env`: macOS's loader variables are left alone).
Whether a launch asks for the GPU is `taslation.translate.models.on_gpu`'s (Apple silicon's GPU found,
`taslation.applegpu`, and the judgement at the start, which counts the model in the computer's memory); a GPU that
does not work is this module's fallback, as for the others (a server that ends during its start, or "no usable GPU
found"); no words of the Metal backend's own are looked for in its log (none was seen fail). NOT VERIFIED on a real
Mac: neither its speed nor its answers (docs/DEVELOPMENT.md, "The GPU on a Mac").

What a process is given (`Launch`, frozen: everything fixed for the life of a process): the model file, the logical
model id (``--alias``: the name the server's answers carry, e.g. ``taslation-plamo3-translate-2b``), the context in
tokens, the GPU (all layers, ``-ngl 99``) or the processor (none, ``-ngl 0``, and ``-dev none``: no device at all, so
that a CUDA backend that lies beside the program never offloads a large batch to a GPU the start's judgement left to
others), the KV cache's type (``q8_0`` on a GPU of 6144 MiB or less, where the model's whole context fits in video
memory only so, ``f16`` elsewhere and on the processor: `default_kv_cache`, by `small_gpu`, as install.ps1 and the
Ollama starter before 2.0.0 decided it), the full-size cache of the sliding-window layers (``--swa-full``: without it
every request of PLaMo's recomputed its whole prompt, 750 ms instead of about 50, measured on 2026-12-01), the RAM
prompt cache in
MiB (``--cache-ram``: 256 with the full window, 0 without, today's values: `default_cache_ram`), the chat template for
the chat model (``--jinja`` and ``--reasoning-format none``: Qwen's answer as it comes; PLaMo is asked with raw prompts
and needs neither) and the port. `Launch.args` builds the command line, and takes every spelling of a flag from one
table, `FLAGS`, the one place to follow an upstream rename (``--no-webui`` was renamed ``--no-ui`` lately; the same
build takes both and calls the old one deprecated in its own log). Measured on 2026-12-01 with llama-server 1.0.0-dev
on Windows: ``-m <gguf> --host 127.0.0.1 --port P -c N -np 1 -ngl 99|0 -fa on -ctk q8_0 -ctv q8_0 --no-webui
--swa-full --cache-ram N``. Taken from the same build's ``--help`` alone, not measured: ``--alias``, ``-dev none``,
``--no-slots``, ``--offline`` and ``-lv 3`` (below). The server adds the beginning-of-sequence token itself: a raw
prompt goes to it without one (the client's concern).

Never online. Nothing here passes a flag that fetches (``-hf`` and its kin, ``--model-url``, ``--docker-repo``, the
``--*-default`` presets that "can download weights from the internet", ``--mmproj-url``), opens a tunnel or a tool
runtime (``--connect``, ``--tools``, ``--agent``, the MCP proxy), or writes a prompt or a cache to the disk
(``--log-prompts-dir``, ``--slot-save-path``): `NEVER_PASSED`, refused by `Launch.args` itself. ``--offline`` is
passed as well ("prevents network access", in the help's words, of the download code a flag would reach); the server
listens on 127.0.0.1 alone, and this module talks to nothing else (`health` asks 127.0.0.1 or nobody). ``--no-slots``
turns off the slots' monitoring endpoint, which nothing here reads: the server answers every origin by default ("CORS
allows all origins", its own log says), so a page in the reader's browser could otherwise look at the state of the
server's one slot. The port is a free one of the system's choosing at each start (`_free_port`), never Ollama's 11434;
`port_of` gives the caller the port for `taslation.netguard`.

Its environment (`child_env`): a copy of TASlation's with every variable of llama.cpp's own (``LLAMA_*``: the
``LLAMA_ARG_*`` that stand in for its flags - an older install.ps1 left ``LLAMA_ARG_CACHE_RAM`` in the user's
environment, which would change the RAM cache silently -, ``LLAMA_API_KEY``, which would make it refuse requests
without the key, ``LLAMA_CACHE``), of Ollama's (``OLLAMA_*``) and of Hugging Face's (``HF_*``, ``HUGGING*``: a token
among them) taken out, and ``GGML_BACKEND_PATH`` taken out as well - then set, for a launch on the GPU whose
``ggml-cuda.dll`` lies in a subfolder, to that file, with its folder put first on ``PATH`` (the CUDA libraries beside
it are found so): measured on 2026-12-01, the backend in a subfolder is found that way, and without it the server
prints "no usable GPU found" and runs on the processor without another word (`GPU_MISSING_TEXT`: `gpu_missing` and
`Engine.setup` say so; a launch on the processor never gets the variable). A backend beside the program is found by
llama.cpp itself and gets no variable (it would be loaded twice). On Linux and the BSDs the program's folder comes
first on ``LD_LIBRARY_PATH``, what was there after it (`library_path`): the build's shared libraries lie beside the
program, and a build whose run path names its own folder ($ORIGIN) finds them there all the same - the variable
names the very same folder -, while one whose run path does not finds them only so; Windows looks in the program's
folder by itself, and on macOS the loader's variables are left alone. The working folder is the program's own. Then the
one variable of llama.cpp's that is passed: ``LLAMA_API_KEY`` (`API_KEY_ENV`, the environment's spelling of
``--api-key`` in llama-server's documentation), a random key made anew at each start (`Engine.api_key`), so that the
server answers no request without it - a page in the reader's browser, or another program on the computer, could
otherwise send it requests on its loopback port; the client sends it as ``Authorization: Bearer`` with every request
(`taslation.translate.llama_http.Client`). Through the environment, never the command line (which every program on
the computer can read) nor a file of its own; the record (`RECORD_FILE`, in the person's own state folder) keeps it
for another TASlation that joins the server. Not measured on the engine yet: a server that does not read the variable
answers every request as before, with or without the key.

The GPU found not to work (`gpu_unusable`): a launch on the GPU whose server ends by itself during its start (a CUDA
build newer than the graphics driver: measured 2026-12-02, exit code 3221226505 and "CUDA error: the provided PTX was
compiled with an unsupported toolchain." in its log), whose log has a "CUDA error" line (`gpu_error_in`), or that
found no GPU it can use (`GPU_MISSING_TEXT`) is served once more on the processor (`Launch.on_processor`), and every
launch on the GPU after it in this session is served on the processor at once - no start on the GPU again, no loop at
every page. The reason (the log's CUDA error line, or what was seen) is kept for the session, for the window's one
sentence, the System page, the error log and the report: the log itself is made anew at the next start. A server that
found no GPU keeps, beside `GPU_MISSING_TEXT`, the line of its log that says why the CUDA runtime did not start, when
there is one (`gpu_missing_reason`). Whether a reason is the graphics driver's matter - a driver older than the CUDA
build, which an update of the driver mends - is `driver_fault`: the window then shows its dialog
(`ui.dialogs.gpu_driver`) and doctor its advice; any other reason (out of memory, the program ended without a CUDA
error line, the backend not there at all) is said as before.

A library of the system's missing (Linux and the BSDs: `missing_library`, the dynamic loader's line in the log, the
program ended before it ran): the start fails with `CODE_NO_LIBRARY` and the library's file name, which the window and
the commands say in one sentence (``health.engine_library_missing``: install it with the system's package manager)
in place of the bare "did not start"; nothing of the GPU is judged from it.

What the System page says of the program (`devices.engine_facts`), read from the files alone, nothing run: the
release the installer wrote into the engine folder (`installed_release`, setup_models.py's ``engine-installed.json``),
the one this version of TASlation names (`pinned_release`, ``engine-pin.json`` in the app's folder), and the CUDA
major version its backend was built for, as the names of the CUDA libraries beside it say (`backend_cuda`).

Its log (`LOG_FILE`, ``engine.log`` in the state folder, made anew at each start: the server's standard output and
error, nothing else). llama-server's verbosity levels, as its help lists them: 0 generic output, 1 error, 2 warning,
3 info (the default), 4 trace, 5 debug. Logs of the 2B model at 3 (2026-12-01) and at 4 (2026-11-27) held the model's
loading, the slot's selection and timings and the sampler's settings - counts, never a prompt's or an answer's text -;
what 5 holds is not known. The default is pinned (``-lv 3``) so that neither an upstream change of the default nor
anything else raises it, and ``LLAMA_ARG_LOG_VERBOSITY`` is taken out with the rest. A log a live server of another
TASlation still writes is never made anew: a start beside one gets ``engine-2.log`` (`_log_name`).

Serving (`Engine.serve`): the server for exactly one launch made to answer - ``GET /health`` 200 (`health`: "ok"; 503
is "loading", the model being read; nothing, "down") - reused when it runs with an equal launch (the port aside),
stopped and started anew when its launch differs (another model, context, GPU or processor, cache), started when none
runs, and waited for at most `LOAD_WAIT_S` (a cancel, a server that ends meanwhile and TASlation's end stop the wait).
`Engine.revive` brings it back for a request that finds it gone (at most one try every `RETRY_GAP_S` after a failed
one: no start in a loop; a server stopped as idle comes back at once), `Engine.restart` stops and starts it again for
one that gets no answer twice (at most once in `RESTART_GAP_S`). The address changes at every start: a caller reads
`Engine.url` after each of these.

Idle (`Engine.keep`, `Engine.touch`): Ollama's ``keep_alive`` becomes a timer of the engine's own - after that long
without `touch` (the client's, as each request goes out and as its answer ends) the process is stopped, and the next
request starts it again; ``None`` or a negative time: never. A thread of the engine's looks every `IDLE_POLL_S`
(`Engine.idle_tick`); it never waits for a start under way.

Owning: every server TASlation started is written down in ``<state folder>/engine-started.json`` (`RECORD_FILE`; no
text of a book): its process number, program and start time (pids are reused: the three together name it), its
address, its launch, its log, whether its log said it found no GPU, and the TASlation engines that use it, each by its
process's number and start time and a token of the engine's own (two engines of one process are two users). The
record is read and written under a named mutex every TASlation process of this Windows session shares (`_Lock`).
`Engine.serve` drops what names a server no longer running, joins a live one with an equal launch (another
TASlation's, or one a crashed TASlation left: adopted), ends one whose launch differs that no live TASlation uses
(left by a crash), and leaves one another live TASlation uses as it is (then its own starts beside it). An engine that
lets go of its server (another launch, `stop`, the idle timer, the end) leaves the record's users, and the server is
stopped only when no other live engine uses it. `finish_all` (the window's close, a command's end, and the
interpreter's exit as a last resort) does that for every engine of this process; a start under way gives up what it
launched or joined.

Stopping (`stop_server`, `STOP_WAIT_S` then `KILL_WAIT_S`): the server is TASlation's own child, in a process group
of its own with a console of its own that is never shown (``CREATE_NO_WINDOW``, ``CREATE_NEW_PROCESS_GROUP``, as
Ollama was started before 2.0.0), and holds nothing that a stop could lose: no file is saved by it (no slot is saved,
the RAM cache is memory), and the GPU's memory is given back by the driver whichever way it ends. First a graceful
try: a Ctrl+Break to its process group through its console (`ask_to_stop`, the helper that stopped Ollama's server
before 2.0.0). Ctrl+C cannot be sent: Windows turns it off for a process started in a group of its own, and
GenerateConsoleCtrlEvent sends it to no group. Whatever llama-server does with the Break - its own handler, as far as
its source was known, takes Ctrl+C alone, so the Break should go to Windows' default one, which ends the process
through ExitProcess with its libraries told, as at any normal end; not verified against a live engine -, the process
is given `STOP_WAIT_S` (2 s), then terminated (TerminateProcess) with whatever it started (its console's host), each
waited for within `KILL_WAIT_S`. Nothing here waits without a bound. On Linux (`taslation.osys.procs`) the server runs
in a session and a process group of its own (``start_new_session``); the graceful try is SIGINT to that group, which
llama-server's own handler takes as a request to end, then SIGKILL to the group after the same `STOP_WAIT_S`, with the
same bounds; the record's lock is ``flock`` on a file beside the record. The program there is ``llama-server`` and
its libraries ``libggml-*.so`` (`exe_name`, `library_name`).

Yielding (`Engine.asking_behind`, `Engine.before_request`, `Engine.after_answer`): as with Ollama, the work behind the
reader - the backlog's requests for the pages turned past - is computed one priority class below the server's own
(`lower_class`: below normal, or idle for one at below normal already, as every process of a job at below normal is on
GitHub's runners), from the step's start until the first request of another's; then the server goes back to its own
class. Applied to the one process, the server (llama-server starts no runner of its own: what Ollama's
``level_runners`` did for its runner is `Engine.level`, which only keeps the server from computing above normal, and
at its lowered class while it yields). Only for a server this engine alone uses. On Linux a class is a nice value
(`taslation.osys.procs`), set on every thread of the server, and the server is lowered only where this process may
raise it back afterwards (``RLIMIT_NICE`` or ``CAP_SYS_NICE``: not on most systems, where it keeps its priority);
nowhere else.

`Engine.setup` gives what the server got (`EngineSetup`: the KV type, the full window, the RAM cache, whether the GPU
was asked for and whether the log said it found none), for the report (`errorlog.engine_line`) and the System page
(`ChatTranslator.gpu_share`)."""

from __future__ import annotations

import atexit
import contextlib
import hashlib
import json
import logging
import os
import posixpath
import re
import secrets
import socket
import subprocess
import sys
import threading
import time
import weakref
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Callable, Iterator, Mapping, NamedTuple
from urllib.parse import urlparse

from . import osys
from .osys import procs

LOG = logging.getLogger(__name__)

# ------------------------------------------------------------------ the flags (the one place for their spellings)
# Every flag of llama-server's that TASlation passes, by the name `Launch.args` uses for it -> its spelling. An upstream
# rename is followed HERE AND NOWHERE ELSE: `Launch.args` takes every spelling from this table (tests/test_llama_server
# checks that nothing else reaches the command line). "measured": on the command line that served PLaMo on 2026-12-01
# (llama-server 1.0.0-dev, Windows); "help": from that build's --help alone, not measured.
FLAGS: dict[str, str] = {
    "model": "-m",  # measured: the GGUF file on this computer
    "alias": "--alias",  # help: the model's name in the server's answers (one name; a comma would make two)
    "host": "--host",  # measured: 127.0.0.1, always
    "port": "--port",  # measured
    "ctx": "-c",  # measured: the context, in tokens
    "parallel": "-np",  # measured: one slot
    "gpu_layers": "-ngl",  # measured: 99 (every layer) on the GPU, 0 on the processor
    "device": "-dev",  # help: "none" (no offload at all) on the processor
    "flash_attn": "-fa",  # measured: on (a quantized V cache needs it)
    "cache_type_k": "-ctk",  # measured
    "cache_type_v": "-ctv",  # measured
    "swa_full": "--swa-full",  # measured: without it every request recomputed its whole prompt (750 ms, not ~50)
    "cache_ram": "--cache-ram",  # measured (as LLAMA_ARG_CACHE_RAM through Ollama): the RAM prompt cache, MiB
    "no_ui": "--no-ui",  # measured as --no-webui, which the same build takes as the deprecated spelling of this one
    "no_slots": "--no-slots",  # help: no /slots monitoring endpoint (the module's docstring)
    "offline": "--offline",  # help: "Offline mode: forces use of cache, prevents network access"
    "verbosity": "-lv",  # help: 3 (info) is the default; pinned (the module's docstring, "Its log")
    "jinja": "--jinja",  # help: the chat model's template (the chat model only)
    "reasoning_format": "--reasoning-format",  # help: "none" leaves the chat model's answer as it comes
}
# What is never passed, whatever a later stage adds: flags that fetch from the internet, open a tunnel or a tool
# runtime, serve or read files, write prompts or the KV cache to the disk, or change the server from outside
# (`Launch.args` refuses each, and every ``--...-default`` preset, which "can download weights from the internet").
NEVER_PASSED = frozenset({
    "-hf", "-hfr", "--hf-repo", "-hff", "--hf-file", "-hft", "--hf-token", "-mu", "--model-url", "-dr",
    "--docker-repo", "-mmu", "--mmproj-url", "-hfd", "-hfrd", "--hf-repo-draft", "--spec-draft-hf", "--connect",
    "--connect-code", "--tools", "--tools-runtime", "-ag", "--agent", "--ui-mcp-proxy", "--webui-mcp-proxy",
    "--ui-mcp-proxy-allow-private-urls", "--allow-unauthenticated-tools", "--mcp-servers-config",
    "--mcp-servers-json", "--media-path", "--media-allow-private-urls", "--log-prompts-dir", "--slot-save-path",
    "--path", "--props", "--rpc", "--ui", "--webui", "-v", "--verbose", "--log-verbose", "--slots", "-cl",
    "--cache-list", "--log-file", "--video-ffmpeg-dir",
})
HOST = "127.0.0.1"  # where the server listens, the only address this module talks to
FORBIDDEN_PORT = 11434  # Ollama's: never the engine's (on a person's computer their own Ollama may listen there)
GPU_LAYERS_ALL = 99  # every layer on the GPU (more than any of TASlation's models has)
VERBOSITY_INFO = 3  # llama-server's default verbosity, pinned (the module's docstring, "Its log")
KV_TYPES = ("f32", "f16", "bf16", "q8_0", "q4_0", "q4_1", "iq4_nl", "q5_0", "q5_1")  # what -ctk/-ctv take (the help)
KV_CACHE_SMALL_GPU = "q8_0"  # on an NVIDIA GPU of `SMALL_GPU_MIB` or less (install.ps1's rule) ...
KV_CACHE_DEFAULT = "f16"  # ... and llama-server's own, everywhere else
SMALL_GPU_MIB = 6144
CACHE_RAM_OFF = 0  # MiB of RAM for earlier prompts without the full window (with context checkpoints a saved prompt
CACHE_RAM_WITH_WINDOW = 256  # took 1.5 to 2 GB, for no speed); with it a saved prompt is the cache alone, tens of MB
SCRUBBED_PREFIXES = ("LLAMA_", "OLLAMA_", "HF_", "HUGGING")  # variables never passed on (`child_env`)
BACKEND_VAR = "GGML_BACKEND_PATH"  # ggml's own variable for a backend outside the program's folder
LIBRARY_PATH_VAR = "LD_LIBRARY_PATH"  # the dynamic loader's folders on Linux and the BSDs (`library_path`)


def exe_name(system: str | None = None) -> str:
    """The program's file name on *system* (`taslation.osys.family`'s; the one that runs when None): llama.cpp's own
    names, ``llama-server.exe`` on Windows, ``llama-server`` elsewhere."""
    return "llama-server.exe" if (system or osys.family()) == osys.WINDOWS else "llama-server"


def library_name(part: str, system: str | None = None) -> str:
    """The file name of ggml's library *part* ("cuda", "vulkan") on *system*: ``ggml-cuda.dll`` on Windows,
    ``libggml-cuda.so`` on Linux, ``libggml-cuda.dylib`` on macOS - as llama.cpp's build names them (the Windows ones
    measured; Linux's are its release builds' (built with each backend a library of its own, beside the program), the
    Vulkan build's checked by the Linux workflow's install of it - an install refuses a build without it -, the CUDA
    build's from the release's build files alone; macOS's not verified against a release)."""
    system = system or osys.family()
    if system == osys.WINDOWS:
        return f"ggml-{part}.dll"
    return f"libggml-{part}.dylib" if system == osys.MACOS else f"libggml-{part}.so"


BACKEND_DLL = library_name("cuda")  # ggml-cuda.dll on Windows
VULKAN_DLL = library_name("vulkan")  # the Vulkan build's GPU part, beside the program (`engine_kind`)
# the Metal build's GPU part, beside the program on macOS: libggml-metal.dylib, a link to libggml-metal.1.dylib, as the
# pinned build for Apple silicon unpacks (seen on the macOS workflow's runner, 2026-12-08)
METAL_LIB = library_name("metal")
KIND_CUDA, KIND_VULKAN, KIND_METAL = "cuda", "vulkan", "metal"  # the GPU kinds of a program (`engine_kind`; "" none)
KV_CACHE_VULKAN = "q8_0"  # a launch of the Vulkan build on the GPU, whatever the card (`default_kv_cache`)
KV_CACHE_METAL = "q8_0"  # ... and of the Metal build on Apple silicon's GPU, which computes in the computer's memory
EXE_NAME = exe_name()  # llama-server.exe on Windows
ENGINE_FOLDER = "engine"  # under the app's folder
SEARCH_DEPTH = 3  # how deep `find_engine` and `find_backend` look in their folder
GPU_MISSING_TEXT = "no usable GPU found"  # what the server prints when no GPU backend loaded (measured 2026-12-01)
GPU_ERROR_TEXT = "CUDA error"  # what begins the line of a CUDA failure in the server's log (measured 2026-12-02)
GPU_ERROR_MOST = 300  # characters of that line kept (`gpu_error_in`)
# what ggml prints when the CUDA runtime does not start ("ggml_cuda_init: failed to initialize CUDA: <the runtime's
# error>"; from ggml's source, not measured with this engine): the server then finds no GPU (`gpu_missing_reason`)
CUDA_INIT_TEXT = "failed to initialize CUDA"
# The CUDA runtime's own words (cudaGetErrorString) for a graphics driver older than, or not matching, the CUDA build
# that runs on it - a matter an update of the NVIDIA driver mends (`driver_fault`). The first was measured on
# 2026-12-02 (the pinned CUDA build on driver 610.88: the server's start ended with it; driver 621.47 ran it); the
# others are the runtime's texts for the same cause (cudaErrorInsufficientDriver, cudaErrorCallRequiresNewerDriver,
# cudaErrorSystemDriverMismatch), not seen with this engine. No driver's version is compared anywhere: which driver
# a build needs is not known here, only what the runtime said.
DRIVER_TEXTS = (
    "the provided PTX was compiled with an unsupported toolchain",
    "CUDA driver version is insufficient for CUDA runtime version",
    "API call is not supported in the installed CUDA driver",
    "system has unsupported display driver / cuda driver combination",
)
# THE VULKAN BUILD'S WORDS IN THE SERVER'S LOG, in this one table - NOT VERIFIED: taken from what ggml's Vulkan backend
# and the Vulkan loader print as far as their source was known, never seen in a log of this engine. The Vulkan build
# was measured on an NVIDIA card alone (2026-12-02: it ran there); on a computer without one nothing was measured.
# Each family is texts a line of the log holds (compared without regard to case):
# - "no_device": no Vulkan device the backend can use. The launch on the GPU is served on the processor, as for
#   `GPU_MISSING_TEXT` - which llama-server prints too when no GPU device is left (`gpu_missing_in`).
# - "error": a Vulkan failure at the start or at the first computation; the line is the reason kept (`vulkan_error_in`,
#   asked after `gpu_error_in`'s CUDA line), and a server that found no device keeps it (`gpu_missing_reason`).
# - "driver": the Vulkan loader's words for a driver that does not offer what the backend asks of it - the driver's
#   matter (`driver_fault_kind` "vulkan": the advice to update the graphics card's driver from its maker).
VULKAN_LOG: dict[str, tuple[str, ...]] = {
    "no_device": ("ggml_vulkan: No devices found", "Found 0 Vulkan devices"),
    "error": ("ErrorOutOfDeviceMemory", "OutOfDeviceMemoryError", "ErrorDeviceLost", "DeviceLostError",
              "ErrorInitializationFailed", "InitializationFailedError", "ggml_vulkan: Device memory allocation"),
    "driver": ("ErrorIncompatibleDriver", "IncompatibleDriverError", "VK_ERROR_INCOMPATIBLE_DRIVER"),
}
# What the dynamic loader of Linux and the BSDs (glibc's ld.so) prints, and the program ends with (exit code 127),
# when a shared library the program needs is not on the system: "llama-server: error while loading shared
# libraries: libgomp.so.1: cannot open shared object file: No such file or directory" - on its standard error, so in
# the server's log (`missing_library`). The pinned Linux build needs from the system, as its files list them
# (2026-12-08): libgomp.so.1 (GNU OpenMP), libssl.so.3 and libcrypto.so.3 (OpenSSL 3), libstdc++.so.6, libgcc_s.so.1,
# libm and libc; its own libraries lie beside it.
LIBRARY_MISSING = re.compile(r"error while loading shared libraries: ([A-Za-z0-9._+-]{1,80}): cannot open shared "
                             r"object file")
STAMP_FILE = "engine-installed.json"  # in the engine folder: the release and variant installed (setup_models.py)
PIN_FILE = "engine-pin.json"  # in the app's folder: the release this version of TASlation installs (setup_models.py)
# the CUDA libraries a CUDA build of llama.cpp comes with, named after CUDA's major version (``cudart64_13.dll``,
# ``cublas64_13.dll``; CUDA 11's ``cudart64_110.dll`` has three digits and is not taken: `backend_cuda`); on Linux
# ``libcudart.so.13`` and ``libcublas.so.13`` - the names the release's CUDA runtime archive for Linux holds, beside
# ``libcublasLt.so.13``, as plain files to be unpacked beside the program (llama.cpp's release workflow and the asset
# list of the pinned release, read on 2026-12-08; the archive itself was not downloaded)
_CUDA_DLL = re.compile(r"(?:cudart|cublas)64_(\d{2})\.dll", re.IGNORECASE) if osys.is_windows() else re.compile(
    r"lib(?:cudart|cublas)\.so\.(\d{2})")
API_KEY_ENV = "LLAMA_API_KEY"  # the environment's spelling of llama-server's --api-key (its documentation's "env:")
LOG_FILE = "engine.log"  # in the state folder: the server's output, made anew at each start
LOG_SCAN_BYTES = 256 * 1024  # how much of the log is read for `GPU_MISSING_TEXT` (it comes before the model loads)
RECORD_FILE = "engine-started.json"  # in the state folder: the servers TASlation started, and who uses each
HEALTH_PATH = "/health"
HEALTH_TIMEOUT_S = 1.0  # one look at /health (each connection attempt 0.5 s at most: `taslation.health.get`)
OK, LOADING, DOWN = "ok", "loading", "down"  # what `health` says
LOAD_WAIT_S = 120.0  # how long a server is given to answer after its start (the 4B model from a cold disk)
POLL_S = 0.1  # how often it is asked meanwhile (a loopback GET)
RETRY_GAP_S = 60.0  # `Engine.revive`: no new try within this many seconds of a failed one
RESTART_GAP_S = 600.0  # `Engine.restart`: at most one in this many seconds
STOP_WAIT_S = 2.0  # how long the server is given to end after the Ctrl+Break
KILL_WAIT_S = 2.0  # how long a terminated server is given to be gone
HELPER_TIMEOUT_S = 3.0  # the helper that sends the Ctrl+Break (`ask_to_stop`)
LOCK_WAIT_S = 10.0  # how long the record's lock is waited for; after that the record is used without it
FINISH_WAIT_S = 15.0  # how long `Engine.finish` waits for a start, a stop or a look under way in another thread
IDLE_POLL_S = 5.0  # how often the idle timer looks (`Engine.idle_tick`)
LEVEL_GAP_S = 2.0  # at most one look at the server's class in so many seconds (`Engine.after_answer`)

# what `Engine`'s *on_status* is told
STATUS_STARTING = "starting"  # a server is launched
STATUS_LOADING = "loading"  # it answers 503: the model is being read
STATUS_READY = "ready"  # it answers
STATUS_FAILED = "failed"  # it did not come (EngineFailed)
STATUS_STOPPED = "stopped"  # the engine let go of its server (stopped, or left to another TASlation)
STATUS_IDLE = "idle"  # ... by the idle timer
STATUS_RESTARTING = "restarting"  # `Engine.restart` is under way

# what `EngineFailed.code` says
CODE_NO_ENGINE = "engine_missing"  # no llama-server.exe where the engine was looked for
CODE_NO_MODEL = "model_missing"  # the launch's model file is not there
CODE_NOT_STARTED = "not_started"  # Windows would not start the program
CODE_EXITED = "exited"  # it ended before it answered (its exit code in `detail`)
CODE_NO_LIBRARY = "library_missing"  # ... at once, a library of the system's missing (its file's name in `detail`)
CODE_NO_ANSWER = "no_answer"  # it did not answer within LOAD_WAIT_S (it was stopped)

# what came of an engine letting go of its server (`Engine.stop`, `finish_all`): printed by the commands and doctor,
# and kept in the log, in the words the window uses for the engine ("the translation program"; the installation's
# check on GitHub's runners looks for STOPPED word for word)
STOPPED = "The translation program TASlation started was stopped."
IN_USE = "The translation program TASlation started is left running: another TASlation still uses it."
KEPT = ("The translation program TASlation started did not stop within {seconds:.0f} s; it is left running, and "
        "TASlation stops it the next time it starts the program.").format(seconds=STOP_WAIT_S + KILL_WAIT_S)


class EngineFailed(RuntimeError):
    """The engine could not serve a launch: *code* is one of the ``CODE_*`` above, *detail* a number or a name (an
    exit code, an exception's class, a library's file name), never a path or a text of the server's."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(f"the translation engine could not serve ({code}{': ' + detail if detail else ''})")
        self.code = code
        self.detail = detail


# ------------------------------------------------------------------ the program and its backend
def find_engine(app_dir: Path | str | None, explicit: Path | str | None = None) -> Path | None:
    """``llama-server.exe``: *explicit* when given (a setting's path: the file itself, or a folder looked in as below;
    None when it names neither), else under ``<app_dir>\\engine\\`` - directly, or in a subfolder (an official ZIP
    unpacked into a folder of its own), the shallowest first, then by name. None when there is none."""
    if explicit:
        path = Path(explicit)
        if path.is_file():
            return path
        return _find(path, EXE_NAME) if path.is_dir() else None
    if not app_dir:
        return None
    return _find(Path(app_dir) / ENGINE_FOLDER, EXE_NAME)


def find_backend(exe: Path | str) -> Path | None:
    """The CUDA backend of the program *exe*, ``ggml-cuda.dll``: beside it (a flat CUDA build), else in a subfolder of
    its folder, the shallowest first and then the last by name (``cuda_v13`` before ``cuda_v12``: the newer CUDA).
    None for a build without one (the Vulkan build among them: `engine_kind`)."""
    return _find(Path(exe).parent, BACKEND_DLL, newest=True)


def engine_kind(exe: Path | str | None) -> str:
    """The GPU kind of the program *exe*, from its files alone: `KIND_CUDA` with a CUDA backend (`find_backend`),
    `KIND_VULKAN` with ``ggml-vulkan.dll`` beside the program (`VULKAN_DLL`: the official Vulkan build unpacks flat,
    and llama.cpp finds a backend there itself - nothing is set for it, `child_env`), `KIND_METAL` with
    ``libggml-metal.dylib`` beside it (`METAL_LIB`: the build for Apple silicon, which the pin calls its "cpu" variant -
    it is that release's one macOS build for arm64, and it carries Metal), "" for a build without any of them (the
    processor's) or no program. Nothing is loaded or run for it."""
    if exe is None:
        return ""
    exe = Path(exe)
    if find_backend(exe) is not None:
        return KIND_CUDA
    if (exe.parent / VULKAN_DLL).is_file():
        return KIND_VULKAN
    return KIND_METAL if (exe.parent / METAL_LIB).is_file() else ""


def backend_cuda(backend: Path | str | None) -> str:
    """The major version of CUDA the backend *backend* (`find_backend`) was built for, as the CUDA libraries beside it
    are named (``cudart64_13.dll``, ``cublas64_13.dll``: "13"); "" when none lies there, or they name more than one -
    nothing is loaded or run for it, and nothing is guessed."""
    if backend is None:
        return ""
    try:
        names = [p.name for p in Path(backend).parent.iterdir() if p.is_file()]
    except OSError:
        return ""
    found = {m.group(1) for m in (_CUDA_DLL.fullmatch(name) for name in names) if m}
    return found.pop() if len(found) == 1 else ""


def installed_release(exe: Path | str | None, app_dir: Path | str | None = None) -> tuple[str, str]:
    """(release, variant) the installer wrote into the engine folder (`STAMP_FILE`, setup_models.py's: ``tag``, the
    release's name, ``variant`` "cpu" or "cuda") of the program *exe*: the stamp beside it, else in
    ``<app_dir>\\engine`` when the program lies in that folder; ("", "") where there is none, or it cannot be read (an
    engine unpacked by hand)."""
    if exe is None:
        return "", ""
    exe = Path(exe)
    folders = [exe.parent]
    if app_dir:
        engine = Path(app_dir) / ENGINE_FOLDER
        if engine in exe.parents and engine not in folders:
            folders.append(engine)
    for folder in folders:
        try:
            data = json.loads((folder / STAMP_FILE).read_text("utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            tag, variant = data.get("tag"), data.get("variant")
            return (tag if isinstance(tag, str) else "", variant if isinstance(variant, str) else "")
    return "", ""


def pinned_release(app_dir: Path | str | None) -> str:
    """The release of llama.cpp this version of TASlation installs (``tag`` of `PIN_FILE` in *app_dir*), "" where the
    file is not there or names none."""
    if not app_dir:
        return ""
    try:
        data = json.loads((Path(app_dir) / PIN_FILE).read_text("utf-8"))
    except (OSError, ValueError):
        return ""
    tag = data.get("tag") if isinstance(data, dict) else None
    return tag if isinstance(tag, str) else ""


def _find(folder: Path, name: str, newest: bool = False) -> Path | None:
    """The file *name* in *folder* or below it (at most `SEARCH_DEPTH` levels; no link followed), the shallowest first,
    then by its folder's name (the last first when *newest*). None when there is none or no such folder."""
    if not folder.is_dir():
        return None
    direct = folder / name
    if direct.is_file():
        return direct
    found: list[tuple[int, str, Path]] = []
    base_depth = len(folder.parts)
    for root, dirs, files in os.walk(folder):
        depth = len(Path(root).parts) - base_depth
        if depth >= SEARCH_DEPTH:
            dirs[:] = []
        for file in files:
            if file.lower() == name.lower():
                found.append((depth, root.lower(), Path(root) / file))
    if not found:
        return None
    found.sort(key=lambda item: item[1], reverse=newest)
    found.sort(key=lambda item: item[0])  # (stable: the depth first, the name's order kept within it)
    return found[0][2]


def small_gpu() -> bool:
    """Whether this computer's first NVIDIA GPU has 6 GB of video memory or less (`devices.nvml_memory_mib`: NVIDIA's
    driver library, no torch); False without one, or when its driver does not say."""
    from .devices import nvml_memory_mib

    mib = nvml_memory_mib()
    return 0 < mib <= SMALL_GPU_MIB


def default_kv_cache(gpu: bool, kind: str = "") -> str:
    """The KV cache's type of a launch: ``q8_0`` on the GPU where it has 6 GB or less (`small_gpu`: the model's whole
    context fits so, about 4 times the speed), else ``f16`` (llama-server's own; on the processor the RAM is not
    short). A launch of the Vulkan build on the GPU (*kind* `KIND_VULKAN`) gets ``q8_0`` whatever the card
    (`KV_CACHE_VULKAN`: the card's memory is not read for it - NVML is NVIDIA's -, and the smaller cache leaves room on
    a card that shares the computer's memory too); so does one of the Metal build on Apple silicon's GPU (*kind*
    `KIND_METAL`, `KV_CACHE_METAL`), which always computes in the computer's memory - the figure the judgement counts
    the model at there (`ocr.place.KNOWN_TRANSLATORS`, measured with ``q8_0`` on the 6 GB card)."""
    if gpu and kind == KIND_VULKAN:
        return KV_CACHE_VULKAN
    if gpu and kind == KIND_METAL:
        return KV_CACHE_METAL
    return KV_CACHE_SMALL_GPU if gpu and small_gpu() else KV_CACHE_DEFAULT


def default_cache_ram(full_window: bool) -> int:
    """The RAM prompt cache of a launch, MiB: `CACHE_RAM_WITH_WINDOW` with the full-size window cache, else
    `CACHE_RAM_OFF` (the values the Ollama starter gave as ``LLAMA_ARG_CACHE_RAM`` before 2.0.0)."""
    return CACHE_RAM_WITH_WINDOW if full_window else CACHE_RAM_OFF


# ------------------------------------------------------------------ what a process is given
@dataclass(frozen=True)
class Launch:
    """Everything fixed for the life of one server process (the module's docstring): the GGUF file *model*, the
    logical model id *model_id* (``--alias``), the context *ctx* in tokens, on the GPU (*gpu*: every layer) or the
    processor, the KV cache's type *kv_cache*, the full-size window cache (*full_window*), the RAM prompt cache
    *cache_ram_mib*, the chat model's template (*chat*) and the *port* - 0 until a start gives it one. Two launches are
    equal when a server of one serves the other: the port does not count."""

    model: Path
    model_id: str
    ctx: int
    gpu: bool
    kv_cache: str = KV_CACHE_DEFAULT
    full_window: bool = True
    cache_ram_mib: int = CACHE_RAM_WITH_WINDOW
    chat: bool = False
    port: int = field(default=0, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "model", Path(self.model))
        model_id = str(self.model_id or "")
        if not model_id or model_id.startswith("-") or "," in model_id or any(c.isspace() for c in model_id):
            raise ValueError("a model id is one word: no comma, no space, no leading dash")
        if not isinstance(self.ctx, int) or isinstance(self.ctx, bool) or self.ctx <= 0:
            raise ValueError("the context is a positive number of tokens")
        if self.kv_cache not in KV_TYPES:
            raise ValueError(f"not a KV cache type of llama-server's: {self.kv_cache!r}")
        if not isinstance(self.cache_ram_mib, int) or isinstance(self.cache_ram_mib, bool) or self.cache_ram_mib < 0:
            raise ValueError("the RAM prompt cache is a number of MiB, 0 or more")
        if not isinstance(self.port, int) or not 0 <= self.port <= 65535 or self.port == FORBIDDEN_PORT:
            raise ValueError("a port of the engine's is free and is never Ollama's 11434")

    @classmethod
    def make(cls, model: Path | str, model_id: str, ctx: int, gpu: bool, *, chat: bool = False,
             full_window: bool = True, kv_cache: str | None = None, cache_ram_mib: int | None = None,
             kind: str = "") -> "Launch":
        """A launch with the KV cache's type (`default_kv_cache`, for a program of the GPU kind *kind*:
        `engine_kind`) and the RAM cache (`default_cache_ram`) decided as TASlation decides them, unless given."""
        return cls(Path(model), model_id, ctx, bool(gpu), kv_cache or default_kv_cache(bool(gpu), kind),
                   bool(full_window), default_cache_ram(bool(full_window)) if cache_ram_mib is None else cache_ram_mib,
                   bool(chat))

    def at(self, port: int) -> "Launch":
        """This launch on *port*."""
        return replace(self, port=port)

    def on_processor(self) -> "Launch":
        """This launch on the processor: no layer on the GPU, the KV cache's type a processor launch gets
        (`default_kv_cache`), everything else as it is (the GPU found not to work: `gpu_unusable`)."""
        if not self.gpu:
            return self
        return replace(self, gpu=False, kv_cache=default_kv_cache(False), port=0)

    def fits(self, other: "Launch") -> bool:
        """Whether a server started for *other* serves this launch: equal, and on this launch's port when it names
        one."""
        return self == other and (self.port == 0 or self.port == other.port)

    def args(self, exe: Path | str) -> list[str]:
        """The command line of a server for this launch, the program *exe* first: every spelling from `FLAGS`, none
        of `NEVER_PASSED`, 127.0.0.1 alone. ValueError without a port."""
        if not self.port:
            raise ValueError("a launch is given its port at its start")
        f = FLAGS
        args = [str(exe), f["model"], str(self.model), f["alias"], self.model_id, f["host"], HOST,
                f["port"], str(self.port), f["ctx"], str(self.ctx), f["parallel"], "1",
                f["gpu_layers"], str(GPU_LAYERS_ALL if self.gpu else 0)]
        if not self.gpu:
            args += [f["device"], "none"]
        args += [f["flash_attn"], "on", f["cache_type_k"], self.kv_cache, f["cache_type_v"], self.kv_cache]
        if self.full_window:
            args.append(f["swa_full"])
        args += [f["cache_ram"], str(self.cache_ram_mib), f["no_ui"], f["no_slots"], f["offline"],
                 f["verbosity"], str(VERBOSITY_INFO)]
        if self.chat:
            args += [f["jinja"], f["reasoning_format"], "none"]
        _check_args(args[1:])
        return args

    def to_record(self) -> dict[str, Any]:
        return {"model": str(self.model), "model_id": self.model_id, "ctx": self.ctx, "gpu": self.gpu,
                "kv_cache": self.kv_cache, "full_window": self.full_window, "cache_ram_mib": self.cache_ram_mib,
                "chat": self.chat, "port": self.port}

    @classmethod
    def from_record(cls, data: Any) -> "Launch | None":
        """The launch a record wrote (`to_record`); None for anything else."""
        if not isinstance(data, dict):
            return None
        try:
            return cls(Path(str(data["model"])), str(data["model_id"]), data["ctx"], data["gpu"] is True,
                       str(data["kv_cache"]), data["full_window"] is True, data["cache_ram_mib"],
                       data["chat"] is True, data.get("port", 0))
        except (KeyError, TypeError, ValueError):
            return None


def _check_args(args: list[str]) -> None:
    """ValueError when *args* (a command line without its program) holds a flag of `NEVER_PASSED`, a preset that
    downloads, a flag that is not one of `FLAGS`, or a host other than 127.0.0.1."""
    allowed = set(FLAGS.values())
    for i, arg in enumerate(args):
        if not arg.startswith("-") or (i > 0 and args[i - 1] in (FLAGS["model"], FLAGS["alias"])):
            continue  # (a value; the model's path and the alias are values even when they look like flags)
        name = arg.split("=", 1)[0]
        if name in NEVER_PASSED or (name.startswith("--") and name.endswith("-default")):
            raise ValueError(f"the engine is never given {name}")
        if name not in allowed and not name.lstrip("-").isdigit():
            raise ValueError(f"not a flag of the table: {name}")
        if name == FLAGS["host"] and (i + 1 >= len(args) or args[i + 1] != HOST):
            raise ValueError("the engine listens on 127.0.0.1 alone")


# ------------------------------------------------------------------ its environment
def _scrubbed(name: str) -> bool:
    upper = name.upper()
    return upper.startswith(SCRUBBED_PREFIXES) or upper == BACKEND_VAR


def child_env(exe: Path | str, gpu: bool, base: Mapping[str, str] | None = None,
              backend: Path | str | None = None, platform: str | None = None) -> dict[str, str]:
    """The environment of a server of the program *exe* (the module's docstring): *base* (this process's when None)
    without the variables of llama.cpp, Ollama and Hugging Face (`SCRUBBED_PREFIXES`) and without
    ``GGML_BACKEND_PATH``; on Linux and the BSDs (*platform*, ``sys.platform`` when None) the program's folder first
    on ``LD_LIBRARY_PATH`` (`library_path`); on the GPU (*gpu*) with a CUDA backend (*backend*, else
    `find_backend`'s) in a subfolder, ``GGML_BACKEND_PATH`` naming it and its folder first on ``PATH`` (the Vulkan
    build, its backend beside the program, gets nothing: `engine_kind`). Always a whole environment of its own."""
    source = dict(os.environ if base is None else base)
    env = {name: value for name, value in source.items() if not _scrubbed(name)}
    folders = library_path(exe, env.get(LIBRARY_PATH_VAR), platform)
    if folders is not None:
        env[LIBRARY_PATH_VAR] = folders
    if not gpu:
        return env
    dll = Path(backend) if backend is not None else find_backend(exe)
    if dll is None or _same_folder(dll.parent, Path(exe).parent):
        return env  # (none, or beside the program: llama.cpp finds it itself)
    env[BACKEND_VAR] = str(dll)
    key = next((name for name in env if name.upper() == "PATH"), "PATH")
    rest = env.get(key, "")
    env[key] = str(dll.parent) + (os.pathsep + rest if rest else "")
    return env


def library_path(exe: Path | str, before: str | None, platform: str | None = None) -> str | None:
    """``LD_LIBRARY_PATH`` for a server of the program *exe* on Linux and the BSDs (*platform*, ``sys.platform`` when
    None): its own folder first, then the folders the variable named before (*before*, kept as it was). The shared
    libraries of llama.cpp's builds for them (libllama, libggml, libggml-base, libmtmd) lie beside the program; a
    build that names its own folder in its run path ($ORIGIN) finds them there all the same - the variable names the
    very same folder -, one that names none finds them only so. None elsewhere - Windows looks in the program's folder
    first by itself, and on macOS the dynamic loader's variables are left alone (the builds name their folder with
    @loader_path; DYLD_LIBRARY_PATH, which the system strips for its own programs, would be searched before the
    system's libraries for every one of them) - and for a folder whose name holds a colon, which the variable cannot
    name (the run path, if any, is then the way)."""
    name = sys.platform if platform is None else platform
    if osys.family(name) != osys.LINUX and "bsd" not in name:
        return None
    folder = posixpath.dirname(posixpath.abspath(os.fspath(exe)))  # (os.path there; a test names one elsewhere)
    if not folder or ":" in folder:
        return None
    return folder + (":" + before if before else "")  # (an empty variable adds nothing: an empty entry is "here")


def _same_folder(a: Path, b: Path) -> bool:
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


# ------------------------------------------------------------------ health and ports
def health(url: str | None) -> str:
    """The server at *url*: `OK` (``GET /health`` 200), `LOADING` (503: the model is being read) or `DOWN` (anything
    else, nothing within `HEALTH_TIMEOUT_S`, or an address other than 127.0.0.1, which is never asked). One
    connection attempt of 0.5 s at most (`taslation.health.get`)."""
    if port_of(url) is None:
        return DOWN
    from .health import get

    answer = get(str(url), HEALTH_PATH, HEALTH_TIMEOUT_S)
    if answer is None:
        return DOWN
    return OK if answer[0] == 200 else LOADING if answer[0] == 503 else DOWN


def port_of(url: Any) -> int | None:
    """The port of an engine's address *url* (``http://127.0.0.1:P``), for `taslation.netguard`'s allowed ports; None
    for any other address."""
    try:
        parsed = urlparse(str(url or ""))
        port = parsed.port
    except ValueError:
        return None
    if parsed.scheme != "http" or parsed.hostname != HOST or not port or port == FORBIDDEN_PORT:
        return None
    return port


def url_of(port: int) -> str:
    return f"http://{HOST}:{port}"


def _free_port() -> int:
    """A port of 127.0.0.1 free at this moment, as the system picks one (nothing is connected to), never 11434."""
    for _ in range(8):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.bind((HOST, 0))
            port = int(probe.getsockname()[1])
        if port != FORBIDDEN_PORT:
            return port
    raise OSError("no free port of 127.0.0.1")


# ------------------------------------------------------------------ processes (Windows here; others: `osys.procs`)
# Off Windows each helper below hands over to `taslation.osys.procs` (its docstring: /proc on Linux, libproc on macOS,
# signals to the server's process group, nice values for the priority classes - on macOS never lowered, as it could
# not be raised again -, flock for the record's lock); where that cannot name processes (another POSIX system) they
# answer as they always did there - no process named, nothing stopped but the engine's own child
# (`Engine._end_unrecorded`), no priority changed.
class ProcessInfo(NamedTuple):
    """A running process as Windows knows it: its program's full path and when it started (a FILETIME: 100 ns since
    1601, as GetProcessTimes gives it; the same number names the same process, a reused pid has another). On Linux
    the start is ``/proc``'s, in clock ticks since the system's start, on macOS libproc's, in microseconds since 1970
    (`osys.procs.info`)."""

    exe: str
    started: int


_SYNCHRONIZE = 0x00100000
_PROCESS_TERMINATE = 0x0001
_PROCESS_SET_INFORMATION = 0x0200
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
IDLE_PRIORITY_CLASS = 0x00000040
BELOW_NORMAL_PRIORITY_CLASS = 0x00004000
NORMAL_PRIORITY_CLASS = 0x00000020
ABOVE_NORMAL_PRIORITY_CLASS, HIGH_PRIORITY_CLASS, REALTIME_PRIORITY_CLASS = 0x00008000, 0x00000080, 0x00000100
CLASS_RANK = {IDLE_PRIORITY_CLASS: 0, BELOW_NORMAL_PRIORITY_CLASS: 1, NORMAL_PRIORITY_CLASS: 2,
              ABOVE_NORMAL_PRIORITY_CLASS: 3, HIGH_PRIORITY_CLASS: 4, REALTIME_PRIORITY_CLASS: 5}
_WAIT_OBJECT_0 = 0
_WAIT_ABANDONED = 0x80
_WAIT_TIMEOUT = 0x102
_TH32CS_SNAPPROCESS = 0x2
_kernel32_dll: Any = None


def _kernel32() -> Any:
    """kernel32 with the signatures used here (handles are pointers on a 64-bit Python)."""
    global _kernel32_dll
    if _kernel32_dll is None:
        import ctypes
        from ctypes import wintypes

        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.OpenProcess.restype = wintypes.HANDLE
        k.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        k.CloseHandle.argtypes = (wintypes.HANDLE,)
        k.WaitForSingleObject.restype = wintypes.DWORD
        k.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
        k.GetProcessTimes.argtypes = (wintypes.HANDLE,) + (ctypes.POINTER(wintypes.FILETIME),) * 4
        k.QueryFullProcessImageNameW.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                 ctypes.POINTER(wintypes.DWORD))
        k.TerminateProcess.argtypes = (wintypes.HANDLE, wintypes.UINT)
        k.GetPriorityClass.restype = wintypes.DWORD
        k.GetPriorityClass.argtypes = (wintypes.HANDLE,)
        k.SetPriorityClass.argtypes = (wintypes.HANDLE, wintypes.DWORD)
        k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        k.CreateToolhelp32Snapshot.argtypes = (wintypes.DWORD, wintypes.DWORD)
        k.GetSystemTimePreciseAsFileTime.argtypes = (ctypes.POINTER(wintypes.FILETIME),)
        k.CreateMutexW.restype = wintypes.HANDLE
        k.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
        k.ReleaseMutex.argtypes = (wintypes.HANDLE,)
        _kernel32_dll = k
    return _kernel32_dll


def _open(pid: int, access: int) -> Any:
    if sys.platform != "win32" or not isinstance(pid, int) or pid <= 0:
        return None
    return _kernel32().OpenProcess(access | _PROCESS_QUERY_LIMITED_INFORMATION, False, pid) or None


def _start_time(handle: Any) -> int | None:
    """When the process *handle* opens started (`ProcessInfo.started`), whether it has ended or not; None when Windows
    does not say."""
    import ctypes
    from ctypes import wintypes

    times = [wintypes.FILETIME() for _ in range(4)]
    if not _kernel32().GetProcessTimes(handle, *(ctypes.byref(t) for t in times)):
        return None
    return (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime


def _info_of(handle: Any) -> ProcessInfo | None:
    import ctypes
    from ctypes import wintypes

    k = _kernel32()
    if k.WaitForSingleObject(handle, 0) != _WAIT_TIMEOUT:
        return None  # it has ended (its handle is signalled)
    started = _start_time(handle)
    if started is None:
        return None
    size = wintypes.DWORD(32768)
    name = ctypes.create_unicode_buffer(size.value)
    if not k.QueryFullProcessImageNameW(handle, 0, name, ctypes.byref(size)):
        return None
    return ProcessInfo(name.value, started)


def process_info(pid: int) -> ProcessInfo | None:
    """The running process *pid* (`ProcessInfo`); None when no process has that number now, or it cannot be asked."""
    if sys.platform != "win32":
        found = procs.info(pid)
        return ProcessInfo(found.exe, found.started) if found is not None else None
    handle = _open(pid, _SYNCHRONIZE)
    if handle is None:
        return None
    try:
        return _info_of(handle)
    finally:
        _kernel32().CloseHandle(handle)


def descendants(pid: int, started: int) -> list[tuple[int, int]]:
    """The processes *pid* (which started at *started*) started, and theirs, as (pid, started): each one started after
    its parent (a parent's number in a process list may be an ended process's, reused) and, on Windows, before the
    list was taken (a process of the list that ends before it is opened leaves its number to the next process
    Windows starts, at once: one made after the list is never the one listed). Off Windows from /proc
    (`osys.procs.parents`); empty where processes cannot be named."""
    if sys.platform != "win32":
        return _family(procs.parents(), pid, started)
    import ctypes
    from ctypes import wintypes

    class Entry(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_void_p), ("th32ModuleID", wintypes.DWORD),
                    ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                    ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
                    ("szExeFile", ctypes.c_wchar * 260)]

    k = _kernel32()
    now = wintypes.FILETIME()
    k.GetSystemTimePreciseAsFileTime(ctypes.byref(now))  # (the time of the list, taken before it: `ProcessInfo`'s)
    listed_at = (now.dwHighDateTime << 32) | now.dwLowDateTime
    snapshot = k.CreateToolhelp32Snapshot(_TH32CS_SNAPPROCESS, 0)
    if not snapshot or snapshot == ctypes.c_void_p(-1).value:
        return []
    parents: dict[int, list[int]] = {}
    try:
        entry = Entry()
        entry.dwSize = ctypes.sizeof(Entry)
        more = k.Process32FirstW(snapshot, ctypes.byref(entry))
        while more:
            parents.setdefault(int(entry.th32ParentProcessID), []).append(int(entry.th32ProcessID))
            more = k.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        k.CloseHandle(snapshot)
    return _family(parents, pid, started, listed_at)


def _family(parents: dict[int, list[int]], pid: int, started: int,
            listed_at: int | None = None) -> list[tuple[int, int]]:
    """`descendants` from *parents* (a process list's children by their parent's number, taken at *listed_at*: a
    process opened by such a number that started after it is another than the one listed, never taken)."""
    found: list[tuple[int, int]] = []
    todo = [(pid, started)]
    while todo:
        parent, parent_started = todo.pop()
        for child in parents.get(parent, []):
            if child == parent or any(child == f for f, _s in found):
                continue
            info = process_info(child)
            if info is not None and info.started >= parent_started \
                    and (listed_at is None or info.started <= listed_at):
                found.append((child, info.started))
                todo.append((child, info.started))
    return found


def same_process(pid: Any, started: Any, exe: str | None = None) -> bool:
    """Whether process *pid* runs and is the one that started at *started* (and runs *exe*, when given)."""
    if not isinstance(pid, int) or not isinstance(started, int):
        return False
    info = process_info(pid)
    if info is None or info.started != started:
        return False
    return exe is None or os.path.normcase(os.path.abspath(info.exe)) == os.path.normcase(os.path.abspath(exe))


def wait_exit(pid: int, started: int, seconds: float) -> bool:
    """Whether process *pid* (the one that started at *started*) is gone, waited for up to *seconds*."""
    if sys.platform != "win32":
        return procs.wait_gone(pid, started, seconds) if procs.supported() else True
    handle = _open(pid, _SYNCHRONIZE)
    if handle is None:
        return True
    try:
        info = _info_of(handle)
        if info is None or info.started != started:
            return True
        return _kernel32().WaitForSingleObject(handle, max(0, int(seconds * 1000))) == _WAIT_OBJECT_0
    finally:
        _kernel32().CloseHandle(handle)


def terminate(pid: int, started: int) -> bool:
    """Process *pid* ended at once (TerminateProcess), when it is still the one that started at *started*. Whether
    it was told to. Off Windows SIGKILL, to its group when it leads one (`osys.procs.kill`)."""
    if sys.platform != "win32":
        return procs.kill(pid, started)
    handle = _open(pid, _SYNCHRONIZE | _PROCESS_TERMINATE)
    if handle is None:
        return False
    try:
        info = _info_of(handle)
        return info is not None and info.started == started and bool(_kernel32().TerminateProcess(handle, 1))
    finally:
        _kernel32().CloseHandle(handle)


def priority_class(pid: int, started: int) -> int | None:
    """Process *pid*'s priority class (`NORMAL_PRIORITY_CLASS`, ...), when it is still the one that started at
    *started*; None otherwise, and when Windows does not say. Off Windows the class its nice value stands for
    (`osys.procs.class_of_nice`)."""
    if sys.platform != "win32":
        nice = procs.nice_of(pid) if procs.same(pid, started) else None
        return None if nice is None else procs.class_of_nice(nice)
    handle = _open(pid, _SYNCHRONIZE)
    if handle is None:
        return None
    try:
        info = _info_of(handle)
        if info is None or info.started != started:
            return None
        return int(_kernel32().GetPriorityClass(handle)) or None
    finally:
        _kernel32().CloseHandle(handle)


def set_priority_class(pid: int, started: int, value: int) -> bool:
    """Process *pid* given the priority class *value*, when it is still the one that started at *started*. Whether
    it was. Off Windows every thread of it given the nice value the class stands for (`osys.procs.set_nice`: a raise
    the system does not allow fails)."""
    if sys.platform != "win32":
        nice = procs.NICE_OF_CLASS.get(value)
        return nice is not None and procs.same(pid, started) and procs.set_nice(pid, nice)
    handle = _open(pid, _SYNCHRONIZE | _PROCESS_SET_INFORMATION)
    if handle is None:
        return False
    try:
        info = _info_of(handle)
        return info is not None and info.started == started and bool(_kernel32().SetPriorityClass(handle, value))
    finally:
        _kernel32().CloseHandle(handle)


@contextlib.contextmanager
def pinned(pid: int, started: int) -> Iterator[bool]:
    """Process *pid* held open for a block: while it is, Windows gives its number to no other process, even once it has
    ended, so that the processes a look finds with that number as their parent's are its own (`descendants`). Whether
    the process held is the one that started at *started*. Off Windows nothing holds a number: whether it is that
    process now (`osys.procs`'s docstring, on the moment between a look and a signal)."""
    if sys.platform != "win32":
        yield procs.same(pid, started)
        return
    handle = _open(pid, _SYNCHRONIZE)
    try:
        yield handle is not None and _start_time(handle) == started
    finally:
        if handle is not None:
            _kernel32().CloseHandle(handle)


# The graceful try of a stop (the module's docstring, "Stopping"): a Ctrl+Break to the server's process group through
# its console, sent by a short-lived Python of its own - a process can attach to another's console only when it has
# none of its own, which a command run in a terminal has -, which gives up its own console first and takes no
# Ctrl+Break itself (about 0.1 s). The Ollama starter's helper before 2.0.0, unchanged.
_ASK_TO_STOP = r"""
import ctypes, sys
k = ctypes.WinDLL("kernel32")
pid = int(sys.argv[1])
k.FreeConsole()
if not k.AttachConsole(pid):
    sys.exit(2)
k.SetConsoleCtrlHandler(None, True)
sent = k.GenerateConsoleCtrlEvent(1, pid)
k.FreeConsole()
sys.exit(0 if sent else 3)
"""


def ask_to_stop(pid: int, started: int | None = None) -> bool:
    """The server *pid* sent a Ctrl+Break through its console (its process group); whether it was delivered. What the
    server does with it is its own (the module's docstring): `stop_server` waits `STOP_WAIT_S`, then terminates it.
    Off Windows SIGINT to its process group (`osys.procs.ask_to_stop`: llama-server's own handler ends it), only while
    it is still the process that started at *started* (nothing holds a number there: looked at just before the
    signal), where processes can be named; nothing elsewhere. (On Windows `stop_server` holds the server's number
    meanwhile, `pinned`.)"""
    if sys.platform != "win32":
        return procs.supported() and procs.ask_to_stop(pid, started)
    python = getattr(sys, "_base_executable", "") or sys.executable
    try:
        done = subprocess.run([python, "-I", "-S", "-c", _ASK_TO_STOP, str(pid)], stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=HELPER_TIMEOUT_S,
                              creationflags=subprocess.CREATE_NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return False
    return done.returncode == 0


def stop_server(pid: int, started: int) -> bool:
    """The server *pid* (the process that started at *started*) stopped as the module's docstring says: a Ctrl+Break
    and `STOP_WAIT_S`, else terminated with what it started; and what it started (its console's host) ended with it
    (`_end_left`). Whether it and all of those are gone. At most `HELPER_TIMEOUT_S` + `STOP_WAIT_S` + `KILL_WAIT_S`."""
    with pinned(pid, started) as the_server:
        if not the_server:
            return True  # it has ended (and its number may be another process's: nothing is touched)
        children = descendants(pid, started)
        if ask_to_stop(pid, started) and wait_exit(pid, started, STOP_WAIT_S):
            return _end_left(pid, started, children, time.monotonic() + KILL_WAIT_S)
        for child, child_started in dict.fromkeys(descendants(pid, started) + children):
            terminate(child, child_started)
        terminate(pid, started)
        deadline = time.monotonic() + KILL_WAIT_S
        gone = wait_exit(pid, started, KILL_WAIT_S)
        return _end_left(pid, started, children, deadline) and gone


def _end_left(pid: int, started: int, listed: list[tuple[int, int]], deadline: float) -> bool:
    """What the server *pid* (held by `pinned`, ended or told to end) started, and theirs, ended: those of *listed* and
    those a look finds now, each terminated and waited for until *deadline*, then looked for again (once more after
    *deadline*, without a wait). Whether none is left; the log says how many are."""
    known, last = list(listed), False
    while True:
        known = list(dict.fromkeys(known + descendants(pid, started)))
        left = [(child, child_started) for child, child_started in known if same_process(child, child_started)]
        if not left:
            return True
        if last:
            LOG.warning("%d process(es) of the translation engine TASlation started did not end", len(left))
            return False
        for child, child_started in left:
            terminate(child, child_started)
        ended = all(not same_process(child, child_started)
                    or wait_exit(child, child_started, max(0.0, deadline - time.monotonic()))
                    for child, child_started in left)
        last = not ended or time.monotonic() >= deadline


def this_process() -> dict[str, int]:
    """This process as the record names a user of a server: its number and when it started."""
    info = process_info(os.getpid())
    return {"pid": os.getpid(), "started": info.started if info is not None else 0}


def lower_class(was: int) -> int | None:
    """The priority class a server that had *was* computes work behind the reader at: below normal, or idle for one
    that is at below normal already (as every process of a job started at below normal is: the viewer and the window
    are at that class too there, and the work behind them still has to give way). None for one that is idle."""
    if was == IDLE_PRIORITY_CLASS:
        return None
    return IDLE_PRIORITY_CLASS if was == BELOW_NORMAL_PRIORITY_CLASS else BELOW_NORMAL_PRIORITY_CLASS


def capped(value: int) -> int:
    """The priority class *value*, but never above normal - the viewer's class: a server computing above it takes the
    processor from the person's turning the page."""
    return value if CLASS_RANK.get(value, CLASS_RANK[NORMAL_PRIORITY_CLASS]) <= CLASS_RANK[NORMAL_PRIORITY_CLASS] \
        else NORMAL_PRIORITY_CLASS


# ------------------------------------------------------------------ the record
def record_path(state_dir: Path | str | None) -> Path | None:
    """Where the servers TASlation started are written down for *state_dir* (None: nowhere, then each engine keeps its
    own in memory)."""
    return Path(state_dir) / RECORD_FILE if state_dir else None


class _Lock:
    """The record's lock, shared by every TASlation process of this Windows session: a named mutex made from the
    record's path (Windows gives it up when a process that holds it ends). Waited for up to `LOCK_WAIT_S`; after that
    the record is used without it (said in the log) rather than nothing being done. Off Windows ``flock`` on
    ``<record>.lock`` beside it (`osys.procs.FileLock`: every TASlation process of this user; the system gives it up as
    the process ends)."""

    _local = threading.RLock()

    def __init__(self, path: Path):
        self.name = "Local\\TASlation-engine-" + hashlib.sha1(str(path).lower().encode("utf-8")).hexdigest()[:20]
        self.handle: Any = None
        self.held = False
        self.path = Path(path)
        self._file: procs.FileLock | None = None

    def __enter__(self) -> "_Lock":
        if sys.platform != "win32":
            self._file = procs.FileLock(self.path.with_name(self.path.name + ".lock"), LOCK_WAIT_S)
            self.held = self._file.__enter__().held
            if not self.held:
                LOG.warning("the record of the translation engines TASlation started was used without its lock")
            return self
        k = _kernel32()
        self.handle = k.CreateMutexW(None, False, self.name)
        if self.handle:
            self.held = k.WaitForSingleObject(self.handle, int(LOCK_WAIT_S * 1000)) in (_WAIT_OBJECT_0, _WAIT_ABANDONED)
        if not self.held:
            LOG.warning("the record of the translation engines TASlation started was used without its lock")
        return self

    def __exit__(self, *_exc: Any) -> None:
        if sys.platform != "win32":
            if self._file is not None:
                self._file.__exit__(*_exc)
                self._file = None
            return
        k = _kernel32()
        if self.held:
            k.ReleaseMutex(self.handle)
        if self.handle:
            k.CloseHandle(self.handle)


RECORD_WHAT = ("the llama.cpp servers TASlation started, and the TASlation engines that use each; the last of them "
               "to let go stops it")


def _read_entries(path: Path) -> list[dict[str, Any]]:
    """The servers the record at *path* names (each a dict: pid, exe, started, url, port, launch, log, gpu_missing,
    users); empty when there is no record or it cannot be read as one. An entry that is not whole is left out."""
    try:
        data = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        return []
    servers = data.get("servers") if isinstance(data, dict) else None
    if not isinstance(servers, list):
        return []
    entries = []
    for entry in servers:
        if not isinstance(entry, dict) or not isinstance(entry.get("pid"), int) \
                or not isinstance(entry.get("started"), int) or port_of(entry.get("url")) is None \
                or Launch.from_record(entry.get("launch")) is None:
            continue
        users = entry.get("users")
        entry["users"] = [u for u in users if isinstance(u, dict)] if isinstance(users, list) else []
        entries.append(entry)
    return entries


def _write_entries(path: Path, entries: list[dict[str, Any]]) -> None:
    """The record at *path* naming *entries*; none: no record."""
    if not entries:
        with contextlib.suppress(OSError):
            path.unlink()
        return
    from .atomic import write_atomic

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        write_atomic(path, (json.dumps({"what": RECORD_WHAT, "servers": entries}, indent=1) + "\n").encode("utf-8"))
    except OSError as e:
        LOG.warning("the record of the translation engines TASlation started could not be written (%s)",
                    type(e).__name__)


class _Book:
    """The record for a block: read under its lock as the block begins (`entries`, which the block changes), written as
    it ends when it changed - whatever the block raised, so that what was stopped or started meanwhile is written
    down. Without a state folder, the engine's own list in memory (*memory*) stands in for the file."""

    def __init__(self, path: Path | None, memory: list[dict[str, Any]]):
        self.path = path
        self.memory = memory
        self.lock = _Lock(path) if path is not None else None
        self.entries: list[dict[str, Any]] = []
        self._was = ""

    def __enter__(self) -> "_Book":
        if self.lock is not None:
            self.lock.__enter__()
            self.entries = _read_entries(self.path)
        else:
            self.entries = json.loads(json.dumps(self.memory))
        self._was = json.dumps(self.entries, sort_keys=True)
        return self

    def __exit__(self, *exc: Any) -> None:
        try:
            if json.dumps(self.entries, sort_keys=True) != self._was:
                if self.path is not None:
                    _write_entries(self.path, self.entries)
                else:
                    self.memory[:] = json.loads(json.dumps(self.entries))
        finally:
            if self.lock is not None:
                self.lock.__exit__(*exc)


def _find_entry(entries: list[dict[str, Any]], entry: dict[str, Any] | None) -> dict[str, Any] | None:
    if entry is None:
        return None
    return next((e for e in entries if e.get("pid") == entry.get("pid") and e.get("started") == entry.get("started")),
                None)


def _server_alive(entry: dict[str, Any]) -> bool:
    """Whether the server *entry* names still runs as the process TASlation started."""
    return same_process(entry.get("pid"), entry.get("started"), entry.get("exe"))


_live_tokens: set[str] = set()  # the engines of this process that may be users of a server (`_user_alive`)
_engines: "weakref.WeakSet[Engine]" = weakref.WeakSet()
_exit_hooked = False


def _user_alive(user: dict[str, Any]) -> bool:
    """Whether the engine *user* names still uses a server: its process runs (by number and start time), and, for one
    of this process, it is an engine that has not ended."""
    me = this_process()
    if user.get("pid") == me["pid"] and user.get("started") == me["started"]:
        return user.get("engine") in _live_tokens
    return same_process(user.get("pid"), user.get("started"))


def _register_exit() -> None:
    """`finish_all` at the interpreter's exit, once (the window and the commands call it themselves before)."""
    global _exit_hooked
    if not _exit_hooked:
        _exit_hooked = True
        atexit.register(_at_exit)


def _at_exit() -> None:
    try:
        finish_all()
    except Exception:  # noqa: BLE001 - nothing at exit may raise
        pass


def finish_all() -> list[str]:
    """TASlation ends here: every engine of this process lets go of its server (`Engine.finish`), which is stopped
    unless another TASlation uses it. What came of each (`STOPPED`, `IN_USE`, `KEPT`); empty when no engine served.
    Never raises, never waits without a bound; a start under way gives up what it launched or joined."""
    said: list[str] = []
    for engine in list(_engines):
        try:
            line = engine.finish()
        except Exception:  # noqa: BLE001 - the end goes on
            LOG.exception("stopping the translation engine TASlation started failed")
            continue
        if line:
            said.append(line)
    return said


def gpu_missing_in(log: Path | None) -> bool | None:
    """Whether the server's log *log* says it found no GPU (`GPU_MISSING_TEXT`, printed as its options are read,
    before the model loads: the first `LOG_SCAN_BYTES` hold it), or - the Vulkan build - no Vulkan device it can use
    (`VULKAN_LOG` "no_device", not verified); None when there is no log to read."""
    if log is None:
        return None
    try:
        with open(log, "rb") as f:
            head = f.read(LOG_SCAN_BYTES)
    except OSError:
        return None
    text = head.decode("utf-8", "replace")
    return GPU_MISSING_TEXT in text or any(_holds(line, VULKAN_LOG["no_device"]) for line in text.splitlines())


def _holds(line: str, texts: tuple[str, ...]) -> bool:
    """Whether *line* holds one of *texts*, without regard to case."""
    line = line.casefold()
    return any(text.casefold() in line for text in texts)


# the beginning llama.cpp's logger gives a line when it prints with prefixes: the time since the start
# (minutes.seconds.milliseconds.microseconds) and the level's letter, as in "0.00.437.552 E CUDA error: ..."
_LOG_PREFIX = re.compile(r"^\s*(?:\d+\.\d+\.\d+\.\d+\s+)?(?:[IWED]\s+)?")


def gpu_error_in(log: Path | None) -> str | None:
    """The line of the server's log *log* that says a CUDA error (`GPU_ERROR_TEXT`), stripped (also of the time and
    the level's letter llama.cpp's logger may put first) and cut to `GPU_ERROR_MOST` characters; None when there is
    none, or no log to read. The first line that says what the error is ("CUDA error: <text>") comes before one that
    names it alone: ggml's abort prints ``<file>:<line>: CUDA error`` and the logger the cause on a line of its own
    (measured 2026-12-02 with a driver too old for the build), and the cause is what a person can act on. Its
    beginning and its end are read (`LOG_SCAN_BYTES` each): the error comes as the model loads or at its first
    computation, and the server ends."""
    if log is None:
        return None
    try:
        with open(log, "rb") as f:
            head = f.read(LOG_SCAN_BYTES)
            f.seek(0, os.SEEK_END)
            size = f.tell()
            tail = b""
            if size > LOG_SCAN_BYTES:
                f.seek(max(LOG_SCAN_BYTES, size - LOG_SCAN_BYTES))
                tail = f.read(LOG_SCAN_BYTES)
    except OSError:
        return None
    found = [_LOG_PREFIX.sub("", line).strip() for line in (head + b"\n" + tail).decode("utf-8", "replace").splitlines()
             if GPU_ERROR_TEXT in line]
    told = [line for line in found if line.partition(GPU_ERROR_TEXT + ":")[2].strip()]
    for line in told or found:
        return line[:GPU_ERROR_MOST]
    return None


def gpu_missing_reason(log: Path | None) -> str:
    """Why a server asked for the GPU found none: `GPU_MISSING_TEXT`, followed by the line of its log *log* that says
    why the CUDA runtime did not start (`CUDA_INIT_TEXT`, ggml's "ggml_cuda_init: failed to initialize CUDA: <the
    runtime's error>", stripped as `gpu_error_in` strips) in brackets, when it has one: the backend was there, and the
    runtime refused - a graphics driver older than the build among the causes (`driver_fault`). The Vulkan build's
    line in its place where there is none (`VULKAN_LOG`, not verified: a driver's, an error's, then a "no device"
    line). Without such a line (the backend not there at all, the installer's matter), or without a log, the text
    alone. Cut to `GPU_ERROR_MOST`."""
    if log is not None:
        try:
            with open(log, "rb") as f:
                head = f.read(LOG_SCAN_BYTES)
        except OSError:
            head = b""
        lines = head.decode("utf-8", "replace").splitlines()
        for texts in [(CUDA_INIT_TEXT,)] + [VULKAN_LOG[family] for family in ("driver", "error", "no_device")]:
            for line in lines:
                if _holds(line, texts):
                    return f"{GPU_MISSING_TEXT} ({_LOG_PREFIX.sub('', line).strip()})"[:GPU_ERROR_MOST]
    return GPU_MISSING_TEXT


def missing_library(log: Path | None) -> str:
    """The file name of the system's library the server's log *log* says the dynamic loader did not find
    (`LIBRARY_MISSING`: the program ended before it ran, on Linux or a BSD), as the loader names it
    ("libgomp.so.1"); "" without such a line, or without a log. The beginning of the log alone is read
    (`LOG_SCAN_BYTES`): the loader's line is the first and only one."""
    if log is None:
        return ""
    try:
        with open(log, "rb") as f:
            head = f.read(LOG_SCAN_BYTES)
    except OSError:
        return ""
    found = LIBRARY_MISSING.search(head.decode("utf-8", "replace"))
    return found.group(1) if found else ""


def vulkan_error_in(log: Path | None) -> str | None:
    """The first line of the server's log *log* that says a Vulkan failure (`VULKAN_LOG` "driver" or "error", not
    verified), stripped as `gpu_error_in` strips and cut to `GPU_ERROR_MOST`; None when there is none, or no log. Its
    beginning and its end are read, as `gpu_error_in` reads them; asked after it (a CUDA build never prints these)."""
    if log is None:
        return None
    try:
        with open(log, "rb") as f:
            head = f.read(LOG_SCAN_BYTES)
            f.seek(0, os.SEEK_END)
            size = f.tell()
            tail = b""
            if size > LOG_SCAN_BYTES:
                f.seek(max(LOG_SCAN_BYTES, size - LOG_SCAN_BYTES))
                tail = f.read(LOG_SCAN_BYTES)
    except OSError:
        return None
    texts = VULKAN_LOG["driver"] + VULKAN_LOG["error"]
    for line in (head + b"\n" + tail).decode("utf-8", "replace").splitlines():
        if _holds(line, texts):
            return _LOG_PREFIX.sub("", line).strip()[:GPU_ERROR_MOST]
    return None


def driver_fault_kind(reason: str | None) -> str:
    """Whose words in *reason* (`gpu_unusable`'s) say the GPU could not be used for a matter of the graphics driver:
    `KIND_CUDA` for one of the CUDA runtime's `DRIVER_TEXTS` (a CUDA error line of the log, or the line a server that
    found no GPU kept: `gpu_missing_reason`) - a driver older than the CUDA build, which an update of the NVIDIA driver
    mends -, `KIND_VULKAN` for one of `VULKAN_LOG`'s "driver" texts (not verified) - a driver that does not offer what
    the Vulkan build asks, which an update of the graphics card's driver from its maker mends -; "" for every other
    reason: out of memory, another error, a server that ended without an error line ("it ended during its start on the
    GPU"), a backend not there at all (`GPU_MISSING_TEXT` alone), none."""
    if not reason:
        return ""
    text = str(reason)
    if _holds(text, DRIVER_TEXTS):
        return KIND_CUDA
    return KIND_VULKAN if _holds(text, VULKAN_LOG["driver"]) else ""


def driver_fault(reason: str | None) -> bool:
    """Whether *reason* says the GPU could not be used for a matter of the graphics driver (`driver_fault_kind`): the
    window's dialog (`ui.dialogs.gpu_driver`) and doctor's advice come for it alone."""
    return bool(driver_fault_kind(reason))


# the GPU engine found not to work in this session (`Engine` falls back to the processor): the reason, None while it
# works (or was never tried)
_gpu_unusable: str | None = None
_gpu_lock = threading.Lock()


def gpu_unusable() -> str | None:
    """Why the translation engine cannot use the GPU in this session - the log's CUDA error line, or what was seen
    (it ended during its start on the GPU, it found no GPU) -, None while it can (the module's docstring). Every
    launch on the GPU is served on the processor while it is set."""
    return _gpu_unusable


def mark_gpu_unusable(reason: str) -> bool:
    """The GPU engine found not to work for *reason* (`gpu_unusable`), for the rest of the session; whether that is
    new (said once in the log)."""
    global _gpu_unusable
    with _gpu_lock:
        if _gpu_unusable is not None:
            return False
        _gpu_unusable = str(reason or "the engine could not use the GPU")[:GPU_ERROR_MOST]
    LOG.warning("the translation engine could not use the GPU (%s): it runs on the processor for this session",
                _gpu_unusable)
    return True


def forget_gpu_unusable() -> None:
    """(the tests) The GPU taken to work again."""
    global _gpu_unusable
    with _gpu_lock:
        _gpu_unusable = None


def _log_name(entries: list[dict[str, Any]]) -> str:
    """The log's name for a server started beside *entries* (the live ones): `LOG_FILE`, or ``engine-2.log`` and on
    while a live server of another TASlation writes it."""
    used = {str(e.get("log") or "").lower() for e in entries}
    if LOG_FILE not in used:
        return LOG_FILE
    stem, suffix = LOG_FILE.rsplit(".", 1)
    n = 2
    while f"{stem}-{n}.{suffix}" in used:
        n += 1
    return f"{stem}-{n}.{suffix}"


def _open_log(path: Path | None) -> Any:
    """The log file at *path* made anew for a server's output, or None (no state folder, or it cannot be written: the
    output then goes nowhere, said in the log)."""
    if path is None:
        return None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        return open(path, "wb")
    except OSError as e:
        LOG.warning("the translation engine's log could not be made (%s); its output goes nowhere", type(e).__name__)
        return None


def _spawn(args: list[str], env: dict[str, str], cwd: Path, log: Any) -> subprocess.Popen:
    """*args* started as the module's docstring says: a console of its own never shown, a process group of its own,
    no shell, nothing of this process's but the log it writes to, its program's folder as the working folder. Raises
    OSError when it cannot be started."""
    options: dict[str, Any] = {}
    if sys.platform == "win32":
        options["creationflags"] = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        options["start_new_session"] = True
    out = log if log is not None else subprocess.DEVNULL
    return subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=out,
                            stderr=subprocess.STDOUT if log is not None else subprocess.DEVNULL, shell=False,
                            cwd=str(cwd), env=env, **options)


def _allow(port: int | None) -> None:
    """The network guard, where it is installed, opened for the port of a server just started or joined, and for it
    alone (`taslation.netguard.follow_port`): its health looks, and every request after them, would be refused
    otherwise."""
    from . import netguard

    netguard.follow_port(port)


def _is_set(cancel: Any) -> bool:
    return cancel is not None and cancel.is_set()


# ------------------------------------------------------------------ what a server got
@dataclass(frozen=True)
class EngineSetup:
    """What the server an engine serves got (`Engine.setup`), for the report and the System page: the model's id, the
    context, the KV cache's type, the full-size window cache, the RAM prompt cache in MiB, whether the GPU was asked
    for (*gpu*), whether the server's log said it found none (*gpu_missing*: it then runs on the processor; None while
    it is not known), and the chat model's template."""

    model_id: str
    ctx: int
    kv_cache: str
    full_window: bool
    cache_ram_mib: int
    gpu: bool
    gpu_missing: bool | None
    chat: bool

    def to_record(self) -> dict[str, Any]:
        return {"model_id": self.model_id, "ctx": self.ctx, "kv_cache": self.kv_cache,
                "full_window": self.full_window, "cache_ram_mib": self.cache_ram_mib, "gpu": self.gpu,
                "gpu_missing": self.gpu_missing, "chat": self.chat}


# ------------------------------------------------------------------ the engine
class Engine:
    """The llama.cpp server TASlation runs, made to serve one launch at a time (the module's docstring): the successor
    of the Ollama starter before 2.0.0. *state_dir*: where the record (`RECORD_FILE`) and the log (`LOG_FILE`) go (None:
    the record in memory, the output nowhere); *exe*: ``llama-server.exe`` (`find_engine`; None: every start fails with
    `CODE_NO_ENGINE`); *on_starting*() is called just before a server is launched (where the reader looks: the
    translator is being started); *on_status*(code) at each change (``STATUS_*``). Neither may raise into the engine
    (what they raise is logged). *clock*: seconds, monotonic (the idle timer's and the waits'; a test's own);
    *idle_thread*: whether a thread of the engine's runs the idle timer (`idle_tick` otherwise). Everything here may
    wait - for a start, a stop -, so it runs in a worker thread, never on Tk's."""

    def __init__(self, state_dir: Path | str | None, exe: Path | str | None,
                 on_starting: Callable[[], Any] | None = None, on_status: Callable[[str], Any] | None = None, *,
                 clock: Callable[[], float] = time.monotonic, idle_thread: bool = True):
        self.state_dir = Path(state_dir) if state_dir else None
        self.exe = Path(exe) if exe else None
        self.on_starting = on_starting
        self.on_status = on_status
        self._clock = clock
        self._idle_thread_wanted = idle_thread
        self._record = record_path(self.state_dir)
        self._memory: list[dict[str, Any]] = []  # the record without a state folder
        self._token = secrets.token_hex(8)  # this engine among the users of a server
        _live_tokens.add(self._token)
        weakref.finalize(self, _live_tokens.discard, self._token)
        _engines.add(self)
        self._lock = threading.RLock()  # one serve, stop, restart or idle stop at a time
        self._restart_lock = threading.Lock()
        self._closing = threading.Event()  # set by `finish`: nothing is served after it
        # what came of the server last let go of while nothing is served since (`_let_go`; None once one is served
        # no more by itself, `_clear`): `finish` says it when it finds none to let go of, so that a command that let
        # its translator go before its end (`Pipeline.release_translator`) still says the server was stopped
        self._let_go_said: str | None = None
        self._entry: dict[str, Any] | None = None  # the record's entry of the server served now
        self._proc: subprocess.Popen | None = None  # ... when this engine launched it
        self._launch: Launch | None = None  # ... what it serves (with its port)
        self._url: str | None = None
        self._wanted: Launch | None = None  # the last launch asked for (`revive`, `restart`)
        self._launched_at: float | None = None
        self._started_s: float | None = None
        self._failed_at: float | None = None  # when the last start failed (`revive`'s gap)
        self.failure: EngineFailed | None = None  # what the last start that failed raised (None once one answers)
        self._last_log: Path | None = None  # the log of the last server this engine started (`gpu_error_in`)
        self._busy = 0  # requests under way (`busy`): the idle timer never stops the server under them
        self._busy_lock = threading.Lock()
        self._restarted: float | None = None
        self._keep_s: float | None = None  # the idle timer: None never
        self._touched = clock()
        self._idle_thread: threading.Thread | None = None
        self._yield_lock = threading.Lock()
        self._yielded: int | None = None  # the class the server had before it was lowered (`before_request`)
        self._yielded_server: tuple[int, int] | None = None
        self._behind = threading.local()  # ``on``: this thread asks for work behind the reader (`asking_behind`)
        self._level_lock = threading.Lock()
        self._levelled_at = -1e9

    # ---------------------------------------------------------------- what is served
    @property
    def url(self) -> str | None:
        """The address of the server served now (``http://127.0.0.1:P``), None when none. It changes at each start."""
        return self._url

    @property
    def launch(self) -> Launch | None:
        """What is served now (with its port), None when nothing."""
        return self._launch

    @property
    def port(self) -> int | None:
        """The port of the server served now, for `taslation.netguard` (`port_of`), None when none."""
        return port_of(self._url)

    @property
    def started_s(self) -> float | None:
        """How many seconds the server served now took from its launch to its first answer; None when this engine did
        not start it (joined, adopted) or serves none."""
        return self._started_s

    @property
    def own_pid(self) -> int | None:
        """The process number of the server served now (one TASlation started: this engine, another, or one that
        ended), None when none."""
        return int(self._entry["pid"]) if self._entry is not None else None

    @property
    def gpu_missing(self) -> bool | None:
        """Whether the server served now was asked for the GPU and its log said it found none (False for one on the
        processor; None while not known, or when none is served)."""
        if self._entry is None or self._launch is None:
            return None
        if not self._launch.gpu:
            return False
        value = self._entry.get("gpu_missing")
        return value if isinstance(value, bool) else None

    @property
    def api_key(self) -> str | None:
        """The key the server served now answers with (the module's docstring), None when none is served or it was
        started without one (by an earlier version)."""
        key = self._entry.get("api_key") if self._entry is not None else None
        return str(key) if key else None

    def serving(self, launch: Launch) -> bool:
        """Whether the server served now serves *launch* (on the processor where the GPU was found not to work:
        `gpu_unusable`) and still runs - nothing asked of it (its process looked at, no request)."""
        served = self._launch
        if served is None or self._entry is None:
            return False
        if launch.gpu and _gpu_unusable is not None:
            launch = launch.on_processor()
        return launch.fits(served) and self._running()

    @contextlib.contextmanager
    def busy(self) -> Iterator[None]:
        """A request under way: the idle timer counts from its start and from its end (`touch`), and never stops the
        server while it is under way (a ``keep_alive`` of 0 stops it after the request, not during it)."""
        with self._busy_lock:
            self._busy += 1
        self.touch()
        try:
            yield
        finally:
            self.touch()
            with self._busy_lock:
                self._busy -= 1

    def setup(self) -> EngineSetup | None:
        """What the server served now got (`EngineSetup`), None when none is served."""
        launch = self._launch
        if launch is None:
            return None
        return EngineSetup(launch.model_id, launch.ctx, launch.kv_cache, launch.full_window, launch.cache_ram_mib,
                           launch.gpu, self.gpu_missing, launch.chat)

    # ---------------------------------------------------------------- serving
    def serve(self, launch: Launch, cancel: Any = None) -> str | None:
        """The server for exactly *launch* made to answer (the module's docstring: reused, stopped and started anew,
        joined, or started), waited for at most `LOAD_WAIT_S`: its address; None when *cancel* (an event: ``is_set``
        and ``wait``) was set meanwhile, or TASlation ends (`finish_all`). A server started and not yet answering
        when cancelled keeps loading for the next call. Raises `EngineFailed` when it does not come."""
        if not isinstance(launch, Launch):
            raise TypeError("serve wants a Launch")
        with self._lock:
            if self._closing.is_set():
                return None
            self._wanted = launch
            try:
                url = self._serve_any(launch, cancel)
            except EngineFailed as e:
                self._failed_at = self._clock()
                self.failure = e
                raise
            if url is not None:
                self._failed_at = None
                self.failure = None
            return url

    def _serve_any(self, launch: Launch, cancel: Any, carry: list[dict[str, Any]] | None = None) -> str | None:
        """`_serve` for *launch*, on the processor where the GPU was found not to work (the module's docstring,
        `gpu_unusable`): a launch on the GPU whose server ends during its start, whose log says a CUDA error, or that
        found no GPU is served once more on the processor, and the GPU is not tried again in this session. The launch
        served becomes the one `revive` and `restart` serve."""
        self._note_crash()
        if launch.gpu and _gpu_unusable is not None:
            launch = launch.on_processor()
        self._wanted = launch
        try:
            url = self._serve(launch, cancel, carry)
        except EngineFailed as e:
            reason = self._gpu_failure(launch, e)
            if reason is None:
                raise
            mark_gpu_unusable(reason)
            launch = launch.on_processor()
            self._wanted = launch
            return self._serve(launch, cancel, carry)
        if url is not None and launch.gpu and self.gpu_missing:
            mark_gpu_unusable(gpu_missing_reason(self._served_log()))  # (why CUDA did not start, when its log says)
            self._let_go()
            launch = launch.on_processor()
            self._wanted = launch
            return self._serve(launch, cancel, carry)
        return url

    def _gpu_failure(self, launch: Launch, error: EngineFailed) -> str | None:
        """Why the start of *launch* that failed with *error* says the GPU engine does not work: its log's CUDA error
        line (`gpu_error_in`) or the Vulkan build's (`vulkan_error_in`, not verified), or that it ended during its start
        on the GPU; None for a launch on the processor, and for a failure that says nothing of the GPU (no program, no
        model, a library of the system's missing, no answer without an error line)."""
        if not launch.gpu or error.code in (CODE_NO_ENGINE, CODE_NO_MODEL, CODE_NOT_STARTED, CODE_NO_LIBRARY):
            return None
        line = gpu_error_in(self._last_log) or vulkan_error_in(self._last_log)
        if line:
            return line
        if error.code == CODE_EXITED:
            return f"it ended during its start on the GPU (exit code {error.detail or 'unknown'})"
        return None

    def _served_log(self) -> Path | None:
        """The log of the server served now, as its record names it (this engine's start, or another TASlation's);
        None without one or a state folder."""
        entry = self._entry
        if entry is None or self.state_dir is None:
            return None
        return self.state_dir / str(entry.get("log") or LOG_FILE)

    def _note_crash(self) -> None:
        """A server of this engine's on the GPU that ended by itself since the last look (at a request, say), its log
        saying a CUDA error (or the Vulkan build's, `vulkan_error_in`): the GPU found not to work
        (`mark_gpu_unusable`)."""
        launch = self._launch
        if self._entry is None or self._proc is None or launch is None or not launch.gpu or self._running():
            return
        line = gpu_error_in(self._last_log) or vulkan_error_in(self._last_log)
        if line:
            mark_gpu_unusable(line)

    def _serve(self, launch: Launch, cancel: Any, carry: list[dict[str, Any]] | None = None) -> str | None:
        if _is_set(cancel) or self._closing.is_set():
            return None
        if self._entry is not None:
            if not self._running():
                self._forget()
            elif launch.fits(self._launch):
                try:
                    return self._answering(cancel)
                except _JoinedGone:
                    pass  # (another TASlation's server ended meanwhile: one is joined or started below)
            else:
                LOG.info("the translation engine serves another launch now: the one it served is let go")
                self._let_go()
        for join in (True, False):
            with self._book() as book:
                book.entries, joined = self._sweep(book.entries, launch if join else None)
                if joined is not None:
                    self._join(joined)
                else:
                    if self._closing.is_set():
                        return None
                    self._start(launch, book.entries, carry or [])
            try:
                return self._answering(cancel)
            except _JoinedGone:
                continue  # (the server joined ended meanwhile: one of this engine's own instead)
        return None  # (not reached: the second round starts one)

    def _answering(self, cancel: Any) -> str | None:
        """The server just started, joined or kept, waited for: its address once it answers; None when cancelled or
        TASlation ends (then what was launched or joined is given up); `EngineFailed` when it ended or did not answer
        (it is let go); `_JoinedGone` for a joined one that ended."""
        state = self._await(cancel)
        if state == OK:
            if self._proc is not None and self._started_s is None and self._launched_at is not None:
                self._started_s = max(0.0, self._clock() - self._launched_at)
                LOG.info("the translation engine answers %.1f s after its start", self._started_s)
            self._note_gpu()
            self.touch()
            self._status(STATUS_READY)
            self._watch_idle()
            _register_exit()
            return self._url
        if state == "cancelled":
            if self._closing.is_set():
                self._let_go()  # (TASlation ends: given up as its end gives up the rest)
            return None
        joined = self._proc is None
        code = self._proc.poll() if self._proc is not None else None
        if state == "exited":
            self._forget()
            if joined:
                raise _JoinedGone()
            self._status(STATUS_FAILED)
            library = missing_library(self._last_log)  # (the loader's line: a library of the system's not there)
            if library:
                LOG.warning("the translation engine cannot start: the system's library %s is missing", library)
                raise EngineFailed(CODE_NO_LIBRARY, library)
            raise EngineFailed(CODE_EXITED, "" if code is None else str(code))
        self._let_go(force=not joined)  # (one of another TASlation's is that one's to stop: it waits as long)
        self._status(STATUS_FAILED)
        raise EngineFailed(CODE_NO_ANSWER, f"{LOAD_WAIT_S:.0f} s")

    def _await(self, cancel: Any) -> str:
        """`OK` once the server served now answers; "exited" when its process ended first, `CODE_NO_ANSWER` after
        `LOAD_WAIT_S`, "cancelled" for *cancel* or TASlation's end. `STATUS_LOADING` told once while it loads."""
        deadline = self._clock() + LOAD_WAIT_S
        told = False
        while True:
            state = health(self._url)
            if state == OK:
                return OK
            if not self._running():
                return "exited"
            if state == LOADING and not told:
                told = True
                self._status(STATUS_LOADING)
            if self._clock() >= deadline:
                return CODE_NO_ANSWER
            if (cancel.wait(POLL_S) if cancel is not None else self._closing.wait(POLL_S)) \
                    or self._closing.is_set():
                return "cancelled"

    def _running(self) -> bool:
        """Whether the server served now still runs (this engine's child by its exit code, another's by its process)."""
        if self._proc is not None:
            try:
                return self._proc.poll() is None
            except OSError:
                return False
        return self._entry is not None and _server_alive(self._entry)

    def _book(self) -> _Book:
        return _Book(self._record, self._memory)

    def _me(self) -> dict[str, Any]:
        return {**this_process(), "engine": self._token}

    def _is_me(self, user: dict[str, Any]) -> bool:
        me = this_process()
        return user.get("pid") == me["pid"] and user.get("started") == me["started"] \
            and user.get("engine") == self._token

    def _others(self, entry: dict[str, Any]) -> list[dict[str, Any]]:
        """The live users of *entry* other than this engine."""
        return [u for u in entry.get("users", []) if not self._is_me(u) and _user_alive(u)]

    def _sweep(self, entries: list[dict[str, Any]],
               launch: Launch | None) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
        """The record's *entries* looked over (under its lock): one naming a server no longer running dropped; the
        first live one that serves *launch* (None: none is looked for) found to be joined; one that no live engine
        uses and that serves another launch (left by a TASlation that ended) stopped and dropped (kept, with no user,
        when it would not stop); one another live engine uses kept as it is. (entries kept, the one to join)."""
        kept: list[dict[str, Any]] = []
        joinable: dict[str, Any] | None = None
        for entry in entries:
            if not _server_alive(entry):
                continue
            served = Launch.from_record(entry.get("launch"))
            port = port_of(entry.get("url"))
            if launch is not None and joinable is None and served is not None and port is not None \
                    and launch.fits(served.at(port)):
                joinable = entry
                kept.append(entry)
                continue
            if self._others(entry):
                kept.append(entry)
                continue
            if stop_server(entry["pid"], entry["started"]):
                LOG.info("a translation engine a TASlation that ended left running was stopped")
                continue
            entry["users"] = []
            kept.append(entry)
            LOG.warning("a translation engine a TASlation that ended left running did not stop; kept for the next look")
        return kept, joinable

    def _join(self, entry: dict[str, Any]) -> None:
        """The recorded server *entry* served by this engine: it among its users (one with none was left by a
        TASlation that ended: adopted)."""
        others = self._others(entry)
        entry["users"] = others + [self._me()]
        served = Launch.from_record(entry["launch"])
        port = port_of(entry["url"])
        self._entry, self._proc = dict(entry), None
        self._launch = served.at(port) if served is not None and port is not None else served
        self._url = str(entry["url"])
        _allow(port)
        self._launched_at = self._started_s = None
        LOG.info("the translation engine %s is used (%s)", "another TASlation started" if others else
                 "a TASlation that ended left running", self._describe(self._launch))

    def _start(self, launch: Launch, entries: list[dict[str, Any]], carry: list[dict[str, Any]]) -> None:
        """A server launched for *launch* on a free port (`_free_port`, unless the launch names one), its output to a
        log of its own (`_log_name`), and written down among *entries* with *carry* (the live users of a server it
        replaces) and this engine as its users. Under the record's lock. `EngineFailed` when it cannot be launched."""
        exe = self.exe
        if exe is None or not exe.is_file():
            raise EngineFailed(CODE_NO_ENGINE)
        if not launch.model.is_file():
            raise EngineFailed(CODE_NO_MODEL)
        launch = launch.at(launch.port or _free_port())
        args = launch.args(exe)
        env = child_env(exe, launch.gpu)
        key = secrets.token_urlsafe(24)
        env[API_KEY_ENV] = key  # (after child_env, which takes out every LLAMA_* the computer has)
        log_name = _log_name(entries)
        self._last_log = self.state_dir / log_name if self.state_dir is not None else None
        self._call(self.on_starting)
        self._status(STATUS_STARTING)
        log = _open_log(self._last_log)
        try:
            proc = _spawn(args, env, exe.parent, log)
        except OSError as e:
            raise EngineFailed(CODE_NOT_STARTED, type(e).__name__) from None
        finally:
            if log is not None:
                log.close()
        self._launched_at = self._clock()
        url = url_of(launch.port)
        _allow(launch.port)
        info = process_info(proc.pid)
        entry = {"pid": proc.pid, "exe": info.exe if info is not None else str(exe),
                 "started": info.started if info is not None else 0, "url": url, "launch": launch.to_record(),
                 "log": log_name, "gpu_missing": None if launch.gpu else False, "api_key": key,
                 "users": [u for u in carry if not self._is_me(u)] + [self._me()]}
        if info is not None:  # (not recorded when it ended at once: its exit code tells)
            entries.append(entry)
        self._entry, self._proc, self._launch, self._url = entry, proc, launch, url
        self._started_s = None
        LOG.info("the translation engine was started: %s, %s", self._describe(launch),
                 "with GGML_BACKEND_PATH" if launch.gpu and BACKEND_VAR in env else "no backend variable")

    @staticmethod
    def _describe(launch: Launch | None) -> str:
        """The log's words for *launch*: numbers and settings only (no path)."""
        if launch is None:
            return "nothing"
        return (f"{launch.model_id}, context {launch.ctx}, {'GPU' if launch.gpu else 'processor'}, KV cache "
                f"{launch.kv_cache}, full-size window cache {'on' if launch.full_window else 'off'}, prompt cache in "
                f"RAM {launch.cache_ram_mib} MiB{', chat template' if launch.chat else ''}, port {launch.port}")

    def _note_gpu(self) -> None:
        """Whether the server served now, asked for the GPU, found none: its log read once (`gpu_missing_in`), kept in
        its record and said once in the log."""
        entry, launch = self._entry, self._launch
        if entry is None or launch is None or not launch.gpu or isinstance(entry.get("gpu_missing"), bool):
            return
        log = self.state_dir / str(entry.get("log") or LOG_FILE) if self.state_dir is not None else None
        missing = gpu_missing_in(log)
        if missing is None:
            return
        entry["gpu_missing"] = missing
        with self._book() as book:
            current = _find_entry(book.entries, entry)
            if current is not None:
                current["gpu_missing"] = missing
        if missing:
            LOG.warning("the translation engine was asked to run on the GPU and found none it can use (its log: "
                        "\"%s\"); it runs on the processor", GPU_MISSING_TEXT)

    # ---------------------------------------------------------------- letting go
    def _let_go(self, force: bool = False) -> str | None:
        """The server served now let go of: this engine leaves its users, and it is stopped when no other live engine
        uses it (*force*: whoever uses it - it gives none of them an answer). What came of it (`STOPPED`, `IN_USE`,
        `KEPT`), None when none was served."""
        entry, proc = self._entry, self._proc
        self._drop_yield()
        if entry is None:
            self._clear()
            return None
        line: str | None
        with self._book() as book:
            current = _find_entry(book.entries, entry)
            if current is None:
                line = self._end_unrecorded(entry, proc)
            else:
                others = self._others(current)
                if others and not force:
                    current["users"] = others
                    line = IN_USE
                elif stop_server(current["pid"], current["started"]):
                    book.entries.remove(current)
                    line = STOPPED
                else:
                    current["users"] = []
                    line = KEPT
        if proc is not None and sys.platform != "win32":
            with contextlib.suppress(OSError):
                proc.poll()  # (a child that ended is reaped: no zombie is left of it)
        self._clear()
        if line == KEPT:
            LOG.warning("the translation engine TASlation started did not stop; kept for the next look")
        elif line == IN_USE:
            LOG.info("the translation engine is left to another TASlation that uses it")
        elif line == STOPPED:
            LOG.info("the translation engine TASlation started was stopped")
        if line is not None:
            self._status(STATUS_STOPPED)
        self._let_go_said = line
        return line

    def _end_unrecorded(self, entry: dict[str, Any], proc: subprocess.Popen | None) -> str | None:
        """A server served now that the record does not name (none was kept: no state folder and an ended one, or no
        start time could be read): stopped when it is this engine's child and still runs."""
        if proc is None:
            return None
        try:
            if proc.poll() is not None:
                return None
        except OSError:
            return None
        if entry.get("started"):
            return STOPPED if stop_server(int(entry["pid"]), int(entry["started"])) else KEPT
        try:
            proc.terminate()
            proc.wait(KILL_WAIT_S)
            return STOPPED
        except (OSError, subprocess.SubprocessError):
            return KEPT

    def _forget(self) -> None:
        """The server served now has ended by itself: dropped from the record, and the log says so (its exit code when
        it was this engine's child)."""
        entry, proc = self._entry, self._proc
        code = None
        if proc is not None:
            with contextlib.suppress(OSError):
                code = proc.poll()
        if entry is not None:
            with self._book() as book:
                current = _find_entry(book.entries, entry)
                if current is not None:
                    book.entries.remove(current)
        LOG.warning("the translation engine ended by itself (exit code %s)", "unknown" if code is None else code)
        self._drop_yield()
        self._clear()

    def _clear(self) -> None:
        self._entry = self._proc = self._launch = self._url = None
        self._started_s = self._launched_at = None
        self._let_go_said = None

    def stop(self) -> str | None:
        """The server served now let go of (stopped unless another TASlation uses it); what came of it (`STOPPED`,
        `IN_USE`, `KEPT`), None when none was served. The next `serve` or `revive` starts one again."""
        with self._lock:
            return self._let_go()

    def finish(self) -> str | None:
        """This engine ends (`finish_all`): nothing is served after it; a start under way gives up (within `POLL_S`),
        and the server served is let go of as `stop` does. Waits `FINISH_WAIT_S` at most for what another thread does
        with the engine. What came of it."""
        self._closing.set()
        if not self._lock.acquire(timeout=FINISH_WAIT_S):
            LOG.warning("the translation engine was still busy at TASlation's end; its server is left for the next "
                        "look")
            return None
        try:
            said = self._let_go_said  # (of a server let go of before, nothing served since)
            line = self._let_go()
            return line if line is not None else said
        finally:
            self._lock.release()
            _live_tokens.discard(self._token)

    # ---------------------------------------------------------------- requests that find it gone or silent
    def revive(self, cancel: Any = None) -> bool:
        """Whether the server for the last launch asked for answers now - started again when it has gone (an idle
        stop, a crash), at most one try every `RETRY_GAP_S` after a failed one, so that requests never start it in a
        loop. False with no launch asked for yet, after `finish`, or when it does not come."""
        launch = self._wanted
        if launch is None or self._closing.is_set():
            return False
        with self._lock:
            if self._entry is not None and self._running() and health(self._url) == OK:
                self.touch()
                return True
            if self._failed_at is not None and self._clock() - self._failed_at < RETRY_GAP_S:
                return False
            try:
                url = self._serve_any(launch, cancel)
            except EngineFailed as e:
                self._failed_at = self._clock()
                self.failure = e
                LOG.warning("the translation engine could not be started again (%s)", e.code)
                return False
            if url is not None:
                self._failed_at = None
                self.failure = None
            return url is not None

    def restart(self, cancel: Any = None, on_restarting: Callable[[], Any] | None = None) -> bool | None:
        """The server for the last launch asked for, which gets requests and gives no answer, stopped (whoever else
        uses it: it answers none of them; their engines find the new one in the record) and started again for that
        launch with those users carried over; *on_restarting*() is called once that is under way, never when nothing
        is done. True when it answers again; False when it was not started again or did not come back (within
        `RESTART_GAP_S` of the last restart, it would not stop, *cancel* set, it did not come); None when no launch was
        ever asked for (nothing to restart)."""
        launch = self._wanted
        if launch is None:
            LOG.warning("no answer: the translation engine serves nothing TASlation asked for here; nothing restarted")
            return None
        with self._restart_lock:
            now = self._clock()
            if self._restarted is not None and now - self._restarted < RESTART_GAP_S:
                LOG.warning("no answer: the translation engine was started again %.0f s ago; not again within %.0f s",
                            now - self._restarted, RESTART_GAP_S)
                return False
            with self._lock:
                if self._closing.is_set():
                    return False
                self._restarted = now
                self._call(on_restarting)
                self._status(STATUS_RESTARTING)
                carry: list[dict[str, Any]] = []
                if self._entry is not None:
                    with self._book() as book:
                        current = _find_entry(book.entries, self._entry)
                        carry = self._others(current) if current is not None else []
                    if self._let_go(force=True) == KEPT:
                        LOG.warning("no answer: the translation engine would not stop (%.1f s)", self._clock() - now)
                        return False
                if _is_set(cancel):
                    LOG.warning("no answer: the translation engine was stopped; the request was cancelled before it "
                                "was started again")
                    return False
                try:
                    url = self._serve_any(launch, cancel, carry=carry)
                except EngineFailed as e:
                    self._failed_at = self._clock()
                    self.failure = e
                    LOG.warning("no answer: the translation engine was stopped and could not be started again (%s)",
                                e.code)
                    return False
                LOG.warning("no answer: the translation engine was stopped and started again; %s after %.1f s",
                            "it answers" if url else "cancelled", self._clock() - now)
                return url is not None

    # ---------------------------------------------------------------- the idle timer
    def keep(self, seconds: float | None) -> None:
        """The server stopped after *seconds* without `touch` (Ollama's ``keep_alive``, as the engine's own timer);
        None or a negative number: never. Counts from now."""
        self._keep_s = None if seconds is None or seconds < 0 else float(seconds)
        self.touch()
        self._watch_idle()

    def touch(self) -> None:
        """A request goes out, or its answer has ended: the idle timer counts from now."""
        self._touched = self._clock()

    def idle_tick(self) -> bool:
        """The idle timer's look (its thread's, every `IDLE_POLL_S`): the server let go of (`stop`'s way) when it has
        had no `touch` for the time `keep` set. Never waits for a start or a stop under way (the next look comes).
        Whether it was let go of now."""
        keep = self._keep_s
        if keep is None or self._entry is None or self._busy or self._clock() - self._touched < keep:
            return False
        if not self._lock.acquire(blocking=False):
            return False
        try:
            keep = self._keep_s
            idle = self._clock() - self._touched
            if keep is None or self._entry is None or idle < keep or self._busy or self._closing.is_set():
                return False
            LOG.info("the translation engine had no request for %.0f s: let go of", idle)
            self._let_go()
            self._status(STATUS_IDLE)
            return True
        finally:
            self._lock.release()

    def _watch_idle(self) -> None:
        """The idle timer's thread started, once, while a time is set (`keep`) and the engine has not ended."""
        if not self._idle_thread_wanted or self._keep_s is None or self._closing.is_set():
            return
        if self._idle_thread is not None and self._idle_thread.is_alive():
            return
        ref = weakref.ref(self)
        closing = self._closing

        def watch() -> None:
            while not closing.wait(IDLE_POLL_S):
                engine = ref()
                if engine is None:
                    return
                try:
                    engine.idle_tick()
                except Exception:  # noqa: BLE001 - the timer goes on
                    LOG.exception("the translation engine's idle timer failed")
                del engine

        try:
            self._idle_thread = threading.Thread(target=watch, name="engine-idle", daemon=True)
            self._idle_thread.start()
        except RuntimeError:  # (the interpreter going)
            self._idle_thread = None

    # ---------------------------------------------------------------- the work behind the reader yields
    @contextlib.contextmanager
    def asking_behind(self) -> Iterator[None]:
        """(a step of the backlog's that asks the translator) What this thread asks meanwhile is work behind the
        reader: the server computes it one class below its own (`before_request`), from now until a request that is
        not such work."""
        before = getattr(self._behind, "on", False)
        self._behind.on = True
        try:
            try:
                self._yield()
            except Exception as e:  # noqa: BLE001 - the step asks all the same, at the server's own priority
                LOG.debug("the engine's priority was not lowered (%s)", type(e).__name__)
            yield
        finally:
            self._behind.on = before

    def before_request(self, behind: bool | None = None) -> None:
        """(the client, before each request that has the server compute) *behind* - by default whether this thread is
        `asking_behind` -: the server lowered one class (`lower_class`) if it is not yet; else, a server lowered
        before goes back to its own class first. Nothing to do (the rule, at once) while none is lowered."""
        if behind is None:
            behind = getattr(self._behind, "on", False)
        try:
            if behind:
                self._yield()
            elif self._yielded is not None:
                self._unyield()
        except Exception as e:  # noqa: BLE001 - the request goes all the same
            LOG.debug("the engine's priority was not changed (%s)", type(e).__name__)

    def server_yields(self) -> bool:
        """Whether the server is lowered now (`before_request`)."""
        return self._yielded is not None

    def _own_alone(self) -> tuple[int, int] | None:
        """The server served now (pid, started) when it runs as recorded and no other live engine uses it; else
        None."""
        entry = self._entry
        if entry is None or not entry.get("started") or not self._running():
            return None
        if self._record is not None:
            current = _find_entry(_read_entries(self._record), entry)
        else:
            current = _find_entry(self._memory, entry)
        if current is not None and self._others(current):
            return None
        return int(entry["pid"]), int(entry["started"])

    def _yield(self) -> bool:
        """The server one class lower (`lower_class`), its class kept for `_unyield`; whether it is lowered now.
        Nothing for one another engine uses, one at idle already, and off Windows where processes cannot be named or
        the way back to its class is not allowed (`osys.procs.reversible`: on most Linux systems an unprivileged
        process may lower a priority but never raise it again - a server lowered for good would compute the reader's
        own page lower too)."""
        posix = sys.platform != "win32"
        if posix and not procs.supported():
            return False
        with self._yield_lock:
            if self._yielded is not None:
                return True
            server = self._own_alone()
            if server is None:
                return False
            was = priority_class(*server)
            low = None if was is None else lower_class(was)
            if low is None or (posix and not procs.reversible(procs.NICE_OF_CLASS.get(capped(was), 0))) \
                    or not set_priority_class(*server, low):
                return False
            self._yielded, self._yielded_server = was, server
            return True

    def _unyield(self) -> bool:
        """The server set back at the class it had, never above normal (`capped`: a server started by a TASlation of a
        higher class would compute above the viewer until the next `level`); whether it was set."""
        with self._yield_lock:
            was, server = self._yielded, self._yielded_server
            self._yielded = self._yielded_server = None
        if was is None or server is None:
            return False
        return set_priority_class(*server, capped(was))

    def _drop_yield(self) -> None:
        """What was lowered forgotten (the server is let go of: a new one starts at this process's class)."""
        with self._yield_lock:
            self._yielded = self._yielded_server = None

    def after_answer(self) -> None:
        """(the client, as the answer to a request that has the server compute begins) `level` on a thread of its own,
        at most once every `LEVEL_GAP_S`. Never raises. Off Windows only where processes can be named
        (`osys.procs.supported`)."""
        if (sys.platform != "win32" and not procs.supported()) or self._entry is None:
            return
        now = time.monotonic()
        with self._level_lock:
            if now - self._levelled_at < LEVEL_GAP_S:
                return
            self._levelled_at = now
        self._soon(self.level)

    def level(self) -> bool:
        """The server at the class it should have: its lowered one while it yields, else its own but never above
        normal (`capped`: llama-server sets none of its own, unless told; Ollama's runner was above normal). Whether it
        was changed."""
        server = self._own_alone()
        if server is None:
            return False
        now = priority_class(*server)
        if now is None:
            return False
        with self._yield_lock:
            target = lower_class(self._yielded) if self._yielded is not None and self._yielded_server == server \
                else capped(now)
        if target is None or target == now:
            return False
        done = set_priority_class(*server, target)
        if done:
            LOG.info("the translation engine put at its priority class")
        return done

    @staticmethod
    def _soon(work: Callable[[], Any]) -> None:
        """*work* on a thread of its own (never raises)."""
        def run() -> None:
            try:
                work()
            except Exception as e:  # noqa: BLE001 - the engine keeps its class: the answer comes all the same
                LOG.debug("the engine's class was not set (%s)", type(e).__name__)

        try:
            threading.Thread(target=run, name="engine-class", daemon=True).start()
        except RuntimeError:  # (the interpreter going)
            pass

    # ---------------------------------------------------------------- telling
    def _status(self, code: str) -> None:
        if self.on_status is not None:
            self._call(lambda: self.on_status(code))

    @staticmethod
    def _call(callback: Callable[[], Any] | None) -> None:
        if callback is None:
            return
        try:
            callback()
        except Exception:  # noqa: BLE001 - whoever is told must not keep the engine from its work
            LOG.exception("telling of the translation engine failed")


class _JoinedGone(Exception):
    """(inside `Engine._serve`) The server joined ended before it answered: one of the engine's own is started."""
