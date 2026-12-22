"""What runs on the GPU for the session: one judgement at the start, for everything TASlation puts there.

The parts that may run on the GPU, by the settings: the translation model (the engine's; ``translator_device``), the OCR
readers charspot and nar (``ocr_runs_on``: "auto", the default, "cpu" or "gpu") and CPT, the third reader, which reads
a line only where the other two differ (the same setting: "cpu" puts all three on the processor, "gpu" all three on
the GPU), the erase model on the art (LaMa; ``art_erase``) and the layout model (``detect_model``) - all but the
translation model where torch has CUDA, or EXPERIMENTALLY the Intel GPU of torch's XPU build or the AMD GPU of AMD's
ROCm build, whose torch has CUDA only as `taslation.torchdev` lets it (its memory in all as torch says it is the
capacity, `card_total`; what does not fit goes to the processor unasked, the translation model counted there but never
moved, `needs`; no CUDA graphs, `readers_graphs`; any failure there is the net's, `DeviceModels`).

On a Mac with Apple silicon (EXPERIMENTAL, not verified on a real Mac): the GPU computes in the computer's memory, and
the one judgement reads as its capacity the smaller of Metal's working set and two thirds of that memory
(`applegpu.capacity_mib`, `card_total`) - the same rule, one figure read otherwise. On it: the translation model on
Metal (the Metal build of the translation program, `llama_server.KIND_METAL`), counted, placed and sent to the
processor when short exactly as on an NVIDIA card, and the OCR readers and CPT on torch's MPS where `torchdev.mps`
finds it (no CUDA graphs; one read at a time, `torchdev.serial`); LaMa and the layout model only where this Mac's own
check of each there passed before the session (`taslation.mpscheck`: counted then, at their CUDA figures, and on the
processor otherwise - never counted for a check the session itself runs), and only where they fit beside the rest: a
pass never makes the start short (`_room_for_checked`). Every figure below was measured on CUDA: on Metal and MPS it
stands in for one never measured there.

THE JUDGEMENT (`judge`), once, as the session starts (the window: `taslation.ui.jobs`, after the legal notice while
the viewer chooser is on the screen, before any model is loaded or the engine started; a command: when
its readers are placed, `plan_for`): the card's capacity - its total memory, the one figure read of the card
(`gather`) -, less every part the settings put on the GPU at its measured peak (`Need`, `needs`) and this process's
CUDA context, must leave `MARGIN_MIB` free (`left_at_peak`). Nothing of the moment goes into it: not the card's free
or used memory, not what other programs hold there - what other programs take is the person's to manage
(the owner's decision, 2026-11-30) -, and so one card with the same settings is judged the same at every start. The
answer is one number: enough, or short by N MiB (`short_by`). Enough: everything is loaded at the start, where it was
judged to go, and stays there for the session (`Plan`, `settle`). Short - the card's memory too small for all of
TASlation's parts -: the window asks once (`ui.dialogs.gpu_short`): start with what does not fit on the processor
(`TO_PROCESSOR`, least loss first: only as many parts as it takes), or quit - a second look would find the same;
``gpu_short`` "processor" (the dialog's "Do not ask again on this computer") sends it there without asking, and a
command or a tool, which cannot ask, does too. A setting that fixes a part (``ocr_runs_on`` "gpu" or
"cpu", ``translator_device`` "gpu" or "cpu") is never moved: counted where it puts the part. One that forces a part
onto the GPU ("gpu") never asks either: the person took the GPU into their own hands, the start
goes on as the settings say, short, and the System page says by how much (with ``gpu_short`` "processor" the parts not
fixed go to the processor as ever). The readers' CUDA graphs (`taslation.ocr.graphs`: charspot 46 % and nar 29 % less
time a crop on the GTX 1660 Ti) are counted with them (`READERS_GRAPHS_MIB`) as what they can do without
(`Need.extra`): where the start is short with them, they are left off first, nothing asked (`Plan.graphs`), and the
rest is judged as above without them - the readers stay on the GPU, only slower. Then CPT (`CPT`, `CPT_MIB`), the first
of `TO_PROCESSOR`: where the start is still short with it on the GPU, it reads on the processor, nothing asked either
(`UNASKED`; the readers' graphs are kept after all where the rest has room for them then), and the rest is judged
without it. That order, by what each costs (docs/DEVELOPMENT.md, docs/OFFLINE_VERIFICATION.md): without the graphs
charspot and nar take some 5-13 ms more a crop, on every crop - 18 charspot and 8 nar crops a page on the sample set,
150-310 ms a page; CPT reads 6 % of nar's lines (102 of 1,601 on the sample set, 0.5 a page), and on the processor
it cost nothing a page showed: on made-up spreads of lettering over drawn and toned art at 1920x1080, where LaMa
erased 8 windows a spread (2026-11-30, `tools/gpu_room_bench.py`, three rounds each way), CPT read 15 lines of 84
crops in 95-102 ms each on the processor against 35-38 on the GPU, the first lettered line came 820-852 ms after the
page against 826-866 with CPT on the GPU and the pages took 4,454-4,492 ms against 4,444-4,465. Where the graphs alone
do not make enough room, CPT goes and the graphs stay: it makes more room than they do (470 MiB against 270). Asked
about, CPT would make the start ask where it need not.

What a fuller card does (Windows' driver model; GTX 1660 Ti 6 GB, driver 610.88, measured 2026-11-22 under Ollama
0.40.16, whose llama.cpp loaded the model as the engine TASlation starts since 2.0.0 does, every layer on the GPU
(``-ngl 99``), with a process that held dummy memory, step by step, beside the model and the readers): nothing
fails. No allocation ran out of memory, the readers' copy to the GPU and Ollama's load among them, with 17.7 GB held
on the 6 GB card; and Ollama loads the model whole whatever other processes hold - neither its "gpu memory available"
nor llama.cpp's fit ("projected to use 1981 MiB of device memory vs. 5134 MiB of free device memory") sees another
process's memory, so its layers never move to the CPU because of TASlation's other models or of other programs. What
happens instead is that the driver keeps some of the card free (`FLOOR_MIB`) and moves the memory of processes that are
not computing just then into the computer's own, and back at their next turn: with the model loaded, the readers reading
and the card more than full, each request to the model began 0.2-0.5 s later (its cached prompt read in 0.21-0.53 s
instead of 0.01-0.07, 490-1150 MiB of the runner moved), and with another program at work on its own memory the readers
read 3.5 to 4.5 times slower (charspot 52-55 ms a crop instead of 15, nar 110-113 instead of 25 - slower than on the
CPU, 28 and 73). The judgement keeps TASlation's own parts from coming to that: it counts the translation model whole
beside the rest, whether it is loaded yet or not, at the most it was measured to take, and leaves the driver's part of
the card free (`MARGIN_MIB`). What other programs hold, at the start or later, is theirs and is not counted: on the 6 GB
card with the ordinary desktop beside it (0.8-1.0 GB of other programs' memory), every part on the GPU left 1.2-1.3 GB
of the card free at the art spreads' peak, nothing of TASlation's moved into the computer's memory and no request failed
(2026-11-30, the rounds above). Idle programs that filled the card past its size had their own memory moved (the
desktop's window manager and shell, from some 2.4 GB of theirs), not TASlation's; a program computing on a card it had
filled made TASlation's work crawl - requests to the model that failed, pages of a minute and more, TASlation's memory
moved too (the same tool, 2026-11-30). That is the person's to avoid, not the judgement's.

During the session nothing moves: no look at the room, no way back, no release before a load of the translation model
(it was counted whole beside the rest, and the engine loads it whole there: measured under Ollama on the 6 GB card,
2026-11-16, PLaMo
came up whole beside the readers in 10 loads of 10, /api/ps 1823 of 1823 MiB; with a page read meanwhile a crop took
43-47 ms through the load against 146-226 on the CPU with them let go, and the load 5.0-5.3 s against 5.5-6.5). A change
of a placing setting during the session counts from the next start, but a setting that fixes a part's place
(``ocr_runs_on`` "cpu" or "gpu") takes it there from the next page.

One net, one way (`failed`): a part whose work fails on the GPU (out of memory, a CUDA error: the readers'
`DeviceModels.run`, CPT's apart from charspot's and nar's, LaMa's and the layout model's own) goes on on the processor
for the rest of the session, and the System page says so. A check of reads that crawl on the GPU is not kept: on a
card filled past its size by a program computing on it, the readers' reads took 1.5 to 1.9 times the CPU's - below any
factor that a wait behind this process's own page models does not also reach - so it never took them off such a card.

While a request to the translation model is under way (`translating`, for the translator to wrap its requests in) the
readers stay on the GPU, with their CUDA graphs or without them, wherever the session's plan has room for what it put
there (`plain_beside_requests`). Measured 2026-11-28 (GTX 1660 Ti, PLaMo answering requests of three lines back to
back, a made-up page unit of 44 crops): on the GPU through the requests charspot 18.6 ms a crop and nar 39 with the
graphs, 23.4 and 47 by the plain pass, against 182 and 487 on the CPU, which the page's other work shares - the unit
read in 5.0 s and 3.2 s against 21.0 -, the requests 366 ms each with the graphs beside them and 419 with the plain
pass, against 296 with the reads on the CPU and 296 alone; the two rules in turn page by page on made-up spreads of
12-22 crops a unit, the graphs left off, half the processor taken by other work (2 x 16 pages): unit 0 16.6 s in all
against 21.2, the first bubble 24.9 s against 27.0, the pages 57.1 s against 55.1 (the requests 138-157 ms median
against 108-118: docs/DEVELOPMENT.md). Only where the start was short of room and went on all the
same (a setting forced a part onto the GPU, or nothing could go: `Plan.left` under `MARGIN_MIB`) does a copy without
graphs read with its CPU copy while a request runs, then with the GPU's again (both stay loaded, only the device of a
read changes): on a card past its memory the driver moves memory to and fro, and the plain pass's many small steps
wait at each of the translator's time slices (a crop on the GPU while PLaMo generated was once measured at 687 ms, both
readers, against 127 on the CPU). A copy with its graphs (`graphed`) stays on the GPU there too: a replay is one
launch. CPT's copy has no graphs: it reads as a copy without them does.

What the judgement stands on (`GpuFacts`, `gather`, `needs`):

* the card's capacity, its total memory as NVIDIA's driver library says it (`devices.nvml_memory_mib`, nothing
  loaded, no CUDA context made; where there is no NVML, not Windows, torch's own figure of the card once CUDA is up:
  `card_total`). None (no NVIDIA GPU, or no figure): nothing is judged, nothing asked;
* what the translation model needs (`translator_need`): what it was measured to add to the card's used memory, the
  server and all (`KNOWN_TRANSLATORS`, at the context its launch has, with the KV cache type and the window cache the
  engine's launch on the GPU has: `server_cache` - the window cache at its real size, once; measured with llama-server
  on 2026-12-02 too: Qwen 3,124 MiB at 16384 tokens, PLaMo 1,967 at 8192), else the size of its file and
  `UNKNOWN_SHARE` - TASlation's own model's need, nothing of other programs'. Nothing where it runs on the processor:
  ``translator_device`` "cpu", or a GPU the engine was found unable to use earlier in the session
  (`llama_server.gpu_unusable`: a launch on the GPU that ended during its start is served on the processor, and so is
  every later one; the judgement comes before the first start of a session, so this counts only when the window's
  judgement is made again, as by a command after it);
* where LaMa runs on the GPU, the tallest screen's height (`tall_screen`): its window grows with the lettering's size
  in pixels, and so with the frames the viewer's window gives (`LAMA_MIB`, `LAMA_TALL_MIB`).

Each judgement is said in numbers, in the log and in the analysis log's ``gpu`` line (`say_judgement`): the capacity,
each need, the context and the margin, what is left and short, the MiB short as each part goes to the processor in
turn, and the plan.

THROUGH GGML (`vulkan`): where torch has no GPU - the torch without CUDA of an installed package, or a computer with
another maker's card -, on Windows, charspot, nar and CPT may compute on the graphics card with the ggml DLLs of the
translation program, in helper processes (`taslation.ocr.ggml`; the device `VULKAN` of `DeviceModels`). They are
judged as above on the card's capacity - NVML's figure of an NVIDIA card, else what Vulkan says of the first card it
finds, a graphics card before an integrated GPU -, at figures of their own (`VULKAN_CHARSPOT_MIB` and on); where the
room is short they go to the processor in `TO_PROCESSOR`'s order, and nothing is asked. On a card
of another maker the translation model is counted and never moved, and never said to be short: the translation
program chooses its device there, as before. A reader goes there only after a check on this computer at the start
(`ggml.proof`): the same lines as the processor's copy, and faster; else it stays on the processor (`REFUSED`), each
reader for itself. LaMa and the layout model go the same way in a helper of their own, in the same judgement
(`VULKAN_LAMA_MIB`, `VULKAN_LAYOUT_MIB`), but their check comes behind the window's start (`ggml.pages`), and until
one passed it the page is read as without a GPU (`page_gpu`, `page_network`). Measured on a GeForce GTX 1660 Ti alone:
the project has not measured it on an AMD or Intel GPU.

The three readers' weights move without being read from disk again: the CPU's copy stays where it is loaded, the
GPU's is made from it (`DeviceModels.to`) and dropped only by the net or a release.
"""

from __future__ import annotations

import contextlib
import gc
import logging
import math
import sys
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Iterable, Iterator, TypeVar

from .. import torchdev

LOG = logging.getLogger(__name__)
MiB = 1024 * 1024
T = TypeVar("T")

SETTING_VALUES = ("auto", "cpu", "gpu")  # ``ocr_runs_on``
SHORT_VALUES = ("ask", "processor")  # ``gpu_short``: what a start that is short of GPU memory does

# What each part holds on the GPU at its peak, measured on a GTX 1660 Ti (6 GB, Windows, torch 2.14 cu126, 2026-11-19):
# this process's dedicated GPU memory as Windows counts it (CUDA context and library kernels included) and torch's
# reserved memory, each model alone, over the dataset's 214 pages, the 101 frames of the dev snapshots (1920x1032) and
# frames of 1904x1072, 2560x1440 and 3840x2160 (two pages scaled to the frame's height). The figures are those peaks
# and a fifth more, rounded up to 10 MiB, for the inputs not measured (LaMa's; the layout model has one input size).
# Measured again on 2026-11-28 as the card's used memory (NVML) rose with each load, the same card, torch 2.14.1: the
# context 70-77 MiB, the readers 311-418 (596-614 with their graphs), LaMa's weights 133-189 and a window 318-330 more
# at 658x512 to 815x512 (624 at the 768x768 px LaMa is scaled to at most on the GPU), the layout model 328-340: each
# at most its figure here but LaMa at a window larger than any met on a screen up to 1440 px. The figures are each
# part's own peak, added up as if all came at once - and they can: LaMa at 768x768, the layout model and the readers
# on three threads at once took 1,976 MiB of this process on the card (1,830 counted, LaMa's window past its figure).
# A page as the pipeline reads it took 1,153-1,397 (made-up spreads at 1920x1032, LaMa's windows at most 512x512),
# the translator 2,056-2,065 beside it: 1,304-1,508 MiB of the card left at the page's peak where the judgement of
# before, the same parts counted, found 690-762 left. So the sum stays the bound, the rounding alone taken off.
# The readers are counted at their measured peak with nothing added: their inputs are bounded (charspot's 256 cells
# of 16 px, nar's 324 patches of 14 px), so the largest crop's is the peak. Torch's reserved memory for them, measured
# again on 2026-11-22 over 509 crops of the dataset's pages for charspot and 206 for nar (each reader's own crops, as
# the pipeline cuts them) and 11 made-up crops of the largest sizes: charspot alone 110 MiB (124 once its cache was
# given back and the crops read again), both 410 (402 so) - their weights 328, a crop's work 35-38 MiB, the rest the
# allocator's blocks. Rounded up to 10 MiB: charspot 124, both 410 less charspot's 124.
CHARSPOT_MIB = 130
NAR_MIB = 290
# The readers' CUDA graphs beside them (`taslation.ocr.graphs`), counted with them where they capture them: their
# one pool, their outputs and inputs, and what the driver holds for them outside torch's memory, captured once as the
# copies are made and never grown by a replay. Measured on the GTX 1660 Ti (2026-11-27, torch 2.14.1 cu126, the card's
# used memory as NVML says it, the copies and plain passes of every shape captured on either side): charspot's 85
# graphs 261-268 MiB (108 of them torch's reserved memory, the rest the driver's), nar's one graph captured into the
# same pool after them nothing more (both 254-261 MiB; nar's alone, in a pool of its own, 96). Rounded up to 10 MiB.
READERS_GRAPHS_MIB = 270
# CPT on the GPU: what it adds to this process beside the other parts, measured on the GTX 1660 Ti (2026-11-30, torch
# 2.14.1 cu126, `tools/gpu_room_bench.py`: three rounds with every part on the GPU against three with CPT on the
# processor, the same made-up spreads of lettering over drawn and toned art, LaMa erasing on them): this process's
# dedicated GPU memory as Windows counts it 1,495-1,507 MiB against 1,059-1,065 at rest, 1,849-1,861 against 1,429 at
# the peak, torch's reserved memory 1,242 against 800 at the end and 1,596 against 1,166 at its peak - at most 442 MiB
# more, its weights' 423.2 (110,935,974 parameters in fp32, the tied embedding one tensor on the GPU too:
# `cpt.CptNet.to`) among them, the same in every round. Rounded up to 10 MiB, nothing added for inputs not measured:
# every crop is 196 patches and the decoder's slots are fixed, so any crop's peak is the largest. (It was counted at
# its weights and a quarter more, 530, before it was measured.) It is its own part (`CPT`), judged after the readers'
# graphs and before any part that is asked about (the module's docstring).
# That was manga-ocr-base-CPT-flex. manga-ocr-base-CPT, the third reader since, is the same network (the same
# 110,935,974 parameters as `cpt.from_ved` takes them from its file, its input always 196 patches) with lines of up to
# 298 characters, its decoder's slots 300 instead of 66:
# 20 MiB more on the GPU, as measured for the comparison of 2026-12-07 on the same card (`tools/ocr_knockout.py`, the
# GPU MiB of each reader alone: 490 against 470; docs/OFFLINE_VERIFICATION.md) and not measured again since. CPT-flex,
# where it is still the third reader (`config.third_reader`), is counted at the same figure: 20 MiB too many for it.
CPT_MIB = 470
# this process's CUDA context with the libraries the networks load there (Windows' dedicated memory less torch's
# reserved): 77 MiB bare, 99 with all of them (2026-11-19); 76 bare, 86 with the readers' and the layout model's
# (2026-11-22). The largest, rounded up to 10 MiB.
CONTEXT_MIB = 100
# LaMa: its weights (204 MiB reserved, 12 of kernels) and what the window takes while it is filled. The window is the
# frame's own pixels around the region, 512 px a side or more for a larger region, so it grows with the screen: at the
# largest window met, 336 MiB on the dev snapshots' frames (658x512) and 348 on 2560x1440 (815x512), 552 and 564 in
# all - `LAMA_MIB`, for screens up to `LAMA_SCREEN_PX` high (`tall_screen`); 588 on 3840x2160 (1188x512), 804 in all -
# `LAMA_TALL_MIB`, for a taller screen or one not known. What a window leaves idle in torch's cache is given back after
# it (`artwork.give_back_idle`): kept, the blocks of each window size piled up to 2.4 GB in a session.
LAMA_MIB = 680
LAMA_TALL_MIB = 970
LAMA_SCREEN_PX = 1440
# LaMa's peak on the GPU for a part of a given size, for an erase asked for in the region editor, which is run at the
# page's own resolution (`artwork.asked_in_editor`, `lama_peak_mib`): measured 2026-11-28 on the 6 GB card, a hole of a
# quarter of the part, 576 MiB at 768 x 768 and 1,456 at 1400 x 1400 - on a line, 197 MiB (the weights' 204 and their
# kernels, near enough) and 642 more a million pixels; a fifth added for sizes and shapes not measured.
LAMA_BASE_MIB = 197
LAMA_MPX_MIB = 642
LAMA_PEAK_SHARE = 1.2
# the layout model: its weights (175 MiB), blocks and kernels, 356 in all, the same on every frame (each page unit is
# scaled to 640 px square: 123 MiB while it runs, on every input measured; 346 reserved again on 2026-11-22 through
# whole pages, two-page frames of 1920x1032; with the readers 668 there and on 2560x1440, below the two figures'
# sum, 742: the allocator's blocks are shared; 328 and 340 MiB of the card's used memory as NVML says it on
# 2026-11-28, loaded and run on a two-page frame, the readers and LaMa loaded before it, five runs adding nothing). Its
# one input size was measured: the largest, 356, rounded up to 10 MiB, nothing added for inputs not measured.
LAYOUT_MIB = 360
# The translation models whole in video memory, at the context the app gives them (PLaMo its own 8192, the chat model
# ``translator_num_ctx``'s default 16384), by the KV cache type and whether the cache of the windowed layers is
# full-size, as the engine's launch has them (`llama_server.Launch.make`: q8_0 on a GPU of 6 GB or less, f16 above;
# the full window with ``translator_window_cache`` on, `server_cache`): what starting llama-server with the launch
# added to the card's used memory, rounded up to 10 MiB. Measured with the engine on the 6 GB card (2026-12-02):
# PLaMo Q4_K_M, q8_0, the full window and 256 MiB of prompts in RAM 1,967 MiB; Qwen3.5 4B Q4_K_M, q8_0, the full
# window 3,124 (it has no windowed layers: the same without). The process takes it all at its start, KV cache
# included, and it does not grow. The other caches are what loading the model under Ollama added (Ollama 0.40.16,
# three loads each, 2026-11-20: PLaMo 1933 with q8_0, 2009 with f16, 2229 with f16 and the full window), runner and
# all, kept until they are measured with the engine.
# (model id, ctx) -> {(KV cache type, full window): MiB added}
KNOWN_TRANSLATORS: dict[tuple[str, int], dict[tuple[str, bool], int]] = {
    ("taslation-plamo3-translate-2b", 8192): {("q8_0", True): 1970, ("q8_0", False): 1940,  # (q8_0 False: Ollama's)
                                               ("f16", False): 2010, ("f16", True): 2230},  # (Ollama's)
    ("qwen3.5:4b", 16384): {("q8_0", True): 3130, ("q8_0", False): 3130},
}
UNKNOWN_SHARE = 1.6  # a model at a context not measured: its file's size times this (the two measured need 1.1-1.2)
# What the judgement leaves free of the card's capacity at TASlation's counted peak (the module's docstring: what a
# fuller card does), measured on the 6 GB card (2026-11-22). FLOOR_MIB: what NVIDIA's driver keeps free of the card -
# with less left, it moves the memory of a process that is not computing just then into the computer's own (Ollama's
# runner while the OCR reads, the readers while the model translates), and that process pays for it at its next turn.
# Filling the card step by step, it began to with 337 to 484 MiB of NVML's free memory left, never with 527 or more;
# the highest, 484, rounded up. The margin is that floor alone: TASlation's own parts, counted at their peaks, never
# take the card past it. What other programs hold is not counted (their memory is the person's to manage, the owner's
# decision of 2026-11-30): it comes out of what is left above the floor and out of what the count holds beyond any
# measured peak - on the 6 GB card every part counted leaves 1,874 MiB, and the art spreads' peak, measured, left the
# card 1.2-1.3 GB free beside 0.8-1.0 GB of the desktop's (2026-11-30). (The margin also held, before, the most other
# programs' memory was seen to rise within 30 s after the start had read it - 220 MiB; nothing is read now, and that
# part went with it.)
FLOOR_MIB = 490
MARGIN_MIB = FLOOR_MIB  # left free of the card's capacity at the peak with everything the plan puts on the GPU there

# The readers on the graphics card through ggml's Vulkan backend (`taslation.ocr.ggml`), where torch has no GPU: what
# their helper processes take there. COUNTED, NOT MEASURED ON A CARD: the weights as ggml lays them out (charspot 42
# MiB, nar 104 as half floats, CPT 429) and the graphs' working memory (23 MiB in each of the two processes), read with
# ggml's processor backend in December 2026, some room for what the driver holds for them and rounded up to 10 MiB; and
# a second process's context, counted as this process's CUDA context is (the first one's is `CONTEXT_MIB` itself).
# `tools/ocr_ggml_bench.py` prints what an NVIDIA card's used memory rises by.
# The page's models there are MEASURED (GeForce GTX 1660 Ti, December 2026), what the card's used memory rose by, their
# helper process with it: LaMa 564 MiB at 768 x 768 px, the most a page read along is filled at (363 at 512 x 512, 242
# at 256 x 256), and the layout model 207 with its weights and graph, some 30 of the decoder's not among them.
VULKAN_LAMA_MIB = 570
VULKAN_LAYOUT_MIB = 240
VULKAN_CHARSPOT_MIB = 80
VULKAN_NAR_MIB = 160
VULKAN_CPT_MIB = 440
VULKAN = "vulkan"  # the device's name there, as "cuda" is torch's (`DeviceModels.to`)

# the parts (`Need.part`, `Plan.gpu`: READERS are charspot and nar, CPT the third reader), and the order they go to the
# processor in when the room is short: the least lost first (the module's docstring; docs/OFFLINE_VERIFICATION.md, "One
# judgement at the start", 2026-11-22); the first of them, those of `UNASKED`, without asking, after the readers'
# graphs (`judge`)
TRANSLATOR, READERS, CPT, LAMA, LAYOUT = "translator", "readers", "cpt", "lama", "layout"
TO_PROCESSOR = (CPT, READERS, LAMA, LAYOUT, TRANSLATOR)
UNASKED = (CPT,)

# why the session's plan is as it is (`Plan.why`)
ROOM, SHORT, PROCESSOR, NO_GPU = "room", "short", "processor", "no_gpu"
# why the readers are where they are (`Placement.why`)
SET, NO_CUDA, UNKNOWN, FAILED, NOT_ASKED = "set", "no_cuda", "unknown", "failed", "not_asked"
REFUSED = "refused"  # (through ggml: the check at the start found the card slower, or a line read otherwise there)


@dataclass(frozen=True)
class Placement:
    """Where charspot and nar run (`readers_placement`), or CPT (`cpt_placement`): *device* "gpu" or "cpu", *why*
    (`ROOM`, `PROCESSOR`, `SET`, ...), *room* the MiB the plan found left at the peak (None where it did not measure),
    *error* the failure's type name (`FAILED`)."""

    device: str
    why: str
    room: int | None = None
    error: str = ""


@dataclass(frozen=True)
class GpuFacts:
    """What the judgement reads of the card: its *total* memory in MiB, its capacity - nothing of the moment.
    *readers_only*: the figure is TASlation's own models' alone (the readers', the page's), a card NVIDIA's library does
    not know and torch does not compute on, as Vulkan says it: the translation model's place there stays the
    translation program's own choice, and a card too small for it alone is not said to be short."""

    total: int
    readers_only: bool = False


@dataclass(frozen=True)
class Need:
    """A part the settings put on the GPU (*part*: `TRANSLATOR`, `READERS`, `CPT`, `LAMA`, `LAYOUT`), its *mib* there
    at its peak, whether a setting *fixed* it there (never sent to the processor for the room), and the *extra* of
    *mib* it can do without and stay there (the readers' CUDA graphs: `judge` leaves it off, unasked, where the room
    is short with it). *unasked*: a part that goes to the processor for the room without asking, as those of `UNASKED`
    do (the readers through ggml: no session had them on the GPU before)."""

    part: str
    mib: int
    fixed: bool = False
    extra: int = 0
    unasked: bool = False

    def bare(self) -> "Need":
        """The need without its *extra*."""
        return Need(self.part, self.mib - self.extra, self.fixed, unasked=self.unasked) if self.extra else self


@dataclass(frozen=True)
class Plan:
    """The session's placement: the parts on the GPU (*gpu*), those the room sent to the processor (*cpu*, in
    `TO_PROCESSOR`'s order: CPT among them where it went there unasked, `UNASKED`), the MiB the start was *short* by
    with every part the settings put on the GPU there but those that went unasked (0: enough), the MiB *left* at the
    peak with *gpu* there (None: not measured), *why* (`ROOM`, `SHORT`, `PROCESSOR`, `NO_GPU`), the parts that *could*
    go to the processor when asked (not fixed by a setting, in that order), whether a setting *forced* a part onto the
    GPU (``ocr_runs_on`` "gpu", ``translator_device`` "gpu"), and whether the readers on the GPU replay
    their CUDA *graphs* (`taslation.ocr.graphs`: False where the room was short with them - the needs' *extra* - and
    everything else was judged without them)."""

    gpu: tuple[str, ...] = ()
    cpu: tuple[str, ...] = ()
    short: int = 0
    left: int | None = None
    why: str = ROOM
    could: tuple[str, ...] = ()
    forced: bool = False
    graphs: bool = True

    @property
    def asks(self) -> bool:
        """Whether the start asks (`ui.dialogs.gpu_short`): short, nothing sent to the processor by an answer yet
        (`SHORT`: what went unasked aside), something that could go, and no setting that forced a part onto the GPU
        (the person took the GPU into their own hands: the start goes on as the settings say, and the System page says
        by how much it is short)."""
        return self.short > 0 and self.why == SHORT and bool(self.could) and not self.forced


def left_at_peak(facts: GpuFacts, needs: Iterable[Need]) -> int:
    """THE JUDGEMENT's number: the MiB of the card's capacity left at TASlation's peak with *needs* on the GPU - the
    total, less every need and, with a part of this process's there, its CUDA context."""
    needs = list(needs)
    context = CONTEXT_MIB if any(n.part != TRANSLATOR for n in needs) else 0
    return facts.total - sum(n.mib for n in needs) - context


def short_by(facts: GpuFacts, needs: Iterable[Need]) -> int:
    """The MiB the card is short by with *needs* on the GPU (`left_at_peak` below `MARGIN_MIB`); 0: enough."""
    return max(0, MARGIN_MIB - left_at_peak(facts, needs))


def judge(facts: GpuFacts | None, needs: Iterable[Need], choice: str = "ask") -> Plan:
    """The plan for *needs* on *facts*: everything on the GPU when it is enough; short, as it is (`SHORT`, which
    `Plan.asks` about where no setting forced a part there) unless *choice* is "processor" - then the parts in
    `TO_PROCESSOR`'s order that are not fixed go to the processor, one by one, until the rest is enough or none is left
    (`PROCESSOR`). Before any of that, nothing asked: short with the needs' *extra* (the readers' CUDA graphs), they are
    left off and the rest judged without them (`Plan.graphs` False) - the readers stay on the GPU without their graphs
    rather than move -; still short with the parts of `UNASKED` (CPT; then those whose need says `Need.unasked`)
    there, those not fixed go to the processor (*cpu*), the graphs kept after all where the rest has room for them
    then, and the rest is judged without them (the MiB *short* by and what *could* go are the rest's). Where parts went
    to the processor after all, the graphs are kept if the rest has room for them there. Without facts (no NVIDIA
    GPU, no other for the readers): as the settings say, nothing judged
    (`NO_GPU`)."""
    needs = list(needs)
    forced = any(n.fixed for n in needs)
    if facts is None:
        return Plan(tuple(n.part for n in needs), why=NO_GPU, forced=forced)
    full, graphs = needs, True
    if any(n.extra for n in needs) and short_by(facts, needs):
        needs, graphs = [n.bare() for n in needs], False
    moved: list[str] = []
    unasked = [p for p in TO_PROCESSOR if p in UNASKED or any(n.part == p and n.unasked for n in needs)]
    for part in unasked:  # (CPT: on the processor, as every session read with it before it had a place on the GPU)
        if short_by(facts, needs) and any(n.part == part and not n.fixed for n in needs):
            needs = [n for n in needs if n.part != part]
            moved.append(part)
    if moved and not graphs:
        kept = [n for n in full if n.part not in moved]
        if not short_by(facts, kept):
            needs, graphs = kept, True
    could = tuple(p for p in TO_PROCESSOR if p not in moved and any(n.part == p and not n.fixed for n in needs))
    short = 0 if facts.readers_only and all(n.part == TRANSLATOR for n in needs) else short_by(facts, needs)
    if not short or choice != "processor" or not could:
        return Plan(tuple(n.part for n in needs), tuple(moved), short, left_at_peak(facts, needs),
                    SHORT if short else ROOM, could, forced, graphs)
    for part in could:
        needs = [n for n in needs if n.part != part]
        moved.append(part)
        if not short_by(facts, needs):
            break
    kept = [n for n in full if n.part not in moved]
    if not graphs and any(n.extra for n in kept) and not short_by(facts, kept):
        needs, graphs = kept, True
    return Plan(tuple(n.part for n in needs), tuple(moved), short, left_at_peak(facts, needs), PROCESSOR, could,
                forced, graphs)


def make_plan(settings: Any, choice: str = "ask", cuda: bool | None = None,
              facts: Callable[[Any], GpuFacts | None] | None = None) -> Plan:
    """`judge` on the card's capacity (`gather`) and the needs of *settings* (`needs`), said in numbers
    (`say_judgement`); without a figure of the card (no NVIDIA GPU) nothing is judged (`NO_GPU`)."""
    found = (facts or gather)(settings)
    if found is None:
        return Plan(why=NO_GPU)
    wanted = _room_for_checked(found, needs(settings, cuda), cuda)
    plan = judge(found, wanted, choice)
    say_judgement(found, wanted, plan, choice)
    return plan


def _room_for_checked(facts: GpuFacts, wanted: list[Need], cuda: bool | None) -> list[Need]:
    """*wanted*, where Apple silicon's GPU (torch's MPS, no CUDA) counts LaMa and the layout model by a pass of this
    Mac's own check of each (`page_models_on_gpu`, `taslation.mpscheck`), with each of them kept only where the rest
    is not short with it: a pass never makes the start short, never brings the start's box, never sends a part that
    was on the GPU before it to the processor (`TO_PROCESSOR` would send CPT and the readers before them). The layout
    model leaves first (on "auto" it runs beside an erase at once alone), then LaMa - which then fills after the page
    is shown, as without a pass (`render.artwork.on_apple_gpu`: not in the plan's *gpu*). Said in the log. Everywhere
    else (CUDA, the experimental Intel and AMD GPUs, no GPU), *wanted* as it is: the rule as ever."""
    gated = [part for part in (LAYOUT, LAMA) if any(n.part == part for n in wanted)]
    if not gated or not short_by(facts, wanted):
        return wanted
    if cuda is None:
        from ..render.artwork import has_cuda

        cuda = has_cuda()
    if cuda or not torchdev.mps():
        return wanted
    for part in gated:
        LOG.info("Apple silicon's GPU (experimental): %s passed this Mac's check there, but the start would be short "
                 "by %d MiB with it: on the processor", "LaMa" if part == LAMA else "the layout model",
                 short_by(facts, wanted))
        wanted = [n for n in wanted if n.part != part]
        if not short_by(facts, wanted):
            break
    return wanted


def short_after(facts: GpuFacts, needs: Iterable[Need]) -> list[tuple[str, int]]:
    """The MiB the card is short by as each part goes to the processor in turn, whether a setting fixed it or not: the
    readers' graphs first ("graphs"), then the parts of *needs* in `TO_PROCESSOR`'s order, each with those before it
    gone - what a judgement says of the card beside its plan."""
    left = [n.bare() for n in needs]
    out = [("graphs", short_by(facts, left))] if any(n.extra for n in needs) else []
    for part in TO_PROCESSOR:
        if any(n.part == part for n in left):
            left = [n for n in left if n.part != part]
            out.append((part, short_by(facts, left)))
    return out


def say_judgement(facts: GpuFacts, needs: Iterable[Need], plan: Plan, choice: str = "ask") -> str:
    """A judgement said in numbers, in the log and in the analysis log's ``gpu`` line (no model's or other program's
    name): the card's capacity, each need with its extra (the readers' graphs) and whether a setting fixed it, the
    context and the margin, what is left at the peak and short with everything, the MiB short as each part goes to
    the processor in turn (`short_after`), and the plan - so that two starts that judged otherwise can be told apart by
    the line alone (another card, LaMa's tall figure, the window cache, a setting). The log's line, as said."""
    from .. import analysis

    needs = list(needs)
    context = CONTEXT_MIB if any(n.part != TRANSLATOR for n in needs) else 0
    left, short, steps = left_at_peak(facts, needs), short_by(facts, needs), short_after(facts, needs)
    parts = ", ".join(f"{n.part} {n.mib}" + (f" (graphs {n.extra})" if n.extra else "") + (" fixed" if n.fixed else "")
                      for n in needs) or "none"
    said = ("the GPU at the judgement: capacity %d MiB; needs %s, the context %d, the margin %d; left %d MiB at the "
            "peak, short by %d; short with each part on the processor in turn: %s; the plan: %s on the GPU, %s on the "
            "processor (%s, graphs %s, %s MiB left)" % (
                facts.total, parts, context, MARGIN_MIB, left, short,
                ", ".join(f"{step} {mib}" for step, mib in steps) or "none", ", ".join(plan.gpu) or "nothing",
                ", ".join(plan.cpu) or "nothing", plan.why, "kept" if plan.graphs else "off",
                "?" if plan.left is None else plan.left))
    LOG.info("%s", said)
    analysis.write({"type": "gpu", "capacity": facts.total, "needs": [[n.part, n.mib] for n in needs],
                    "graphs_mib": sum(n.extra for n in needs), "fixed": [n.part for n in needs if n.fixed],
                    "context": context, "margin": MARGIN_MIB, "left": left, "short": short,
                    "short_after": [[step, mib] for step, mib in steps], "gpu": list(plan.gpu), "cpu": list(plan.cpu),
                    "why": plan.why, "graphs": plan.graphs, "plan_short": plan.short, "plan_left": plan.left,
                    "choice": choice})
    return said


# ------------------------------------------------------------------ the session's plan
_plan: Plan | None = None
_failed: dict[str, str] = {}  # part -> the type name of its failure on the GPU this session (`failed`)
# LAMA and LAYOUT on a GPU through ggml (`ggml.pages`): their networks in force, and those that passed their check
_page_nets: dict[str, Any] = {}
_page_passed: set[str] = set()
_plan_lock = threading.Lock()
# the third reader's folder name as the session's readers loaded it (`readers.Readers`: manga-ocr-base-CPT, or CPT-flex
# where an earlier version left it and the new one is not there yet), the name the part `CPT` goes by
# (`devices.parts_text`); "" before they load
_third = ""


def third_loaded(name: str | None = None) -> str:
    """The third reader's folder name this session ("" before the readers load); with *name*, that one from now on."""
    global _third
    if name is not None:
        _third = str(name)
    return _third


def settle(plan: Plan) -> Plan:
    """*plan* is the session's from now on (the window's start; `plan_for`). Said in the log, numbers only."""
    global _plan
    with _plan_lock:
        _plan = plan
    LOG.info("the GPU for this session: %s on the GPU, %s on the processor for the room (%s); short by %s MiB at the "
             "start, %s MiB left at the peak%s", ", ".join(plan.gpu) or "nothing", ", ".join(plan.cpu) or "nothing",
             plan.why, plan.short, "?" if plan.left is None else plan.left,
             "" if plan.graphs or READERS not in plan.gpu else "; the readers without their CUDA graphs for the room")
    return plan


def session() -> Plan | None:
    """The session's plan, None before one was made."""
    return _plan


def plan_for(settings: Any) -> Plan:
    """The session's plan; where none was made yet (a command, a tool: nothing can ask), made now from *settings*
    as "Start on the processor" makes it (`make_plan` with "processor") and settled."""
    with _plan_lock:
        plan = _plan
    if plan is None:
        try:
            plan = make_plan(settings, "processor")
        except Exception as e:  # noqa: BLE001 - nothing to judge on: as the settings say
            LOG.info("the GPU's room could not be judged (%s): as the settings say", type(e).__name__)
            plan = Plan(why=NO_GPU)
        settle(plan)
    return plan


def reset() -> None:
    """No plan and no failure, no request ended, no third reader loaded (a new session in the same process: the
    tests)."""
    global _plan, _translated_at, _third
    with _plan_lock:
        _plan = None
        _failed.clear()
        _page_nets.clear()
        _page_passed.clear()
    _translated_at = None
    _third = ""


def failed(part: str, why: str) -> None:
    """THE NET: *part*'s work failed on the GPU (*why*, the type name): it is on the processor for the rest of the
    session (`on_gpu`), and the System page says so."""
    with _plan_lock:
        if part in _failed:
            return
        _failed[part] = why or "RuntimeError"
        network = _page_nets.pop(part, None)
    if network is not None:
        network.close()
    LOG.info("the %s failed on the GPU (%s): on the processor for the rest of the session", part, why)


def failure(part: str) -> str:
    """The type name of *part*'s failure on the GPU this session, "" for none."""
    return _failed.get(part, "")


def hold_page(part: str, network: Any) -> None:
    """*part* (`LAMA`, `LAYOUT`) runs on the GPU through ggml from now on, by *network* (`ggml.client.Network`): it
    passed its check on this computer (`ggml.pages`)."""
    with _plan_lock:
        _page_nets[part] = network
        _page_passed.add(part)


def page_gpu(part: str) -> bool:
    """THE ONE ANSWER to whether this session has a GPU for *part* (`LAMA`, `LAYOUT`) where torch has none: through
    ggml, once it passed its check. Every rule that asks torch for a GPU for the page's models asks this beside it
    (`artwork.runs_here`, `ArtEraser.mends`, `budget.seconds_now`, `devices.stage_devices`), so that "auto" goes as on
    a computer with an NVIDIA GPU. It stays so after a failure there, as a computer's CUDA does: the part then runs on
    the processor (`page_network`)."""
    return part in _page_passed


def page_network(part: str) -> Any:
    """*part*'s network on the GPU through ggml while it is in force there, else None."""
    return _page_nets.get(part) if on_gpu(part) else None


def on_gpu(part: str) -> bool:
    """Whether *part* (`LAMA`, `LAYOUT`) may run on the GPU this session: not after a failure there (`failed`), and
    only where the session's plan has it there - without a plan (a test, a part made before one), as the settings
    say. (Torch's CUDA is the caller's to ask.)"""
    if part in _failed:
        return False
    plan = _plan
    return plan is None or plan.why == NO_GPU or part in plan.gpu


def graphs_on() -> bool:
    """Whether the readers' copies on the GPU capture their CUDA graphs (`taslation.ocr.graphs.wanted`): as the
    session's plan says (`Plan.graphs`); without a plan (a test, a tool's own readers), yes."""
    plan = _plan
    return plan is None or plan.graphs


PLAIN_BESIDE = True  # (a tool's switch: False reads every copy without graphs on the CPU through a request, as before)


def plain_beside_requests() -> bool:
    """Whether a reader's GPU copy without its CUDA graphs reads on the GPU while a request to the translation model is
    under way (`DeviceModels.run`): yes where the session's plan has room for what it put on the GPU (`Plan.left` at
    least `MARGIN_MIB`, the graphs left off for the room or not; without a plan, or nothing judged, yes) - the plain
    pass needs no memory beyond the copy's own, counted in its need; no where the start was short and went on all the
    same (a setting forced a part onto the GPU, or nothing could go to the processor), where the driver moves memory
    and the plain pass's many launches wait for the translator's time slices: it reads on the CPU meanwhile, as
    before."""
    if not PLAIN_BESIDE:
        return False
    plan = _plan
    return plan is None or plan.why == NO_GPU or plan.left is None or plan.left >= MARGIN_MIB


def translator_on_processor() -> bool:
    """Whether the translation model runs on the processor for the session: the session's plan sent it there, or the
    engine was found unable to use the GPU (`llama_server.gpu_unusable`). `taslation.translate.models.on_gpu` then
    gives its launches the processor."""
    from ..llama_server import gpu_unusable

    plan = _plan
    return (plan is not None and TRANSLATOR in plan.cpu) or gpu_unusable() is not None


def readers_placement(settings: Any, cuda: bool | None = None) -> Placement:
    """Where charspot and nar of *settings* run now: on the CPU after a failure this session (`FAILED`), as
    ``ocr_runs_on`` "cpu" or "gpu" says (`SET`; no CUDA: `NO_CUDA`), else as the session's plan has them (`plan_for`:
    `ROOM`, `PROCESSOR`); on the CPU where the plan could not judge (CUDA but no figures of the card's memory) or did
    not count them (set by hand at the start), `UNKNOWN`, until the next start."""
    return _placement(READERS, settings, cuda)


def cpt_placement(settings: Any, cuda: bool | None = None) -> Placement:
    """Where CPT of *settings* runs now, by the same rules as `readers_placement` with its own part (`CPT`): its own
    failure on the GPU (`FAILED`), ``ocr_runs_on`` as for the others (`SET`), the session's plan (`ROOM`; `PROCESSOR`
    where the start was short with it there, unasked or by the answer), `UNKNOWN` where the plan did not count it."""
    return _placement(CPT, settings, cuda)


def vulkan(settings: Any, cuda: bool | None = None) -> Any:
    """The GPU TASlation's models may use through ggml's Vulkan backend (`ggml.client.device`: a `ggml.lib.Device`),
    None without one or where torch has a GPU (*cuda*: `artwork.has_cuda` when None; Apple silicon's), which is always
    theirs then. Asked for once a session: a helper process is started for it."""
    from .ggml import client

    if not client.possible(settings):
        return None
    if cuda is None:
        from ..render.artwork import has_cuda

        cuda = has_cuda()
    return None if cuda or torchdev.mps() else client.device(settings)


def gpu_device() -> str:
    """The device "the GPU" is for a reader (`DeviceModels.to`): `VULKAN` where one was found for them through ggml
    (`vulkan`: torch has none then), else torch's (`torchdev.gpu_device`)."""
    from .ggml import client

    return VULKAN if client.found() is not None else torchdev.gpu_device()


def _placement(part: str, settings: Any, cuda: bool | None) -> Placement:
    if part in _failed:
        return Placement("cpu", FAILED, error=_failed[part])
    setting = str(getattr(settings, "ocr_runs_on", "auto") or "auto")
    if setting == "cpu":
        return Placement("cpu", SET)
    if cuda is None:
        from ..render.artwork import has_cuda

        cuda = has_cuda()
    # (Apple silicon's GPU: the readers on the start's check, `torchdev.MPS_PARTS`; a GPU through ggml: `vulkan`)
    if not cuda and not torchdev.mps() and vulkan(settings, cuda) is None:
        return Placement("cpu", NO_CUDA)
    if setting == "gpu":
        return Placement("gpu", SET)
    plan = plan_for(settings)
    if plan.why == NO_GPU:
        return Placement("cpu", UNKNOWN)
    if part in plan.gpu:
        return Placement("gpu", ROOM, plan.left)
    if part in plan.cpu:
        return Placement("cpu", PROCESSOR, plan.left)
    return Placement("cpu", UNKNOWN)


# ------------------------------------------------------------------ the needs and the facts
def readers_need(settings: Any) -> int:
    """What charspot and nar need on the GPU, in MiB, by the readers installed, their CUDA graphs with them
    (`readers_graphs`); CPT is a part of its own (`CPT_MIB`)."""
    from .readers import missing_readers

    return CHARSPOT_MIB + (0 if missing_readers(settings.models_dir) else NAR_MIB) + readers_graphs(settings)


def readers_graphs(settings: Any = None) -> int:
    """Of `readers_need`, the MiB of the readers' CUDA graphs (`taslation.ocr.graphs`, `READERS_GRAPHS_MIB`: nar's
    in charspot's pool take nothing more; 0 where none are captured, ``graphs.ENABLED`` off or an experimental GPU:
    the Intel GPU and Apple silicon's have no CUDA graphs, and on the AMD GPU none are captured, `graphs.wanted` -
    `torchdev.experimental`, `torchdev.mps`)."""
    from . import graphs

    return READERS_GRAPHS_MIB if graphs.ENABLED and not torchdev.experimental() and not torchdev.mps() else 0


def translator_device(settings: Any) -> str:
    """The setting ``translator_device`` of *settings*: "" (the judgement decides), "gpu" or "cpu"."""
    value = str(getattr(settings, "translator_device", "") or "").strip().lower()
    return value if value in ("gpu", "cpu") else ""


def room_for_page_models(settings: Any) -> bool:
    """Whether the start's judgement would put the layout model and LaMa on a GPU through ggml were every model of
    *settings* installed: what an installed package's setup window asks before it offers the two
    (`taslation.package_setup`; a package's torch has no GPU, so torch is not asked). The GPU is asked for once a
    session, by a helper process (`ggml.client.device`)."""
    from .ggml import client

    if (getattr(settings, "erase_mode", "fill") != "fill" or getattr(settings, "art_erase", "auto") == "off"
            or getattr(settings, "detect_model", "auto") == "off"):
        return False
    found = client.device(settings)
    if found is None:
        return False
    total = card_total()
    facts = GpuFacts(total) if total is not None else GpuFacts(found.total_mib, readers_only=True)
    plan = judge(facts, needs(settings, cuda=False, installed=True), "processor")
    return LAMA in plan.gpu and LAYOUT in plan.gpu


def join_page_models(settings: Any) -> bool:
    """The layout model and LaMa, downloaded during the session, taken into its plan where they fit beside every part
    that is on the GPU now; whether they are. Else they come with the next start's judgement."""
    plan = session()
    facts = gather(settings)
    if plan is None or facts is None or LAMA in plan.gpu or LAYOUT in plan.gpu:
        return False
    wider = judge(facts, needs(settings), "processor")
    if not {*plan.gpu, LAMA, LAYOUT} <= set(wider.gpu):
        return False
    settle(wider)
    return True


def needs(settings: Any, cuda: bool | None = None, installed: bool = False) -> list[Need]:
    """What *settings* put on the GPU (`Need`s): the translation model unless ``translator_device`` is "cpu" (fixed
    with "gpu") or the engine was found unable to use the GPU this session (`llama_server.gpu_unusable`: it runs on the
    processor), and where torch has CUDA (*cuda*: `artwork.has_cuda` when None) charspot and nar unless
    ``ocr_runs_on`` is "cpu" (fixed with "gpu"; their CUDA graphs the need's *extra*) and CPT beside them where all
    three are installed (`CPT_MIB`; the same setting), LaMa and the layout model where the pipeline runs them
    (`page_models_on_gpu`). Nothing is asked or started. On an experimental GPU, the Intel GPU or the AMD GPU
    (`torchdev.experimental`), the translation model is counted as fixed: its Vulkan build may compute on the same
    card, but where it runs stays the translation program's own choice, as on a computer without an NVIDIA GPU - the
    room never moves it there. On Apple silicon's GPU (`torchdev.mps`: torch's MPS) the readers and CPT are counted as
    on CUDA, without graphs, LaMa and the layout model only where they will be there - a pass of this Mac's own check
    of each remembered before the session (`mpscheck.passed`, `page_models_on_gpu`) -, and the translation model, on
    Metal (`llama_server.KIND_METAL`), is counted and placed as on an NVIDIA card: the GPU computes in the computer's
    memory, one pool for all of them (`card_total`). The figures were measured on CUDA: on MPS they stand in for what
    was never measured there. Where torch has no GPU and they may use one through ggml (`vulkan`), the
    readers, CPT and the page's models are counted at their figures there (`VULKAN_LAMA_MIB` and on), all unasked; the
    translation model is judged beside them on an NVIDIA card as ever, and fixed on another maker's. *installed*: there,
    every model counted as if its files were there (`room_for_page_models`)."""
    out: list[Need] = []
    if cuda is None:
        from ..render.artwork import has_cuda

        cuda = has_cuda()
    through_ggml = vulkan(settings, cuda)
    device = translator_device(settings)
    if device != "cpu":
        need = _translator_need(settings)
        if need:
            own = torchdev.experimental() or (through_ggml is not None and card_total() is None)
            out.append(Need(TRANSLATOR, int(need), fixed=device == "gpu" or own))
    if through_ggml is not None:
        from .readers import missing_readers

        setting = str(getattr(settings, "ocr_runs_on", "auto") or "auto")
        if setting != "cpu":
            fixed = setting == "gpu"
            # (charspot reads alone: one process, one network)
            alone = not installed and bool(missing_readers(settings.models_dir))
            out.append(Need(READERS, VULKAN_CHARSPOT_MIB + (0 if alone else VULKAN_NAR_MIB + CONTEXT_MIB), fixed,
                            unasked=True))
            if not alone:
                out.append(Need(CPT, VULKAN_CPT_MIB, fixed))
        # (as with CUDA; each only after its check: `page_gpu`)
        lama, layout = (True, True) if installed else page_models_on_gpu(settings)
        if lama:
            out.append(Need(LAMA, VULKAN_LAMA_MIB, unasked=True))
        if layout:
            out.append(Need(LAYOUT, VULKAN_LAYOUT_MIB, unasked=True))
        return out
    if not cuda and not torchdev.mps():
        return out
    setting = str(getattr(settings, "ocr_runs_on", "auto") or "auto")
    if setting != "cpu":
        from .readers import missing_readers

        out.append(Need(READERS, readers_need(settings), fixed=setting == "gpu", extra=readers_graphs(settings)))
        if not missing_readers(settings.models_dir):  # (without the other two, charspot reads alone)
            out.append(Need(CPT, CPT_MIB, fixed=setting == "gpu"))
    # (Apple silicon's GPU, no CUDA: LaMa and the layout model only after this Mac's own check of each: `mpscheck`)
    lama, layout = page_models_on_gpu(settings) if cuda else page_models_on_gpu(settings, cuda=False)
    if lama:
        out.append(Need(LAMA, LAMA_TALL_MIB if tall_screen() else LAMA_MIB))
    if layout:
        out.append(Need(LAYOUT, LAYOUT_MIB))
    return out


def gather(settings: Any = None) -> GpuFacts | None:
    """What the judgement reads of the card (the module's docstring): its capacity (`card_total`); None when it cannot
    be read (no NVIDIA GPU, and none the readers of *settings* may use through ggml: `vulkan`)."""
    total = card_total()
    if total is None and settings is not None:
        found = vulkan(settings)  # (another maker's card, which the readers may use through ggml: as Vulkan says it)
        return GpuFacts(found.total_mib, readers_only=True) if found is not None and found.total_mib else None
    return None if total is None else GpuFacts(total)


def server_cache(settings: Any) -> tuple[str, bool]:
    """The KV cache type and whether the window cache is full-size of the engine's launch on the GPU for *settings*
    (`llama_server.default_kv_cache`: q8_0 on a GPU of 6 GB or less, f16 above, q8_0 for the Vulkan and Metal builds -
    `translate.models.engine_kind`; the full window unless ``translator_window_cache`` is "off")."""
    from ..llama_server import default_kv_cache
    from ..translate.models import engine_kind

    full = str(getattr(settings, "translator_window_cache", "auto") or "auto").strip().lower() != "off"
    return default_kv_cache(True, engine_kind(settings)), full


def known_translator(name: str, num_ctx: int, cache: tuple[str, bool]) -> int | None:
    """The MiB measured for the model *name* at *num_ctx* with *cache* (KV type, full window; a KV type not measured
    counts as the model's largest); None for a model or a context not measured."""
    table = KNOWN_TRANSLATORS.get((name, int(num_ctx)))
    if not table:
        return None
    kv, full = cache
    return table.get((kv, bool(full))) or max(table.values())


def tall_screen() -> bool:
    """Whether the tallest screen on the desktop is taller than `LAMA_SCREEN_PX` (`devices.screen_height_px`), or its
    height cannot be read: the frames LaMa's windows come from are as tall as the viewer's window."""
    from ..devices import screen_height_px

    height = screen_height_px()
    return height is None or height > LAMA_SCREEN_PX


def lama_peak_mib(px: int) -> int:
    """LaMa's peak on the GPU, weights and all, in MiB, run on a part of *px* pixels as it is (`LAMA_BASE_MIB`,
    `LAMA_MPX_MIB`, `LAMA_PEAK_SHARE`), rounded up to 10 MiB."""
    mib = LAMA_PEAK_SHARE * (LAMA_BASE_MIB + LAMA_MPX_MIB * px / 1_000_000)
    return int(math.ceil(mib / 10) * 10)


def lama_room_mib() -> int:
    """The MiB of the GPU LaMa may take at its peak this session, for an erase the region editor asks for at the
    page's own resolution (`artwork.ArtEraser._full`): what the judgement at the start counted it at (`LAMA_MIB`, or
    `LAMA_TALL_MIB`, as `needs` counts it) and what the session's plan left at the peak above `MARGIN_MIB` with
    everything it put on the GPU (`Plan.left`) - the one rule of the card's memory, nothing of the moment read. Where no
    plan put LaMa on the GPU or none measured what is left (a test, a tool), what it was counted at alone."""
    counted = VULKAN_LAMA_MIB if page_gpu(LAMA) else LAMA_TALL_MIB if tall_screen() else LAMA_MIB
    plan = _plan
    if plan is None or LAMA not in plan.gpu or plan.left is None:
        return counted
    return counted + max(0, plan.left - MARGIN_MIB)


def card_total() -> int | None:
    """The first GPU's total memory in MiB, its capacity: NVML (`devices.nvml_memory_mib`); where there is none, torch's
    figure of the card once CUDA is in use (the card's own where the driver is not Windows'). None when neither
    answers. Where the page's models run on an experimental GPU (`torchdev.experimental`: the Intel GPU, asked only
    with torch's XPU build installed, or the AMD GPU, only with AMD's ROCm build - builds no NVIDIA computer gets from
    the installer), that GPU's memory in all as torch says it (`torchdev.total_mib`) instead: it is the card they would
    share (NVML knows no AMD card). On a Mac with Apple silicon, first of all, the capacity its GPU is counted at
    (`applegpu.capacity_mib`: the smaller of Metal's working set and two thirds of the computer's memory), whether
    torch's MPS takes the readers or not - the translation model on Metal is judged on it as on an NVIDIA card."""
    from .. import applegpu
    from ..devices import nvml_memory_mib

    apple = applegpu.capacity_mib()
    if apple is not None:
        return apple
    if torchdev.experimental():
        return torchdev.total_mib() or None
    found = nvml_memory_mib()
    if found:
        return found
    torch = sys.modules.get("torch")
    if torch is None or sys.platform == "win32":
        return None
    try:
        _free, total = torch.cuda.mem_get_info()
    except Exception:  # noqa: BLE001 - no CUDA after all
        return None
    return int(total // MiB)


def translator_need(settings: Any) -> int | None:
    """What the translation model of *settings* needs on the GPU at the peak, in MiB; None for a need not known (the
    module's docstring). Nothing is asked or started: the figures measured for the engine's launch (`KNOWN_TRANSLATORS`,
    `server_cache`), else the model file's size and `UNKNOWN_SHARE`."""
    return _translator_need(settings)


def _translator_need(settings: Any, cache: tuple[str, bool] | None = None) -> int | None:
    """`translator_need`, the model counted with *cache* (KV type, full window; `server_cache` when None): 0 on the
    processor (``translator_device`` "cpu", or a GPU the engine was found unable to use this session:
    `llama_server.gpu_unusable`)."""
    from ..llama_server import gpu_unusable
    from ..translate.models import by_id, model_for_language, wanted_name

    if translator_device(settings) == "cpu" or gpu_unusable() is not None:
        return 0  # (the processor only)
    try:
        model = by_id(wanted_name(settings.translator_model, settings.target_language))
        model = model or model_for_language(settings.target_language)
        num_ctx = model.ctx
        if model.chat:
            num_ctx = int(getattr(settings, "translator_num_ctx", 0) or 0) or model.ctx
    except (ValueError, AttributeError, TypeError):
        return None
    measured = known_translator(model.id, num_ctx, server_cache(settings) if cache is None else cache)
    if measured:
        return measured
    return round(model.size_bytes / MiB * UNKNOWN_SHARE) if model.size_bytes else None


def page_models_on_gpu(settings: Any, cuda: bool = True) -> tuple[bool, bool]:
    """Whether LaMa and the layout model of *settings* run on the GPU, by the pipeline's own rules (`artwork.available`
    on a computer with CUDA, *cuda*; the layout model with "on", or with "auto" where LaMa runs). Without CUDA - on
    Apple silicon's GPU (`torchdev.mps`) - each only where this Mac's own check of it there passed before the session
    (`mpscheck.passed`), the layout model on "auto" only beside LaMa there (LaMa on the processor erases after the
    page is shown, without it)."""
    from .. import mpscheck
    from ..detect import layout
    from ..render import artwork

    models_dir = settings.models_dir
    lama_gpu = cuda or mpscheck.passed(mpscheck.LAMA)
    lama = getattr(settings, "erase_mode", "fill") == "fill" and artwork.available(
        models_dir, getattr(settings, "art_erase", "auto"), cuda=lama_gpu)
    wanted = getattr(settings, "detect_model", "auto")
    model = (wanted == "on" or (wanted == "auto" and lama)) and layout.available(models_dir)
    return lama and lama_gpu, model and (cuda or mpscheck.passed(mpscheck.LAYOUT))


# ------------------------------------------------------------------ the networks on a device
def device_copy(module: Any, device: str, memory_format: Any = None) -> Any:
    """A copy of the torch *module* with its tensors on *device*, the bits as they are (no float is recomputed); the
    CPU's tensors are left where they are, and are not copied on the CPU first. *memory_format*: that of its 4-D
    weights there."""
    import copy

    import torch

    memo: dict[int, Any] = {}
    for p in module.parameters():
        data = p.detach().to(device)
        if memory_format is not None and data.dim() == 4:
            data = data.contiguous(memory_format=memory_format)
        memo[id(p)] = torch.nn.Parameter(data, requires_grad=p.requires_grad)
    for b in module.buffers():
        memo[id(b)] = b.to(device)
    for value in vars(module).values():  # tensors kept beside the module's own (`NarNet.prepare`)
        _plain_tensors(value, device, memo)
    for sub in module.modules():
        for value in vars(sub).values():
            _plain_tensors(value, device, memo)
    return copy.deepcopy(module, memo)


def _plain_tensors(value: Any, device: str, memo: dict[int, Any]) -> None:
    import torch

    if isinstance(value, torch.Tensor) and not isinstance(value, torch.nn.Parameter) and id(value) not in memo:
        memo[id(value)] = value.to(device)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _plain_tensors(item, device, memo)


_translating = 0  # requests to the translation model under way (`translating`)
_translating_lock = threading.Lock()
_translated_at: float | None = None  # when the last of them ended (`time.perf_counter`)


def requests_under_way() -> int:
    """How many requests to the translation model are under way now (`translating`; the graphics card's keep-warm
    runs no pass while any is: `gpuwake`)."""
    return _translating


def last_request_end() -> float | None:
    """When the last request to the translation model ended (`time.perf_counter`; None for none this session)."""
    return _translated_at


@contextlib.contextmanager
def translating() -> Iterator[None]:
    """While a request to the translation model is under way: the readers' GPU copies read on the GPU meanwhile, but
    one without CUDA graphs where the start was short of room (`plain_beside_requests`), which reads on the CPU then,
    its copy kept. Windows shares the GPU between the engine's process and this one in time slices: a crop read by the
    plain pass, a few hundred kernels launched one by one, waits for the translator's slice at some of them (charspot
    23.4 and nar 47 ms a crop through back-to-back requests, 2026-11-28, against 182 and 487 on the CPU; once 687 ms,
    both readers, against 127 on the CPU, on a card past its memory), a graph's replay is one launch (18.6 and 39). The
    readings are the same on either device."""
    global _translating, _translated_at
    from .. import analysis

    with _translating_lock:
        _translating += 1
    began = time.perf_counter()
    try:
        yield
    finally:
        ended = time.perf_counter()
        with _translating_lock:
            _translating -= 1
            _translated_at = ended
        analysis.requested(began, ended)  # (the analysis log: when the translator computed)


def graphed(networks: tuple[Any, ...]) -> bool:
    """Whether a reader's GPU copy *networks* holds its CUDA graphs (`taslation.ocr.graphs.Graphs`, any kept: none
    where the plan left them off or a replay failed and dropped them)."""
    from . import graphs

    return any(isinstance(m, graphs.Graphs) and len(m) > 0 for m in networks)


def out_of_memory(error: BaseException) -> bool:
    """Whether *error* is the GPU's memory running out (torch's ``OutOfMemoryError``, or an error that says so, as
    CUDA's and its libraries' own do: "out of memory", "..._ALLOC_FAILED")."""
    text = str(error).lower()
    return type(error).__name__ == "OutOfMemoryError" or "out of memory" in text or "alloc_failed" in text


def give_back() -> None:
    """The GPU memory torch keeps cached for this process given back (its CUDA context stays - on the experimental
    AMD GPU, the ROCm build's, through torch.cuda too; on the experimental Intel GPU, its own cache:
    `torchdev.empty_cache`)."""
    gc.collect()
    torch = sys.modules.get("torch")
    try:
        if torch is not None and torch.cuda.is_initialized():
            torch.cuda.empty_cache()
        elif torchdev.in_use():
            torchdev.empty_cache()
    except Exception:  # noqa: BLE001 - it stays cached, no more than that
        pass


def _cancelled(error: BaseException) -> bool:
    """Whether *error* is a page's cancel (`messages.Cancelled`), which goes on up from a read on any device."""
    from ..messages import Cancelled

    return isinstance(error, Cancelled)


def _close(networks: tuple[Any, ...]) -> None:
    """A dropped copy's networks closed where they lie in a helper process (`ggml.client.Network`)."""
    for net in networks:
        if hasattr(net, "helper"):
            net.close()


class DeviceModels:
    """A reader's networks: the CPU's (``_cpu_models``, as loaded) and, while `to` has put them there, a copy on the GPU
    (``_copy_to``, the reader's, with its CUDA graphs: `taslation.ocr.graphs`, which go with it). `run` reads with the
    copy in force; a failure on the GPU (out of memory, a CUDA error: any RuntimeError there) drops the GPU's copy,
    says so to `on_gpu_failure` (the type name) and reads on the CPU, as it does for the rest of the session
    (``gpu_failed``).

    `VULKAN` is a device like the others: its copy is the network in a helper process (`ggml.client.Network`), and
    whatever goes wrong there is a failure on the GPU. It is taken into force only after the check of `ggml.proof` on
    this computer; a reader it refuses (``refused``) stays on the CPU for the session, which is no failure."""

    name = "reader"
    model_dir: Any = None  # the model's folder, as its engine loaded it
    refused = ""  # why the check at the start keeps it off `VULKAN` ("": it does not)

    def __init__(self) -> None:
        self._cpu_models: tuple[Any, ...] = ()
        self._gpu: tuple[str, tuple[Any, ...]] | None = None  # (device, the copy)
        self.gpu_failed = ""  # the type name of the GPU's failure this session ("" none)
        self.on_gpu_failure: Callable[[str, str], Any] | None = None  # (reader's name, failure's type name)
        self._forced = threading.local()  # .held: (device, networks) a thread's reads use, whatever is in force (`_as`)
        self._late: list[tuple[Any, ...]] = []  # copies dropped while one read with them: closed once it is done
        self._lock = threading.Lock()
        self._reading = 0  # reads on the GPU's copy under way
        self._give_back = False  # a copy was dropped while one read with it: its memory goes once that one is done

    @property
    def device(self) -> str:
        """Where the next read runs: "cpu", or the GPU's device ("cuda")."""
        held = self._gpu
        return held[0] if held is not None else "cpu"

    def _copy_to(self, device: str) -> tuple[Any, ...]:
        raise NotImplementedError

    def _as(self, held: tuple[str, tuple[Any, ...]]) -> Callable[[Any], str]:
        """The reader's ``read`` with *held* (a device and its networks), whatever is in force, its failures raised."""
        def read(image: Any) -> str:
            self._forced.held = held
            try:
                return self.read(image)  # type: ignore[attr-defined]  # (every reader has it)
            finally:
                self._forced.held = None

        return read

    def _through_ggml(self) -> tuple[Any, ...] | None:
        """The copy in the helper process, once the check on this computer let it read; None where it did not."""
        from .ggml import client, proof

        copy = (client.network(self.name, self.model_dir),)
        try:
            found = proof.check(self._as((VULKAN, copy)), self._as(("cpu", self._cpu_models)))
        except BaseException:
            _close(copy)
            raise
        LOG.info("the OCR reader %s: %.0f ms a crop on the GPU through Vulkan, %.0f on the processor%s", self.name,
                 found.there_ms, found.here_ms, f"; it stays on the processor ({found.why})" if found.why else "")
        if not found.why:
            return copy
        _close(copy)
        self.refused = found.why
        return None

    def to(self, device: str) -> bool:
        """The reads on *device* from now on: "cpu" drops the GPU's copy (its memory given back once no read uses
        it); another (a CUDA device) makes the copy from the CPU's, where it is not there already. Whether the reads
        are on *device* now: a copy that cannot be made (out of memory, a GPU failed before) leaves them on the CPU."""
        if device == "cpu":
            with self._lock:
                dropped, self._gpu = self._gpu, None
                if dropped is not None and self._reading:
                    self._give_back = True
                    self._late.append(dropped[1])
                    dropped = None
            if dropped is not None:
                _close(dropped[1])
                dropped = None
                give_back()
            return True
        if self.gpu_failed or (self.refused and device == VULKAN):
            return False
        if self._gpu is not None and self._gpu[0] == device:
            return True
        why = ""
        try:
            with torchdev.serial(device):  # (on Apple silicon's GPU one piece of work at a time: `torchdev.serial`)
                copy = self._through_ggml() if device == VULKAN else self._copy_to(device)
        except RuntimeError as e:
            why = self._said(device, e)
        except Exception as e:  # noqa: BLE001 - on an experimental GPU any failure (`torchdev`); on NVIDIA's none
            if not torchdev.on_experimental(device) and device != VULKAN:
                raise
            why = self._said(device, e)
        else:
            if copy is None:  # (`refused`)
                return False
            with self._lock:
                self._gpu = (device, copy)
            return True
        self._failed(why)  # (out of the except: its traceback holds the copy's tensors made so far)
        return False

    def run(self, read: Callable[[str, tuple[Any, ...]], T]) -> T:
        """*read*(device, networks) with the copy in force - through a request to the translation model too
        (`translating`), but for a copy without CUDA graphs (`graphed`) where the start was short of room
        (`plain_beside_requests`), which reads on the CPU meanwhile - and on the CPU from a failure on the GPU on (see
        the class)."""
        from .. import analysis

        forced = getattr(self._forced, "held", None)
        if forced is not None:
            return read(*forced)
        with self._lock:
            copy = self._gpu
            beside = _translating > 0  # (a request under way as the read begins)
            held = copy if copy is not None and (not beside or graphed(copy[1]) or plain_beside_requests()) else None
            waiting = copy is not None and held is None  # (its GPU copy waits for the translator)
            if held is not None:
                self._reading += 1
        began = time.perf_counter()
        if held is None:
            try:
                return read("cpu", self._cpu_models)
            finally:
                analysis.reader(self.name, time.perf_counter() - began, "cpu", waiting)
        why = ""
        device = held[0]
        try:
            with torchdev.serial(device):  # (on Apple silicon's GPU one read at a time: `torchdev.serial`)
                return read(*held)
        except RuntimeError as e:
            why = self._said(device, e)
        except Exception as e:  # noqa: BLE001 - on an experimental GPU any failure (`torchdev`), but a cancel
            if not (torchdev.on_experimental(device) or device == VULKAN) or _cancelled(e):
                raise
            why = self._said(device, e)
        finally:
            held = None
            analysis.reader(self.name, time.perf_counter() - began, device, beside)
            with self._lock:
                self._reading -= 1
                late = self._give_back and not self._reading
                closing: list[tuple[Any, ...]] = []
                if late:
                    self._give_back = False
                    closing, self._late = self._late, []
            if late:
                for networks in closing:
                    _close(networks)
                closing = []
                give_back()
        self._failed(why)
        began = time.perf_counter()
        try:
            return read("cpu", self._cpu_models)
        finally:
            analysis.reader(self.name, time.perf_counter() - began, "cpu")

    def _said(self, device: str, error: BaseException) -> str:
        """*error*'s type name, and on an experimental GPU (the Intel GPU, or "cuda" on the AMD GPU) its text in the
        log too, once a reader (`torchdev.failed`); through ggml its text too, which is a helper's or this program's own
        (it reads there no more this session)."""
        if torchdev.on_experimental(device):
            torchdev.failed(f"OCR reader {self.name}", error)
        elif device == VULKAN:
            LOG.warning("the OCR reader %s failed on the GPU through Vulkan (%s: %s)", self.name, type(error).__name__,
                        str(error)[:300])
        return type(error).__name__

    def _failed(self, why: str) -> None:
        """The GPU failed (*why*, the type name): its copy dropped, the reads on the CPU for the rest of the session,
        and `on_gpu_failure` told."""
        LOG.info("the OCR reader %s failed on the GPU (%s): on the CPU for the rest of the session", self.name, why)
        self.gpu_failed = why or "RuntimeError"
        self.to("cpu")
        tell = self.on_gpu_failure
        if tell is not None:
            try:
                tell(self.name, self.gpu_failed)
            except Exception:  # noqa: BLE001 - the crop is read all the same
                pass
