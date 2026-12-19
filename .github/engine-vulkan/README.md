# llama.cpp's Vulkan backend for few new tokens on NVIDIA GPUs without matrix cores

Since TASlation 2.13.0 this is what TASlation installs on every Windows computer with a GPU (engine-pin.json's
`gpu_builds.vulkan`: the ZIP of the windows job's artifact, attached to TASlation's release, put over llama.cpp's
official package by install.ps1; "Release defaults (2.13.0)" below); it began as a trial, measured in the rounds
below. `vulkan-small-n.patch` changes llama.cpp's Vulkan backend (release
b13435, the one `engine-pin.json` pins) so that a prompt of a few new tokens (n = 2..64) on an NVIDIA GPU without
matrix cores (Turing GTX 16xx and older; no VK_KHR_cooperative_matrix, no VK_NV_cooperative_matrix2) is scheduled
more like llama.cpp's CUDA backend does it, and so that the generation of one token after another (n = 1) runs a
port of the CUDA backend's one-column matrix-vector product for q4_K and q6_K and replays the command buffers of a
repeated graph, as the CUDA backend replays its CUDA graphs. Every choice can be changed at run time by an environment variable, so one build can be
measured with several settings on the real GPU without building again.

Built by `.github/workflows/engine-vulkan.yml` for a push to a `ci/vk-*` branch (or by hand). The artifact
`taslation-ggml-vulkan-b13435-small-n` (kept 7 days) holds `taslation-ggml-vulkan-b13435-small-n.zip` (`ggml-vulkan.dll`,
llama.cpp's licence text and `TASLATION-BUILD.txt`, the notice; `pack.py`) and `BUILD-INFO.txt` (the ZIP's size and
SHA-256 and the DLL's, which engine-pin.json takes); the DLL goes over a copy of the official
`llama-b13435-bin-win-vulkan-x64.zip` (every other file of that package stays the official one; the patch touches
nothing but `ggml/src/ggml-vulkan/`). A second
artifact, `taslation-test-backend-ops-b13435-small-n`, holds `test-backend-ops.exe` and `test-tas-decode.exe` of the
same patched tree with the DLLs they were built with, for checking on a real GPU (below); none of its files goes into
an engine folder. A third, `taslation-test-backend-ops-b13435-cuda-tu11x`, holds the same programs built with
TASlation's CUDA backend for these GPUs (`../engine-tu11x/tu11x.patch`, which must be the one for the same release:
where it does not apply, that job fails saying so and the others still run) instead, to time the same ops on CUDA
and on Vulkan on one GPU (below).

Since b13435 llama.cpp compiles the Vulkan shaders at run time, when each is first needed, with a Shaderc it builds
into `ggml-vulkan.dll` (its sources fetched by the build, pinned by URL and SHA-256); the shaders are kept in the
DLL as GLSL with the defines of each variant. The trial's four shaders are registered in `vulkan-shaders-gen.cpp`
as upstream's are and built the same way; the SDK's `glslc` is no longer needed, only its headers and loader. Where
the trial is on, the pipelines it and a dense model use are compiled ahead, while the model loads (round 7).

## What it changes, and why

Measured on a GeForce GTX 1660 Ti with the official build: the matrix-vector path costs about its n=1 time once per
column up to its limit; from there the integer-dot matrix-matrix path (`mul_mmq.comp`) costs a flat ~6.5 times the
n=1 time for any n up to 64, because its smallest tile is 32 x 32 with 32 invocations a workgroup (most of the
columns computed for nothing, few warps a multiprocessor), and the shapes with few output rows and a long k
(m = 2560, k = 10240) get 80 workgroups for 24 multiprocessors with no split-k (upstream splits only for n >= BN or
with a narrow tile, and narrow tiles exist only on the matrix-core paths).

On such a GPU, and on no other unless forced:

1. **Matrix-vector column limit** (`TASLATION_VK_MMV_MAX_COLS`, upstream 8): n above it goes to the matrix-matrix
   path, which now has narrow tiles.
2. **Rows per workgroup of the integer-dot matrix-vector shaders** with several columns (`TASLATION_VK_MMVQ_ROWS`
   from `TASLATION_VK_MMV_ROWS_FROM_COLS` columns): each column's q8_1 values are loaded once for several rows, as
   upstream already does on AMD RDNA3/4 from 5 columns. `TASLATION_VK_MMVQ_Q6K=1` lets q6_K take that path too
   (upstream: Intel only).
3. **Narrow tiles for the integer-dot matrix-matrix shader**: BN = 8, 16, 32 (and 64) columns for n up to
   `TASLATION_VK_NARROW_N`, BM = `TASLATION_VK_NARROW_BM` rows, 2 x BM invocations a workgroup (one warp column,
   warps of 32 stacked along M, WM 16, TM 2, TN 1). They use the narrow-tile selection upstream has for its
   matrix-core paths (the first tile whose width holds n). Same shader, same sums in another tiling.
4. **Split-k for few columns**: where the tiles of a matrix product with n <= `TASLATION_VK_SPLIT_K_MAX_N` and
   k >= `TASLATION_VK_SPLIT_K_MIN_K` are fewer than half of `TASLATION_VK_SPLIT_K_WG_PER_SM` x multiprocessors, k is
   split into at most `TASLATION_VK_SPLIT_K_MAX` parts so that about that many workgroups run on each
   multiprocessor (upstream's rule for its narrow tiles, with its 8 and 8 as settings, and also without a narrow
   tile). The parts are added by upstream's split-k reduce shader: the sum's order changes, nothing else.
5. **A small-n integer matmul for q4_K and q6_K** (`vulkan-shaders/tas_mmq_small.comp`, new; on by default,
   `TASLATION_VK_MMQ_SMALL=0` leaves these matmuls to 1-4): n from `TASLATION_VK_MMQ_SMALL_MIN_N` to
   `TASLATION_VK_MMQ_SMALL_MAX_N` (5 to 128 by default), taken before the matrix-vector path. Modelled on
   the integer MMQ kernels of llama.cpp's CUDA backend (`mmq.cuh`; round 6 below says how it now follows them): a
   workgroup takes BM weight rows (`TASLATION_VK_MMQ_SMALL_BM`, 64, as CUDA's 64) and BN columns, BN = 8, 16, 32 or
   64, the smallest that holds n (`TASLATION_VK_MMQ_SMALL_BN` fixes it; above 64 columns tiles of 64 side by side),
   so that the weights are read once for all columns, as CUDA picks its tile width. A workgroup has 128
   invocations for BN <= 16 (`TASLATION_VK_MMQ_SMALL_WG`) and 256 for BN 32 and 64 (`TASLATION_VK_MMQ_SMALL_WG_WIDE`,
   round 9), 256 laid out as CUDA's dp4a kernel (an invocation's rows are its lane and the lane + 32, its columns
   its warp and the warp + 8). For every 128 values of k the weights are stored once in shared memory - q4_K as its
   packed nibbles, as CUDA keeps them (`TASLATION_VK_MMQ_SMALL_Q4K_PACKED=0`: unpacked to int8), q6_K unpacked to
   int8 with its offset of 32 taken off - with their scales (q4_K: d x scale and dmin x min per 32 values as floats;
   q6_K: its 8-bit scales per 16 values and d; since round 9 one row after the other for each sub-block,
   `TASLATION_VK_MMQ_SMALL_SCALE_LAYOUT`), and the q8_1 activations of the MMQ path are copied there as they are;
   the global loads of the next 128 values are issued into registers before the current ones are computed
   (`TASLATION_VK_MMQ_SMALL_PREFETCH`). Each invocation multiplies
   TM rows by TN columns with packed 4 x 8-bit integer dot products and applies the scales once per 32 values (q6_K:
   the two scales of 16 values as integers, then d, one conversion to float, as CUDA). The tile sizes are
   compile-time constants, one module for each type, BM (32, 64, 128), BN, workgroup size and q4_K layout, so that
   every loop unrolls and the sums stay in registers; only those in use are compiled at run time, when first used.
   Shared memory: 176 bytes for each column of the tile and for each row (112 for packed q4_K, 180 for q6_K), 18 KiB
   with BM 64, BN 64 and packed q4_K; BM is lowered for a tile width where the device has less shared memory. Where
   the tiles fill less than 90 % of the last wave of the workgroups the device holds at once
   (`TASLATION_VK_MMQ_SMALL_WG_PER_SM` a multiprocessor; by default from the tile: 512 invocations and what 64 KiB
   of shared memory hold) and k has at least 512 values, the work is split by **stream-k** (`TASLATION_VK_MMQ_SMALL_STREAM_K`,
   on by default): each of those workgroups takes an equal, contiguous range of the work units (256 values of k of
   one tile), a range that ends within a tile writes its partial sums to a scratch buffer, and a small second shader
   (`vulkan-shaders/tas_mmq_fixup.comp`, new, after upstream's `mul_mat_stream_k_fixup.comp`, with the bounds of
   tiles that stand out over the last row or column) adds them to the tile's sums; the order of the sums changes,
   nothing else. With `TASLATION_VK_MMQ_SMALL_STREAM_K=0`, k is split as before round 6: into up to 8 parts of at
   least 512 values where the tiles are fewer than the workgroups held at once and k >= 1024
   (`TASLATION_VK_MMQ_SMALL_SPLIT_K` fixes the parts, also with stream-k on), added by upstream's split-k reduce
   shader. It needs signed integer dot products; `TASLATION_VK_MMQ_SMALL_NODOT=1` takes the same shaders built
   without them (slower; for tests on devices that have none). The first use of each of its pipelines is logged
   once (`ggml_vulkan: TASlation small-n matmul in use (q4_K bm=64 bn=16 wg=128 packed scale_layout=1 prefetch=1,
   first m=... n=... k=... split_k=... stream_k=...)`, stream_k the workgroups of the stream-k or 0), and the first
   stream-k of each type
   (`ggml_vulkan: TASlation small-n matmul stream-k in use (q4_K bm=64 bn=16, first m=... n=... k=...: T tiles, W
   workgroups of U or U+1 units of 256 values of k)`).
6. **One column, the k up to which the float matrix-vector path is kept** (`TASLATION_VK_MMVQ_MIN_K`, upstream's
   4096 for NVIDIA): above it a q4_K (or other non-q6_K) matrix-vector product with n = 1 quantizes its column to
   q8_1 and takes the integer-dot matrix-vector shader. `0` sends the k = 2560 products of the translation model
   (q4_K 20480 x 2560 and 4096 x 2560) there too; q6_K stays on the float path unless `TASLATION_VK_MMVQ_Q6K=1`.
   Default as upstream (measured: `0` made a token 10.25 -> 11.0 ms slower on the GTX 1660 Ti).
7. **A matrix-vector product for one column of q4_K** (`vulkan-shaders/tas_mmv_q4k.comp`, new; off by default
   since round 5, as it was measured slower than upstream's float path on the GTX 1660 Ti (a token 10.77 ms against
   9.97); `TASLATION_VK_MMV_Q4K=1` takes it where item 10 does not): f32 activations, no quantization of the column. A
   workgroup takes `TASLATION_VK_MMV_Q4K_ROWS` (4) rows; its invocations walk k in tasks of 32 values, each task one
   16-byte load of the nibbles and one of the super-block's d, dmin and scales a row, and its 32 activations (eight
   16-byte loads and their two sums) loaded once for all rows of the workgroup. The sums of the invocations are added
   in shared memory. A fused ADD of a bias or residual of the output's shape (upstream's MUL_MAT + ADD (+ ADD)
   fusion, which takes the residual add after the attention output and the FFN down projection into the matmul) is
   added there as upstream's matrix-vector shaders add it. Workgroup: 64 invocations for k <= 4096, 128 above
   (`TASLATION_VK_MMV_Q4K_WG` fixes it). Only for contiguous, aligned tensors of one matrix and an output that is not
   written over the column; everything else goes to upstream's paths. Where the trial is on, an ADD whose sum is
   written over the matmul's column (b += a x b) is not fused into a matrix-vector product at all: every workgroup
   reads all of the column while others write the sum, which upstream's own shaders do as well (test-backend-ops
   has no such case with one column upstream; `test-cases.patch` adds one). Logged once a workgroup size (`ggml_vulkan:
   TASlation q4_K mat-vec in use (rows=4 wg=64, first m=... k=... bias=...)`). The aim is the memory's speed on
   the q4_K shapes of the translation model (20480 x 2560 measured at ~75 % of it, 2560 x 10240, 2560 x 3072,
   4096 x 2560); q6_K (~80-94 %) keeps upstream's shader.
8. **Graph replay** (`TASLATION_VK_GRAPH_REPLAY`, on with the trial): a graph is recorded into command buffers that
   may be submitted again; the next graph that is the same in every node, source, shape, stride, data address,
   buffer and parameter (a signature compared in full, as the CUDA backend compares its graph's nodes before it
   replays a CUDA graph) submits those buffers again instead of recording them. What changes from token to token -
   positions, the KV cache's rows, the mask - is tensor data the shaders read, so the recorded commands stay right.
   The graph is recorded anew (and the reason logged once: `ggml_vulkan: TASlation graph replay: recorded anew,
   ...`) when the graph changed, a buffer was freed, another dispatch used the descriptor sets since, or the
   recording held what a replay cannot repeat (staging copies, semaphores, events, a wait in the middle); never with
   `GGML_VK_PERF_LOGGER`, a transfer queue for uploads, serialized submissions or work still in flight. One graph is
   kept a context (a decode split over several Vulkan graphs would not be replayed). The uploads before the graph
   are submitted on their own, then a barrier, then the graph. The first replay is logged (`ggml_vulkan: TASlation
   graph replay in use (a graph of ... nodes, ... command buffers)`), and at the end how many graphs were replayed.
9. **Host timing** (`TASLATION_VK_HOST_TIMING=1`, off by default, on any device): one line a graph,
   `ggml_vulkan: TASlation host timing: before graph A ms | graph B ms (replayed or recorded, N nodes, check C ms,
   first submit at D ms, S submits) | until sync E ms | wait F ms | sync G ms`: A the host's time from the last
   synchronize to this graph (llama.cpp's own work: building the graph, the inputs, sampling), B the time in the
   backend's graph_compute (recording and submitting; with the replay the signature's check C and one submit), D
   when the GPU got its first work, E the time from the end of graph_compute to the synchronize, F the wait for the
   GPU in it and G the whole synchronize (the reads of the results included).
10. **One column of q4_K and q6_K as the CUDA backend computes it** (`vulkan-shaders/tas_mmvq_cuda.comp`, new; on by
   default, `TASLATION_VK_MMVQ_CUDA=0` leaves one column to items 6 and 7 and upstream's paths): a port of the
   matrix-vector kernel llama.cpp's CUDA backend runs for n = 1 on a Turing GPU (`mmvq.cu`, `mul_mat_vec_q` with
   its Turing table, and `vecdotq.cuh`, `vec_dot_q4_K_q8_1` and `vec_dot_q6_K_q8_1`, ported from the release before
   b13435, whose Turing path for q4_K and q6_K b13435 keeps; TASlation's `tu11x.patch` leaves that kernel as it is). The column is quantized to q8_1 first by upstream's own shader
   (`quantize_q8_1.comp`, the x4 layout of its integer-dot paths) into upstream's buffer for it, and a column
   that several matrices read in a row (Q, K and V; gate and up) is quantized once, as upstream's own cache of
   that buffer does. Then, as CUDA does: a workgroup of 32 x `TASLATION_VK_MMVQ_CUDA_WARPS` (2) invocations takes
   `TASLATION_VK_MMVQ_CUDA_ROWS` (4; CUDA takes 1) rows, or as many rows as warps where a row has fewer super-blocks than the
   workgroup takes in a step (k < 1024 with 2 warps: CUDA's `small_k`); 16 invocations share a super-block of 256
   values, each taking two 32-bit words of weights (q4_K: 16 values of two sub-blocks of 32, with the super-block's
   d, dmin, scales and mins from one 16-byte load; q6_K: the low 4 and the high 2 bits of 8 values of two
   sub-blocks, read with 16-bit loads as CUDA's `get_int_b2` reads them, because a q6_K super-block of 210 bytes is
   only 2-byte aligned) and two words of each of the two q8_1 blocks they meet, and computing them with packed 4 x
   8-bit integer dot products (the min of q4_K and the offset of 32 of q6_K by further dot products, as CUDA's
   `dp4a`); each subgroup adds its sums (`subgroupAdd`, CUDA's `warp_reduce_sum`), the subgroups' sums are added in
   shared memory, and up to two fused ADDs (a bias, a residual) are added to the result. Subgroups of 32 are asked
   for where the device allows it, as CUDA's warps. The rows past the device's limit of workgroups along x are
   spread along z (the 107520-row output matrix). It needs signed integer dot products and subgroup arithmetic;
   `TASLATION_VK_MMVQ_CUDA_NODOT=1` takes the same shader built without dot products (for tests on devices that
   have none). `TASLATION_VK_MMVQ_CUDA_Q6K=0` leaves q6_K to upstream's float path. Logged once a pipeline
   (`ggml_vulkan: TASlation n=1 MMVQ in use (q4_K warps=2 rows=4, first m=... k=... bias=... groups=XxZ)`).
   Measured on a GTX 1660 Ti (round 5, on the release before b13435; `perf` below, us a run of one column, CUDA /
   upstream's Vulkan / the port with 1, 2 and 4 rows): q4_K 20480 x 2560 126.6 / 142.1 / 118.1 / 111.3 / 111.3;
   q4_K 2560 x 10240 66.0 / 81.0 / 62.6 / 59.6 / 58.6; q6_K 2560 x 10240 93.5 / 87.0 / 99.5 / 86.1 / 87.1; q6_K 4096
   x 2560 41.8 / 36.7 / 43.4 / 36.5 / 36.1; q6_K 107520 x 2560 (the output) 1289.7 / 1172.1 / 1469.3 / 1155.3 / 960.5;
   1 or 4 warps were slower than 2. On the sample set, ms a line (prompt + answer): the replay alone (round 4)
   53.3 + 78.2; the port with 1 row 51.0 + 75.2, 2 rows 51.2 + 71.9, 4 rows 50.9 + 72.4; CUDA 39.0 + 69.1; the
   translation the same with every setting. Hence 4 rows by default (the output matrix gains most).
11. **Upstream's generated epilogues** (new in b13435, `ggml-vulkan-codegen.cpp`, `GGML_VK_DISABLE_CODEGEN` turns
   them off): upstream fuses the elementwise ops after a matrix-vector product (ADD, MUL, SCALE, the GLUs, unary
   ops, SET_ROWS, ...) into a variant of its matrix-vector shader with a store hook, compiled at run time. The
   trial's shaders have no store hook, so a MUL_MAT that one of them takes (items 5, 7, 10) gets a path of its own
   (`VK_MUL_MAT_TAS` beside upstream's `VK_MUL_MAT_VEC`), which is never an epilogue's anchor: the ops after it run
   as ops of their own, as before b13435, and the hand-written MUL_MAT + ADD (+ ADD) fusion still goes into the
   trial's shaders. The choice depends on the node alone, so it is the same when the epilogue is planned and when
   the node is dispatched; a fusion the trial's shader cannot take goes back to upstream's path, with its
   epilogue where it has one. Matrix products with a weight scale (`src[2]`, upstream's FP8 and NVFP4 paths) never
   take the trial's shaders. Whether upstream's matrix-vector product with an epilogue (for instance the gate and
   up product with its SWIGLU) is faster than the port without one is not measured: `TASLATION_VK_MMVQ_CUDA=0`
   gives upstream's path with its epilogues for comparison.

Flash attention is unchanged: for one query with the model's 24 heads on 4 KV heads, upstream's scalar shader of
b13435 already takes the 6 query heads of a KV head together in one workgroup and splits the 768 KV rows across
workgroups with a reduce pass after (split-k), which is the structure of the CUDA backend's vector kernel and its
combine step; the perf cases below say whether that holds on the GPU. `MUL_MAT_ID` and every shader of upstream's
are unchanged; four are added.

## Round 6: why CUDA's dp4a MMQ was faster, per shape, and what changed

What TASlation's CUDA build runs on this GPU for n = 7..128 (`tu11x.patch`: the MMQ of compute capability 6.1 with
its tiles, `mmq-config-pascal-dp4a.cuh`, the same in the release measured and in the pinned one): for q4_K and
q6_K a block of 256 threads (8 warps), 2 blocks a multiprocessor (16 warps), I = 64 weight rows, J = the width of
8, 16, 24, ..., 64 that gives the fewest column tiles (n = 16: 16; 17: 24; 32: 32; 64: 64), k in iterations of 256
values (a whole super-block), and **no split of k at all** (`stream_k` is false in that table; ragged rows are
clamped to the last row, ragged columns bounded at the write). Thread layout: lane = row (rows lane and lane + 32),
warp = column (columns warp, warp + 8, ...): J / 4 sums a thread. The weights in shared memory: q4_K as its packed
nibbles (33 words a row: lane = row reads conflict-free 32-bit words, the nibbles split at the dot), its 6-bit
scales unpacked to bytes and d, dmin per row; q6_K unpacked to int8 with the offset taken off, its 8-bit scales and
d per row. The activations (q8_1 in CUDA's MMQ layout: the J columns of a 128-value block lie side by side, one
contiguous read) are loaded per half iteration and read by a whole warp at one address (broadcast). Per 32 values
one integer sum of 8 dp4a, then for q4_K `d8 * (scale * sum)` and the min term, for q6_K the two 16-value sums
times their 8-bit scales added as integers and converted once. No prefetch into registers: load, sync, compute,
sync, the latency hidden by the 16 warps. The activations are not kept for the whole block (at n = 16, k = 10240
they are 184 KiB).

Against the trial as round 5 left it (us a run on the GTX 1660 Ti, CUDA / the trial):

* m = 2560 (FFN down k = 10240: q4_K 207 / 340, q6_K 249 / 257..327; attention output k = 3072: 65 / 95): 40 tiles
  of 64 rows. CUDA runs 40 blocks in one wave (16 multiprocessors with 2, 8 with 1). The trial split k into 3 (120
  workgroups), of which 96 fit at once (4 a multiprocessor at 14 KiB): a second wave of 24 workgroups, one a
  multiprocessor, then the reduce pass. That half of the work took 83 % of the time of the twice larger 20480-row
  product shows it is the schedule, not the arithmetic.
* m = 20480 (q4_K FFN gate and up, k = 2560: 317 / 408 at n = 16, 613 / 550 at n = 32): 320 tiles, enough for
  both. At n = 16 the trial's tile (128 invocations of 2 x 4 sums) loads about twice the shared memory a dot
  product that its n = 32 tile (4 x 4) loads, and ran at 0.49 ns a multiply-add against 0.33 at n = 32 (CUDA 0.37
  at both): its n = 32 tile beats CUDA, its n = 16 tile does not. 3.3 waves of 96 also leave the last two thirds
  of the device idle.
* m = 4096 (QKV, k = 2560: q4_K 75 / 89 at 16, 104 / 131..180 at 32; q6_K 97 / 109, 126 / 145): 64 tiles; the
  trial split k into 2 (128 workgroups, again a second wave of 32).
* q6_K everywhere: the trial converted each 16-value sum to float and multiplied it by d x scale (two conversions
  and two multiplies a 32 values against CUDA's one conversion after integer scaling); conversions run at a quarter
  of the rate of the dot products on Turing.

What round 6 changes (each switchable, defaults are estimates, to be measured with the loops below):

1. **Stream-k** in place of split-k where the tiles fill less than 90 % of the last wave
   (`TASLATION_VK_MMQ_SMALL_STREAM_K`, CUDA's own rule for when its stream-k pays, `mmq.cuh`): every workgroup the
   device holds at once gets an equal share of the tile x k work, so the m = 2560 and 4096 products run in exactly
   one wave with no idle multiprocessor, and a larger product whose tiles leave its last wave less than 90 % full
   (the 20480-row one with 128 invocations) has no tail. (CUDA's dp4a table does not use it
   because its 2 blocks of 256 a multiprocessor leave few tiles; it is the decomposition of CUDA's matrix-core MMQ
   and of upstream's own Vulkan matmul on matrix cores.)
2. **CUDA's layout for tiles of up to 16 columns** (`TASLATION_VK_MMQ_SMALL_WG`): 256 invocations, lane = row, warp
   = column, 2 x 2 sums at n = 16; 128 invocations stay for 32 and 64 columns, where the trial was already as fast
   as CUDA or faster.
3. **q4_K's nibbles packed in shared memory** (`TASLATION_VK_MMQ_SMALL_Q4K_PACKED`): half the shared memory and
   half the shared loads for the weights, the nibbles split with a shift and a mask at the dot, as CUDA.
4. **q6_K's scales as integers**, as CUDA (always: the same sums in exact integer arithmetic, one conversion a 32
   values).
5. `TASLATION_VK_MMQ_SMALL_WG_PER_SM` now 0 by default: the workgroups a multiprocessor holds from the tile (512
   invocations, and what 64 KiB of shared memory hold: 4 for the round-5 tile, as its old default 4).

Estimates, not measured: q4_K 2560 x 10240 at n = 16 from 340 to 200..240 us, 2560 x 3072 from 95 to 65..80,
4096 x 2560 at n = 32 from 131..180 to 100..120, 20480 x 2560 at n = 16 from 408 to 320..370; q6_K 5..15 % less;
the prompt part of a line on the sample set from 50.9 to 42..46 ms (CUDA 39.0). Not done: keeping the activations
of the whole block in shared memory (they do not fit; CUDA does not either), CUDA's K iteration of 256 values (the
trial's 128 with its register prefetch is kept), and CUDA's MMQ layout of the q8_1 activations (the trial reads
upstream's quantized column, 144 contiguous bytes a column and 128 values).

## Round 7: the shaders compiled ahead, and round 6's defaults as measured

Measured on the GTX 1660 Ti with TASlation's sample set (1,586 lines; ms of the prompt part a request, mean /
median / p99 / max, and the first request): the trial on the release before b13435 50.9 / 36.9 / 437 / 1043, first
0.35 s; round 5 on b13435 55.4 / 37.7 / 464 / 1708, first 1.24 s; round 6's defaults 57.9 / 35.3 / 508 / 3993; the
official b13435 build: first 0.99 s, max 2963. The time of every op on the GPU was the same or lower on b13435, and
the median did not move: the loss is in single requests, the first and those that first meet a new shape. Since
b13435 a pipeline is compiled when a graph first asks for it, first its GLSL by Shaderc, then by the driver, so each
new shape (a new column count takes a new tile width or matrix-vector variant, a longer prompt upstream's tiles)
waits for its compiles in the middle of a request.

What round 7 changes:

1. **The precompile** (`TASLATION_VK_PRECOMPILE`, on where the trial is on): the pipelines are compiled ahead by
   worker threads (`TASLATION_VK_PRECOMPILE_THREADS`, by default half the processor's threads, 1 to 8), started
   when the device gets its first buffer or backend, so that they compile while the model's weights load. The list:
   every pipeline the trial's settings made (the small-n integer matmul of q4_K and q6_K at each tile width, its
   fixup, the port of item 10 with both row counts, the q4_K matrix-vector product where on), the quantization of the
   activations to q8_1 and the split-k reduce; upstream's matrix-vector products of q4_K, q6_K and q8_0 for every
   column count up to `TASLATION_VK_MMV_MAX_COLS` with both workgroup sizes, with q8_1 and float activations;
   upstream's tiled products of those weights (all tile sizes; with q8_1 activations where the device has integer
   dot products, else with float ones and their aligned variants) and their dequantization; and upstream's
   pipelines of the other ops of a dense model in f32: get_rows of those types and f16 and f32, RMS norm with its
   fusions (with MUL, ADD, ROPE, SET_ROWS, the partial sums), norm, rope (norm and neox, to f32 and f16), every gated
   unit, SiLU and GELU, set_rows to q8_0, f16 and f32, ADD, MUL and their fused forms, scale, the copies between f32
   and f16, the q8_0 transpose and the reduce of flash attention. Each is compiled by upstream's own entry point,
   `ggml_vk_load_shaders` with the pipeline asked for, which already lets several threads compile at once (it walks
   the definitions under the device's compile lock and compiles outside it). Flash attention's pipelines are made
   only when a graph gives their settings (head size, rows, split, cache type), so for them the shaders are compiled
   to SPIR-V ahead (`ggml_vk_cached_shader`: the scalar path with f32 accumulators, with integer dot products for a
   quantized cache and without, and the mask's): only the driver's part is left for the first graph, where the
   driver's own cache may hold it. The first graph waits for the workers (round 8 ends that wait), so a server
   that decodes a warm-up batch before it says it is ready (llama-server does) is ready only with everything
   compiled. When they are done the
   log says `ggml_vulkan: TASlation precompile: N pipelines in X ms (threads T), S shaders compiled ahead of their
   pipelines`; from then on every pipeline compiled is said with its time (`ggml_vulkan: TASlation compiled after
   the precompile: NAME in X ms`), and the backend's end says `ggml_vulkan: TASlation precompile: K pipelines
   compiled after it (J of the trial's)`. Nothing is written to disk. Not in the list: upstream's generated epilogues
   (item 11; compiled for each chain of ops when a graph first has it, and said as compiled after), the float
   products of attention without flash attention, MUL_MAT_ID (mixture-of-experts models) and every other type. At
   the program's end, or where the device ends before the first graph, the workers stop after the item in hand.
2. **128 invocations for every tile width** (`TASLATION_VK_MMQ_SMALL_WG` now `128`; `0` keeps round 6's rule):
   measured (us a run, 128 / 256 at n = 16) q4_K 2560 x 3072 63 / 79, 20480 x 2560 364 / 396, q6_K 2560 x 10240 236 /
   281.
3. **Stream-k only where it was not slower**: up to `TASLATION_VK_MMQ_SMALL_STREAM_K_MAX_N` (32) columns, and for
   tiles wider than 16 columns only below `TASLATION_VK_MMQ_SMALL_STREAM_K_MAX_M` (4096) rows; elsewhere the split-k
   rule of round 5. Measured (us a run, stream-k on / off): q4_K 2560 x 3072 at n = 64 2619 / 200, 2560 x 10240 at
   n = 64 1503 / 531, q6_K 2560 x 10240 at n = 64 1046 / 586, q4_K 4096 x 2560 at n = 32 559 / 123. On the sample
   set: round 6's defaults 57.9, with 128 invocations 57.7, with 128 invocations and stream-k off 56.3, round 5's
   settings 59.9.
4. q4_K packed stays on (it helped at n = 16), and `TASLATION_VK_MMQ_SMALL_WG_PER_SM` stays 0 (from the tile; 4 was
   slower).

Why stream-k was that much slower is **not found**. It is not the work: at n = 64 on 2560 x 3072 the split-k rule
gives 40 tiles x 3 parts (120 workgroups of 4 units of 256 values of k) and stream-k about 96 workgroups of 5 units,
nearly the same loads and multiply-adds, yet the time was 13 times higher; the fixup adds a few KiB of partial sums
and the scratch is the one split-k uses. Both paths are the same pipeline (same registers, shared memory and
occupancy); they differ in the stream-k copy of the tile loop, inlined a second time inside a loop over tiles, and
in the order of the work (consecutive workgroups take consecutive parts of k of one tile instead of the same part
of k of consecutive tiles). The excess is not proportional to the work or to the number of workgroups, which points
at the code the driver made for that copy (spilled sums, for instance, at 16 and 32 sums an invocation) rather than
at the decomposition; it is a guess until the driver's statistics are read on the GPU
(`$env:GGML_VK_PIPELINE_STATS = 'tas_mmq_small'` prints them for the trial's pipelines when they are compiled) and
a stream-k run is timed with one tile a workgroup. Until then the limits keep it to the shapes where it was not
measured slower; `TASLATION_VK_MMQ_SMALL_STREAM_K_MAX_N=128` and `TASLATION_VK_MMQ_SMALL_STREAM_K_MAX_M=0` give round
6's rule back for measuring.

Estimates, not measured: the first request near its time on the release before b13435 (about 0.35 s) and the
largest a request near the 1043 ms of then, since what remains compiled late is the driver's part of flash
attention's pipelines and upstream's epilogues; llama-server ready later by what the compiles take beyond the load
of the weights (with 6 threads perhaps 0.5 to 2 s; the run is timed by run 12 below); the prompt part a line on the
sample set near 56 ms.

## What round 8 changes: the precompile behind the start

Measured on the target PC (GTX 1660 Ti, a processor of 8 threads, so round 7's default was 4 threads), round 7's
build, llama-server's readiness (its first `200` of `/health`) and its first request of about 600 tokens:

| Build and setting | Ready | First request |
|---|---|---|
| round 7, precompile on, 4 threads (its default) | 6.4 s | 0.57 s |
| round 7, precompile on, 8 threads | 5.2 s | 0.55 s |
| round 7, precompile off (each pipeline compiled when a graph first asks for it) | 3.6 s | 3.8 s |
| the official build | 3.9 s | 1.15 s |

The weights take about 3.5 s to load. The precompile delayed readiness by 1.6 to 2.8 s because the first graph
waited for every worker, and llama-server's first graph is its warm-up, decoded before it says it is ready; 8
threads instead of 4 took 1.2 s off readiness and little off the first request.

What round 8 changes:

1. **No graph waits for the workers** (`TASLATION_VK_PRECOMPILE_WAIT`, `0` by default; `1` gives round 7's wait at
   the first graph back). A graph that needs a pipeline not yet compiled compiles it on its own thread, or waits for
   the worker that is compiling it: upstream's `ggml_vk_load_shaders` already does both for any two threads. The
   backend's end still waits for the workers, and the program's end and the device's still stop them after the
   item in hand. The log now tells three kinds of compile apart: the precompile's own (not said one by one), one by
   a graph's thread while the workers still run (`ggml_vulkan: TASlation compiled by a graph during the precompile:
   NAME in X ms`: not yet reached by them, or not in the list), and one after the workers have ended (`compiled
   after the precompile: NAME in X ms`: the list lacks it). The workers' line ends with `..., P pipelines compiled
   by a graph meanwhile`, and the backend's end says `ggml_vulkan: TASlation precompile: K pipelines compiled after
   it (J of the trial's), G by a graph during it (H of the trial's)`.
2. **The list in the order a first prompt and generation take it**: the trial's pipelines (the small-n integer
   matmul at each tile width, the quantization to q8_1, the port of item 10, the fixup and the split-k reduce, the
   q4_K product of item 7 where on), upstream's matrix-vector products of two columns of q4_K and q6_K (a server's
   warm-up decodes two tokens), the other ops of a dense model (get_rows, RMS norm and its fusions, rope, the gated
   units, ADD and MUL, set_rows, the copies), flash attention's shaders, and last upstream's broad sets: every tiled
   size of its matrix-matrix products and every column count of its matrix-vector products with both workgroup sizes.
3. **More workers, below normal priority**: `TASLATION_VK_PRECOMPILE_THREADS=0` now takes the processor's threads,
   at most 8 (was half of them), and on Windows the workers run at below-normal priority, so that a graph's thread,
   the server's and the weights' load are served first.
4. The lavapipe leg `forced-nodot-precompile` sets `TASLATION_VK_PRECOMPILE_WAIT=1`, so that it still proves the list
   covers the MUL_MAT cases the trial takes (a pipeline compiled after the precompile fails it); without the wait a
   count of them is only said.

Estimates, not measured: ready near the official build's 3.9 s or the 3.6 s of the precompile off (the warm-up's
few pipelines come first in the list, and a graph that needs one compiles it at once); the first request near round
7's 0.55 s where it comes after the workers are done (about 1.7 s of work with 8 threads beyond the load), and
between that and the 3.8 s of the precompile off where it comes sooner, with what is left of the list then; the
requests after it as in round 7.

## What round 9 changes: the tiles of 32 and 64 columns

Measured on the GTX 1660 Ti (`perf` of test-backend-ops, us a run, the minimum of 3 to 4 runs taken in turn with
the other settings; a single run of Vulkan's `perf` varied up to 4 times its minimum, CUDA's hardly, so round 7's
conclusions drawn from single runs - stream-k 13 times slower, 128 invocations faster - may have been noise; stream-k
on and off measured the same by the minimum). Vulkan is round 8's defaults with 128 invocations for every tile
(`WG128`), 256 (`WG256`), BM 128 (`BM128`) and both; CUDA is TASlation's build for these GPUs:

| shape (m x k, n columns) | VK WG128 (round 8) | VK WG256 | VK BM128 | VK BM128+WG256 | CUDA tu11x |
|---|---|---|---|---|---|
| q4_K 20480x2560 n=32 | 741 | 618 | 1295 | 660 | 666 |
| q4_K 4096x2560 n=32 | 281 | 173 | 262 | 178 | 158 |
| q4_K 2560x10240 n=32 | 396 | 418 | 567 | 424 | 426 |
| q4_K 2560x3072 n=32 | 320 | 195 | 201 | 145 | 130 |
| q6_K 4096x2560 n=32 | 208 | 230 | 330 | 211 | 191 |
| q6_K 2560x10240 n=32 | 453 | 509 | 567 | 460 | 499 |
| q4_K 20480x2560 n=64 | 1555 | 1274 | 4796 | 1676 | 1099 |
| q4_K 4096x2560 n=64 | 333 | 298 | 960 | 359 | 252 |
| q4_K 2560x10240 n=64 | 768 | 769 | 2285 | 843 | 683 |
| q4_K 2560x3072 n=64 | 262 | 240 | 723 | 296 | 209 |
| q6_K 4096x2560 n=64 | 382 | 323 | 995 | 454 | 273 |
| q6_K 2560x10240 n=64 | 864 | 815 | 2422 | 935 | 723 |

Summed over the six products: n = 32 WG128 2399, WG256 2143, CUDA 2070; n = 64 WG128 4164, WG256 3719, CUDA 3239.
With one column Vulkan was 10 to 30 % faster than CUDA, with 16 about equal (128 invocations right there). The gap of
the prompt on the sample set (52.7 against 38.9 ms a line) comes mostly from these products of 32 to 64 columns
(about 17 ms for a prompt of 64 tokens over the 24 layers).

CUDA's dp4a MMQ as TASlation's CUDA build runs it for q4_K and q6_K (`mmq.cuh`, `mmq-load-tiles.cuh`,
`mmq-vec-dot.cuh`, `vecdotq.cuh`, `mmq-config-pascal-dp4a.cuh` at the pinned release, through `tu11x.patch`), against
the trial's tiles of 64 columns:

| | CUDA dp4a MMQ | the trial, BN 64 |
|---|---|---|
| tile | 64 rows x 64 columns, 256 threads (8 warps), 2 blocks a multiprocessor (`__launch_bounds__` caps 128 registers a thread) | 64 x 64, 128 invocations (round 8) or 256 (round 9); the registers are the driver's choice |
| sums a thread | 16: rows lane and lane + 32, columns warp, warp + 8, ... | 128: 32 (4 rows x 8 columns); 256: 16, the same layout as CUDA |
| k a step | the weights of 256 values (a super-block) at once, the activations in two halves of 128: 4 barriers a 256 | 128 values of both: 4 barriers a 256 |
| weights in shared memory | q4_K packed, a row 32 words + 1 (lane = row reads 32-bit words without conflicts); q6_K int8, 64 + 1 | q4_K packed, a row 5 x 16 bytes; q6_K int8, 9 x 16 bytes: 16-byte reads without conflicts |
| scales in shared memory | a row's scales in 32-bit words padded by one word every 8 rows (`x_sc[i*4 + i/8 + ...]`), d and dmin one word a row: conflict-free | q4_K one 8-byte d x scale, dmin x min per row and sub-block, a row's four side by side (32 bytes apart from row to row: a 4-way conflict when consecutive rows read them); q6_K one int per 16 values, a row's eight side by side (an 8-way conflict) |
| activations | q8_1 in CUDA's MMQ layout, read by a warp at one address (broadcast) | upstream's q8_1, 144 bytes a column and 128 values, broadcast as well |
| loads of the next step | none: load, sync, compute, sync, the latency hidden by the other block | issued into registers before the current step is computed (21 registers a lane at 256 invocations, about 42 at 128) |
| inner loop | the loop over the sub-blocks of a half is not unrolled (`// #pragma unroll` in the q4_K and q6_K dp4a dot products) | everything unrolled |
| arithmetic a 32 values and row x column | 8 dp4a, an integer scale multiply, a conversion, 2 to 3 float ops | 8 dot products, a conversion, 3 float ops (the same or fewer) |

The arithmetic is the same; what differs is the shared memory's traffic and the registers. Per step of 128 values a
warp of 256 invocations at BN 64 issues (counting 32-byte bank wavefronts): q4_K 32 for the weights, 96 for the
activations (each a broadcast) and 64 for the scales, where 16 would do without the conflicts: 192 against about
130 by our count of CUDA's code, for 512 dot products a lane; q6_K 64, 96 and 64 to 128 for its scales (16 without
the conflicts). By the same count the 16 warps of a multiprocessor issue about as many instructions as the shared
memory serves wavefronts at this size, so the conflicts may cost time the dot products do not hide (an estimate,
not measured); with 256 invocations every lane of a warp reads
another row, twice as many as with 128, which fits q6_K's loss at 32 columns with 256 invocations. And the data says
16 sums a lane are faster than 32 (WG256 against WG128 at 64 columns, BM128+WG256 against WG256), as CUDA keeps 16 under
a cap of 128 registers: the trial's prefetch holds 21 to 42 registers more while the sums are computed.

What round 9 changes (each switchable; round 8's behaviour comes back with `TASLATION_VK_MMQ_SMALL_WG_WIDE=0
TASLATION_VK_MMQ_SMALL_SCALE_LAYOUT=0`, the prefetch's default being round 8's):

1. **The workgroup size by tile width** (`TASLATION_VK_MMQ_SMALL_WG` now for tiles of up to 16 columns, 128;
   `TASLATION_VK_MMQ_SMALL_WG_WIDE`, new, for tiles of 32 and 64 columns, 256; `0` takes what
   `TASLATION_VK_MMQ_SMALL_WG` says for them, round 8). Measured above: 11 % less summed at 32 and at 64 columns.
2. **The scales without bank conflicts** (`TASLATION_VK_MMQ_SMALL_SCALE_LAYOUT`, new, `1`; `0` round 8's): q4_K's d x
   scale and dmin x min and q6_K's 8-bit scales are kept for each sub-block (q6_K: each 16 values) one row after the
   other, so that the consecutive rows of a warp read consecutive words, as CUDA's padded scales are read. q4_K's
   stores stay free of conflicts (an item of the loads is now a row of a sub-block, not a sub-block of a row); q6_K's
   meet an 8-way conflict instead, 2 stores a step against 16 reads (256 invocations). A specialization constant of
   the same modules, so no shader is added; the same sums.
3. **The prefetch as a setting** (`TASLATION_VK_MMQ_SMALL_PREFETCH`, new, `1` every tile as round 8; `2` only tiles of
   up to 16 columns; `0` none, as CUDA): without it no registers are held for the next step while the sums are
   computed, and the latency of the loads is hidden by the other workgroups of the multiprocessor, as CUDA's is; with
   it a multiprocessor may hold fewer workgroups if the registers pass a limit (at 256 invocations, 128 registers a
   lane for 2 workgroups; at 128, 170 for 3 and 128 for 4). Left on by default until measured: where the register
   count does not pass the limit, it hides the loads' latency better. `GGML_VK_PIPELINE_STATS` says the counts.
4. `test-cases.patch`: the perf cases add flash attention of a prompt at the model's shape (24 heads of 128 on 4 KV
   heads, mask, f32 precision, q8_0 K and V, 16, 32 and 64 new tokens on 512, 1024 and 2048 KV rows), to see what
   attention adds to the prompt on each backend; the test cases add q4_K and q6_K with 200 rows (several row tiles,
   the last not full), k = 1024 and 17, 32, 33, 48 and 64 columns. The lavapipe legs run round 8's layout of the
   scales (`forced-nodot-bm32`, `forced-nodot-streamk`), no prefetch (`forced-nodot-bm128`), the prefetch for the
   narrow tiles alone with round 8's 128 invocations for the wide ones (`forced-nodot-streamk`) and the new defaults
   (`forced-nodot`, `forced-nodot-precompile`); their log must say the settings in use (`wg=`, `scale_layout=`,
   `prefetch=` of each `in use` line). No leg is added or lengthened.

Estimates, not measured: from the scale layout q4_K at 64 columns 0 to 10 % less and q6_K 5 to 20 % less (most at
32 and 64 columns with 256 invocations), little at 16 columns or less, nothing where the time is the dot products';
from the prefetch off 0 to 20 % less at 64 columns where the register count limits the workgroups a multiprocessor
holds, and up to 5 % more elsewhere; 128 invocations without the prefetch (`TASLATION_VK_MMQ_SMALL_WG_WIDE=128
TASLATION_VK_MMQ_SMALL_PREFETCH=0`) is the one to try for 64 columns, as it reads half the shared memory a dot product
that 256 invocations read, if its registers then let 3 or 4 workgroups run. The prompt part a line on the sample
set from 52.7 ms to about 50 to 51 with the workgroup size alone and 47 to 50 with the scales too (CUDA 38.9).
Not done: CUDA's K step of 256 values for the weights (the same barriers a 256 values), the sub-block loop left
rolled as CUDA's (an attribute, not a constant: it would take another set of modules; worth it if the counts say
the registers limit), the weights in shared memory twice for one barrier a step (twice the 18 KiB, fewer workgroups
a multiprocessor), BM 128 for tiles of 32 columns alone (2078 against 2143 summed at 32 columns, within the noise,
and slower at 64).

## What round 10 changes: the defaults of round 9 by its measurements, and flash attention of a prompt

Measured on the GTX 1660 Ti with round 9 (the minimum of 3 interleaved runs, us a run): the layout of the scales
without bank conflicts was slower, not faster - q4_K 2560 x 10240 with 16 columns 420 with it against 268 with round
8's layout, summed over the 18 products of the prompt 8173 against 7433 -, and 256 invocations for the wide tiles,
with round 8's layout, paid at 64 columns (q4_K 20480 x 2560: 1282 against 1531 with 128) but not at 32 (q6_K
2560 x 10240: 510 against 455; q4_K 2560 x 10240: 420 against 398). Why the layout is slower is not found; a likely
cause is the stores, which round 9 spread over a row of a sub-block an item (more store instructions and address
arithmetic a step) for reads that the dot products hid already.

Flash attention of a prompt at the model's shape (24 heads of 128 on 4 KV heads, a ratio of 6, mask, f32 precision,
q8_0 K and V, the cache a view as test-backend-ops makes it), us a run:

| KV rows | new tokens | Vulkan (round 9) | CUDA tu11x |
|---|---|---|---|
| 512 | 16 | 86 | 72 |
| 512 | 32 | 158 | 108 |
| 512 | 64 | 357 | 184 |
| 1024 | 16 | 160 | 128 |
| 1024 | 32 | 267 | 196 |
| 1024 | 64 | 521 | 333 |
| 2048 | 16 | 287 | 251 |
| 2048 | 32 | 528 | 456 |
| 2048 | 64 | 985 | 775 |

Over the 24 layers that is about 4 to 5 ms of a prompt of 64 tokens (most layers have a window of 2048 KV rows; a
line meets 300 to 2000). Where they differ, at the pinned release, on this GPU (no matrix cores, so upstream's
scalar shader `flash_attn.comp`, in its integer-dot build where K is q8_0: Q quantized to int8 and K's blocks staged
as int8, V converted to f16 when staged; the CUDA backend's tile kernel `fattn-tile.cuh`, as TASlation's CUDA build
takes it for these GPUs, with K and V first converted to f16):

| | CUDA tile kernel | Vulkan scalar shader (upstream's tuning) |
|---|---|---|
| a block's queries | 32 columns (16 tokens x 2 query heads of a KV head, ratio 6) from 17 tokens, 16 columns (8 x 2) for 9 to 16 | 16 rows of one query head, 8 where there are fewer than 1024 KV rows; the heads of a KV head share a tile only up to 8 tokens |
| threads | 256 (8 warps), 2 blocks a multiprocessor | 128 (4 subgroups of 32, 4 rows each) |
| KV rows a step | 64 (K in steps of 64 of the head) | 32 |
| split along KV | as many parts as fill the multiprocessors, then a combine | as many parts as make 2 workgroups a multiprocessor, rounded down: none where the tiles are 48 or more |
| quantized cache | converted to f16 first, always | dequantized to f16 first from 64 tokens where the cache is one tensor; otherwise int8 dot products for K |

The sums are the same kind (f32 for KQ and the softmax). What differs is the tile: Vulkan's is a quarter of CUDA's
in rows a KV row staged in shared memory serves, so the staging, its barriers and the mask's reads cost each row 2 to
4 times as much; at 512 KV rows the tile of 8 rows makes it 4 times, which fits the gap of 2 times at 64 tokens.

What round 10 changes (each switchable; `TASLATION_VK_MMQ_SMALL_SCALE_LAYOUT=1 TASLATION_VK_MMQ_SMALL_WG_32=0
TASLATION_VK_FA=0` gives round 9 back):

1. **Round 8's layout of the scales by default** (`TASLATION_VK_MMQ_SMALL_SCALE_LAYOUT` `0`; `1` keeps round 9's).
2. **The tiles of 32 columns sized apart** (`TASLATION_VK_MMQ_SMALL_WG_32`, new, `128`; `0`: what
   `TASLATION_VK_MMQ_SMALL_WG_WIDE` says, round 9), and `TASLATION_VK_MMQ_SMALL_WG_WIDE` now for the tiles of 64
   columns alone (`256`). From the figures above (measured, with round 8's layout): at 32 columns 128 invocations
   5 to 11 % less than 256 on the two products measured, at 64 columns 256 invocations 16 % less than 128.
3. **The trial's tiling of flash attention for a prompt** (`TASLATION_VK_FA`, new, `1`, where the trial is on, on
   the scalar path, from `TASLATION_VK_FA_MIN_N` (9) to `TASLATION_VK_FA_MAX_N` (128) new tokens): upstream's shader
   and sums, with other specialization constants and another dispatch, as the CUDA tile kernel lays its tile out:
   - a tile of `TASLATION_VK_FA_BR` rows (32) in `TASLATION_VK_FA_WARPS` subgroups (8: a workgroup of 256, 4 rows a
     subgroup, the same registers a lane as upstream's 16 rows in 4), with `TASLATION_VK_FA_BC` KV rows a step (32,
     upstream's; 64 is CUDA's but doubles the scores a lane holds: a setting to measure). Expected: each KV row
     staged, each barrier and each mask read serve 2 (4 below 1024 KV rows) times the rows, so 20 to 40 % less at
     512 KV rows and 10 to 25 % less at 1024 and 2048 (an estimate, not measured);
   - the query heads of a KV head in one tile with several tokens (`TASLATION_VK_FA_GQA`, `1`: the largest divisor
     of the ratio that fits the rows, here all 6, times 5 tokens: 30 of 32 rows; upstream's own `GQA_TOK` rows,
     which upstream takes only up to 8 tokens): without it a tile of 32 rows of one head would be a quarter empty at
     16 tokens, and the heads of a token share their mask's row. Expected: what keeps the larger tile full; with
     the tile above, the larger part of the gain;
   - the split along KV that ends soonest (`TASLATION_VK_FA_WG_PER_SM` 2 workgroups a multiprocessor,
     `TASLATION_VK_FA_SPLIT_MAX` 8 parts at most; `TASLATION_VK_FA_SPLIT_K` fixes the count; with
     `TASLATION_VK_FA_WG_PER_SM=0` upstream's rule): the count of parts with the fewest waves x (steps a part + 2),
     the fewest of equal cost, its parts rounded up so that no part is added. With 64 tokens and 512 KV rows: 52
     tiles, 2 parts (upstream's tiles of 8 rows: 192, no split). Expected: a few percent, more for 16 tokens (16
     tiles: 3 parts) where the larger tile would leave multiprocessors idle;
   - where the device's shared memory does not hold the tile, its rows are halved, then K/V are not staged; where
     no tiling fits, or the shader's reductions need what the device does not give, upstream's tiling runs.
   With the three, flash attention of a 64-token prompt is expected to take 1 to 2.5 ms less over the 24 layers
   (an estimate); the log says `ggml_vulkan: TASlation flash attention in use (br=... bc=... wg=... gqa_ratio=...
   gqa_tok=... staging=... split_k=...)` once for each tiling that ran.
4. **From how many tokens a quantized cache is dequantized first** (`TASLATION_VK_FA_DEQUANT_MIN_N`, upstream's 64):
   the CUDA build on these GPUs always converts K and V to f16 first; whether that pays on Vulkan below 64 tokens,
   where the int8 dot products for K need Q quantized and K's scales a block, is to be measured (16 and 32). Only
   where the cache is one tensor, as llama.cpp's is: the round-9 perf cases took a view, so the perf cases add
   1024 and 2048 KV rows with 32 and 64 tokens on a cache of one tensor.
5. `TASLATION_VK_FA_STAGING=1` (tests only) stages K and V in shared memory on any device, as upstream does on
   NVIDIA, so that lavapipe runs the path this GPU takes.
6. `test-cases.patch`: FLASH_ATTN_EXT cases at the model's shape with 2, 7, 16, 33 and 64 tokens on 256, 1000 and
   2048 KV rows, q8_0 and f16, mask on, and with ratios of 4 and 8 and 1, sinks, ALiBi, and the cache as one tensor
   (33 and 64 tokens on 2048 rows of q8_0, dequantized first at 64). A new lavapipe leg, `forced-fa`, runs them and
   upstream's FLASH_ATTN_EXT cases with heads of 64 and 32 and 75 tokens (masks, sinks, ALiBi, broadcast along the
   batch) with FP16 on, K/V staged and the trial from 2 tokens; `forced-nodot-bm128` runs the same cases with FP16
   off, tiles of 16 rows in 4 subgroups and one head, 64 KV rows a step and 3 parts along KV. The legs
   `forced-nodot-bm32` and `forced-nodot-streamk` keep round 9's layout of the scales covered, and
   `forced-nodot-streamk` the tiles of 32 columns sized by `TASLATION_VK_MMQ_SMALL_WG_WIDE`.

No shader is added: the new tilings are specialization constants of upstream's flash attention modules, which the
precompile already compiles to SPIR-V ahead; their pipelines, made from a graph's settings as upstream's are, are
compiled when a graph first asks for them. Not done: the K step of 64 of the head (CUDA's `nbatch_K`; the shader
stages a KV row whole), VKQ in f16 as CUDA keeps it (halves the registers of the output; changes the sums), and
the tile of up to 8 tokens (upstream already packs the heads there; `TASLATION_VK_FA_MIN_N=2` takes the trial's
tiling from 2 tokens, to be measured).

## Release defaults (2.13.0)

From 2.13.0 on the patch is TASlation's translation program on Windows (one Vulkan build for every GPU; the CUDA
build is no longer installed there), with the defaults of the table below and no variable set by TASlation:
`TASLATION_VK_FA` 0 (round 10's tiling of flash attention measured correct, and slower: summed 6330 us with it
against 6284 us without, and no gain on the sample set), `TASLATION_VK_MMQ_SMALL_SCALE_LAYOUT`
0, `TASLATION_VK_MMQ_SMALL_WG` 128, `TASLATION_VK_MMQ_SMALL_WG_32` 128, `TASLATION_VK_MMQ_SMALL_WG_WIDE` 256, and the
precompile on (`TASLATION_VK_PRECOMPILE` 1) with no graph waiting for it (`TASLATION_VK_PRECOMPILE_WAIT` 0, round 8).

Measured on the GeForce GTX 1660 Ti with the public sample pages: 52.7 + 71.8 ms a line with this build, against
38.9 + 69.0 with TASlation's CUDA build of 2.12.0 (`../engine-tu11x/`), and with the GPU's clocks held low 72 + 83
against 56 + 96; the same translation quality; the translation program's start about 4.7 s. Where the trial is off
(every GPU but an NVIDIA GPU without matrix cores) the DLL runs upstream's code paths, as the official one does.

## Settings

Read once when the Vulkan device is made (at the program's start). A value that is not a number is ignored (the
default is used); a value outside its range is clamped; both are said in the log. When the trial is on, the log
has the lines `ggml_vulkan: TASlation small-n on: ...`, `ggml_vulkan: TASlation small-n matmul on: ...`,
`ggml_vulkan: TASlation precompile on: ...`, `ggml_vulkan: TASlation q4_K mat-vec on: ...`,
`ggml_vulkan: TASlation n=1 MMVQ on: ...`, `ggml_vulkan: TASlation flash attention on: ...` and
`ggml_vulkan: TASlation graph replay on` with every value in use.

| Variable | Default | Range | What it does |
|---|---|---|---|
| `TASLATION_VK_SMALL_N` | (by device) | `0` or `1` | Unset: on for an NVIDIA GPU without matrix cores, off for every other device. `1`: on for every device (the tests on lavapipe use it). `0`: off: the build behaves as the official one. |
| `TASLATION_VK_MMV_MAX_COLS` | `8` | 1..8 | The most columns the matrix-vector path takes (upstream: 8); q4_K and q6_K from `TASLATION_VK_MMQ_SMALL_MIN_N` columns go to the small-n integer matmul first. |
| `TASLATION_VK_MMVQ_ROWS` | `4` | 0..8 | Rows a workgroup of the integer-dot matrix-vector shaders computes when there are at least `TASLATION_VK_MMV_ROWS_FROM_COLS` columns; `0` keeps upstream's (1 for the K-quants on NVIDIA). |
| `TASLATION_VK_MMV_ROWS_FROM_COLS` | `2` | 1..8 | From how many columns `TASLATION_VK_MMVQ_ROWS` applies (1 would change n = 1 too). |
| `TASLATION_VK_MMVQ_Q6K` | `0` | 0..1 | `1`: q6_K matrices take the integer-dot matrix-vector path for n >= 2, as other K-quants do (upstream: Intel only). |
| `TASLATION_VK_NARROW_N` | `32` | 0..64 | Largest n given a narrow tile; `0`: no narrow tiles (the 32 x 32 tile as upstream). Tiles of 8 (only where `TASLATION_VK_MMV_MAX_COLS` < 8), 16, 32 and, above 32, 64 columns. |
| `TASLATION_VK_NARROW_BM` | `64` | 16..128 | Rows of a narrow tile, rounded down to a power of two (16, 32, 64, 128); the workgroup has twice as many invocations. |
| `TASLATION_VK_SPLIT_K_MAX` | `8` | 1..16 | The most parts k is split into for few columns; `1`: no split. |
| `TASLATION_VK_SPLIT_K_WG_PER_SM` | `8` | 2..64 | Workgroups a multiprocessor should get; split-k starts where the tiles are fewer than half of this many per multiprocessor. |
| `TASLATION_VK_SPLIT_K_MIN_K` | `2048` | 256..16777216 | Smallest k that is split. |
| `TASLATION_VK_SPLIT_K_MAX_N` | `32` | 1..256 | Largest n that is split by this rule (above it upstream's own rule for n >= BN applies). |
| `TASLATION_VK_MMQ_SMALL` | `1` | 0..1 | `0`: no small-n integer matmul (q4_K and q6_K go to the paths of 1-4). Off by itself where the device has no signed integer dot product. |
| `TASLATION_VK_MMQ_SMALL_MIN_N` | `5` | 1..128 | Fewest columns that go to the small-n integer matmul (below it: the matrix-vector path). |
| `TASLATION_VK_MMQ_SMALL_MAX_N` | `128` | 1..128 | Most columns that go to the small-n integer matmul (above it: the matrix-matrix path); above 64, tiles of 64 columns side by side (measured: n = 128 110 ms against 130 ms with 64). |
| `TASLATION_VK_MMQ_SMALL_BM` | `64` | 32..128 | Weight rows of its tile, rounded down to a power of two (32, 64, 128); lowered for a tile width the device's shared memory does not hold. |
| `TASLATION_VK_MMQ_SMALL_BN` | `0` | 0..64 | `0`: the tile width from n (8, 16, 32, 64, the smallest that holds n); otherwise that width, rounded down to a power of two, at least 8. |
| `TASLATION_VK_MMQ_SMALL_SPLIT_K` | `0` | 0..16 | `0`: stream-k, or (with `TASLATION_VK_MMQ_SMALL_STREAM_K=0`) split k where the tiles are fewer than the workgroups held at once; otherwise k is split into this many parts (fewer where k is short) and stream-k is not used. |
| `TASLATION_VK_MMQ_SMALL_WG_PER_SM` | `0` | 0..64 | Workgroups of the small-n integer matmul a multiprocessor holds at once, for its stream-k and split-k rules; `0`: from the tile (512 invocations, and what 64 KiB of shared memory hold; 4 for the round-5 tile, 2 for 256 invocations). |
| `TASLATION_VK_MMQ_SMALL_WG` | `128` | 0..256 | Invocations a workgroup of the small-n integer matmul for tiles of up to 16 columns (round 9; before, for every width): below 256 (the default): 128 (measured faster than 256 at 16 columns too, round 7); 256: 256 (CUDA's layout: lane = row, warp = column); `0`: round 6's rule, 256 for these tiles and, where `TASLATION_VK_MMQ_SMALL_WG_WIDE` is 0, 128 for the wider ones. |
| `TASLATION_VK_MMQ_SMALL_WG_32` | `128` | 0..256 | Invocations a workgroup for tiles of 32 columns (round 10): below 256 (the default): 128 (measured faster than 256 at 32 columns with round 8's layout of the scales); 256: 256; `0`: what `TASLATION_VK_MMQ_SMALL_WG_WIDE` says for them (round 9). |
| `TASLATION_VK_MMQ_SMALL_WG_WIDE` | `256` | 0..256 | Invocations a workgroup for tiles of 64 columns, and of 32 where `TASLATION_VK_MMQ_SMALL_WG_32` is 0 (round 9: 32 and 64): 256 (the default; measured faster than 128 at 64 columns), below 256: 128; `0`: what `TASLATION_VK_MMQ_SMALL_WG` says for them (round 8: 128 with its default). |
| `TASLATION_VK_MMQ_SMALL_SCALE_LAYOUT` | `0` | 0..1 | `0`: a row's scales of the weights side by side in shared memory (round 8; 4-way conflicts on q4_K's reads, 8-way on q6_K's; measured faster, round 10); `1`: one row after the other for each sub-block (q6_K: each 16 values), read by a warp's consecutive rows without bank conflicts (round 9). The same sums either way. |
| `TASLATION_VK_MMQ_SMALL_PREFETCH` | `1` | 0..2 | `1`: the global loads of the next 128 values issued into registers before the current ones are computed, every tile (round 8); `2`: only for tiles of up to 16 columns; `0`: never, each step loaded just before it is stored, as CUDA's MMQ (fewer registers). The same sums either way. |
| `TASLATION_VK_MMQ_SMALL_Q4K_PACKED` | `1` | 0..1 | `1`: q4_K's nibbles kept packed in shared memory, as CUDA keeps them, split at the dot (measured faster at 16 columns); `0`: unpacked to int8 when stored, as before round 6. |
| `TASLATION_VK_MMQ_SMALL_STREAM_K` | `1` | 0..1 | `1`: stream-k where the tiles fill less than 90 % of the last wave and k >= 512, within the two limits below; `0`: the split-k rule of round 5 everywhere. |
| `TASLATION_VK_MMQ_SMALL_STREAM_K_MAX_N` | `32` | 1..128 | The most columns that may take stream-k (above: the split-k rule of round 5); measured slower at 64 columns (round 7). |
| `TASLATION_VK_MMQ_SMALL_STREAM_K_MAX_M` | `4096` | 0..16777216 | For tiles wider than 16 columns, stream-k only below this many weight rows (measured slower for 4096 rows at 32 columns); `0`: no limit. |
| `TASLATION_VK_MMVQ_MIN_K` | `4096` | 0..16777216 | n = 1 on NVIDIA: the largest k kept on the float matrix-vector path (upstream: 4096); `0` takes the integer-dot one for every k (q6_K only with `TASLATION_VK_MMVQ_Q6K=1`). |
| `TASLATION_VK_MMV_Q4K` | `0` | 0..1 | `1`: one column of q4_K that item 10 does not take goes to the trial's q4_K matrix-vector product (item 7); `0`: to upstream's float path. |
| `TASLATION_VK_MMV_Q4K_ROWS` | `4` | 1..8 | Rows a workgroup of the q4_K matrix-vector product computes, rounded down to a power of two (1, 2, 4, 8). |
| `TASLATION_VK_MMV_Q4K_WG` | `0` | 0..128 | Its invocations a workgroup: `0` 64 for k <= 4096 and 128 above; otherwise 32, 64 or 128 (rounded down to a power of two, at least 32). |
| `TASLATION_VK_MMVQ_CUDA` | `1` | 0..1 | `0`: no port of the CUDA backend's one-column matrix-vector product (item 10). Off by itself where the device has no signed integer dot product or no subgroup arithmetic. |
| `TASLATION_VK_MMVQ_CUDA_Q6K` | `1` | 0..1 | `0`: q6_K stays on upstream's paths; only q4_K takes item 10. |
| `TASLATION_VK_MMVQ_CUDA_WARPS` | `2` | 1..4 | Warps of 32 invocations a workgroup of item 10, rounded down to a power of two (1, 2, 4); CUDA's 2 on Turing. |
| `TASLATION_VK_MMVQ_CUDA_ROWS` | `4` | 1..4 | Rows a workgroup of item 10 computes, rounded down to a power of two (1, 2, 4); as many as warps where k is short. CUDA's 1; 4 measured fastest on a GTX 1660 Ti (item 10). |
| `TASLATION_VK_GRAPH_REPLAY` | (by device) | `0` or `1` | Unset: on where the trial is on (`TASLATION_VK_SMALL_N`), off elsewhere. `1`: on for every device; `0`: off (every graph recorded, as upstream). |
| `TASLATION_VK_HOST_TIMING` | `0` | 0..1 | `1`: one line a graph with the host's times (item 9), on any device. |
| `TASLATION_VK_PRECOMPILE` | `1` | 0..1 | Where the trial is on: `1` compiles its pipelines and upstream's of a dense model's ops ahead on worker threads (round 7) while graphs run (round 8); `0`: each pipeline when a graph first asks for it, as upstream. |
| `TASLATION_VK_PRECOMPILE_THREADS` | `0` | 0..64 | Threads of the precompile; `0`: the processor's threads, 1 to 8 (round 7: half of them). On Windows they run below normal priority. |
| `TASLATION_VK_PRECOMPILE_WAIT` | `0` | 0..1 | `0`: no graph waits for the precompile; a graph compiles a pipeline it needs that is not yet compiled, or waits for the worker compiling it (round 8). `1`: the first graph waits until every worker is done (round 7; the lavapipe leg `forced-nodot-precompile` and run 12 below use it). The backend's end waits either way. |
| `TASLATION_VK_FA` | `0` | 0..1 | Where the trial is on: `1` takes the trial's tiling of flash attention (round 10) for a prompt on the scalar path (no matrix cores; measured correct but slower, "Release defaults (2.13.0)"); `0` (the default since 2.13.0): upstream's tiling and split, as round 9. |
| `TASLATION_VK_FA_MIN_N` | `9` | 2..4096 | Fewest new tokens (query rows of a head) that take it; below, upstream's (which packs the heads of a KV head up to 8 tokens). |
| `TASLATION_VK_FA_MAX_N` | `128` | 2..4096 | Most new tokens that take it. |
| `TASLATION_VK_FA_BR` | `32` | 0..64 | Query rows of a tile, rounded down to a multiple of the subgroups (halved where shared memory does not hold it); `0`: upstream's (8 below 1024 KV rows, else 16). |
| `TASLATION_VK_FA_WARPS` | `8` | 0..16 | Subgroups a workgroup, each a group of the rows; `0`: upstream's (4 on NVIDIA). |
| `TASLATION_VK_FA_BC` | `32` | 0..64 | KV rows a step, rounded down to a power of two, at least 16; `0`: upstream's (32). |
| `TASLATION_VK_FA_GQA` | `1` | 0..1 | `1`: the query heads of a KV head in one tile's rows, with as many tokens as fill it (the largest divisor of the ratio that fits the rows); `0`: one head a tile. |
| `TASLATION_VK_FA_WG_PER_SM` | `2` | 0..16 | Workgroups a multiprocessor holds, for the split along KV that ends soonest; `0`: upstream's split rule. |
| `TASLATION_VK_FA_SPLIT_MAX` | `8` | 1..16 | Most parts along KV that rule takes. |
| `TASLATION_VK_FA_SPLIT_K` | `0` | 0..16 | `0`: the rule; otherwise this many parts along KV (fewer where KV is short). |
| `TASLATION_VK_FA_DEQUANT_MIN_N` | `64` | 1..16777216 | Where the trial is on: from how many new tokens a quantized cache of one tensor is dequantized to f16 before flash attention (upstream: 64). |
| `TASLATION_VK_FA_STAGING` | `0` | 0..1 | For tests only: `1` stages K and V of the trial's tiling in shared memory on any device (upstream does on NVIDIA). |
| `TASLATION_VK_MMQ_SMALL_NODOT` | `0` | 0..1 | For tests only: `1` takes the build of the small-n integer matmul without integer dot products, also where the device has them. |
| `TASLATION_VK_MMVQ_CUDA_NODOT` | `0` | 0..1 | For tests only: `1` takes the build of item 10 without integer dot products, also where the device has them (and where it has none). |
| `TASLATION_VK_SHADER_CORES` | `0` | 0..1024 | For tests only: the multiprocessor count the schedules assume where the device does not say it (lavapipe); `0` keeps the device's own. |

Upstream's own variables still work (`GGML_VK_DISABLE_INTEGER_DOT_PRODUCT`, `GGML_VK_DISABLE_NARROW_MUL_MAT` - the
latter also removes the narrow tiles -, `GGML_VK_PERF_LOGGER`, `GGML_VK_DISABLE_CODEGEN`, ...).

## Measuring

`GGML_VK_PERF_LOGGER=1` names each matrix product `MUL_MAT_VEC` up to the column limit in use and `MUL_MAT` above it,
with m, n, k and the time (the name follows the column limit only: q4_K and q6_K from
`TASLATION_VK_MMQ_SMALL_MIN_N` columns run the small-n integer matmul under either name). Settings worth trying one
at a time from the defaults: `TASLATION_VK_MMQ_SMALL` 0, 1; `TASLATION_VK_MMQ_SMALL_BM` 32, 64, 128 (128 most
likely at n = 17..64); `TASLATION_VK_MMQ_SMALL_MAX_N` 64, 128 (n = 65..128); `TASLATION_VK_MMQ_SMALL_WG_PER_SM` 0,
2, 3, 4, 8; `TASLATION_VK_MMQ_SMALL_SPLIT_K` 0, 1, 2, 4; `TASLATION_VK_MMQ_SMALL_STREAM_K` 0, 1 (with
`TASLATION_VK_MMQ_SMALL_STREAM_K_MAX_N` 16, 32, 128 and `TASLATION_VK_MMQ_SMALL_STREAM_K_MAX_M` 0, 4096);
`TASLATION_VK_MMQ_SMALL_WG` 0, 128, 256; `TASLATION_VK_MMQ_SMALL_WG_32` 0, 128, 256;
`TASLATION_VK_MMQ_SMALL_WG_WIDE` 0, 128, 256;
`TASLATION_VK_MMQ_SMALL_SCALE_LAYOUT` 0, 1; `TASLATION_VK_MMQ_SMALL_PREFETCH` 0, 1, 2; `TASLATION_VK_MMQ_SMALL_Q4K_PACKED` 0, 1; `TASLATION_VK_MMVQ_MIN_K` 4096, 0 (generation; unlike
`GGML_VK_FORCE_MMVQ=1` it leaves q6_K, among them the 107520 x 2560 output matrix, on the float path);
`TASLATION_VK_MMV_MAX_COLS` 2, 4, 8; `TASLATION_VK_MMVQ_ROWS` 0, 2, 4, 8; `TASLATION_VK_MMVQ_Q6K` 0, 1;
`TASLATION_VK_NARROW_BM` 32, 64, 128; `TASLATION_VK_NARROW_N` 0, 32, 64; `TASLATION_VK_SPLIT_K_MAX` 1, 4, 8, 16;
`TASLATION_VK_SPLIT_K_WG_PER_SM` 4, 8, 16; for flash attention of a prompt `TASLATION_VK_FA` 0, 1,
`TASLATION_VK_FA_BR` 16, 32, 64, `TASLATION_VK_FA_WARPS` 4, 8, `TASLATION_VK_FA_BC` 32, 64, `TASLATION_VK_FA_GQA`
0, 1, `TASLATION_VK_FA_WG_PER_SM` 0, 2, 3, `TASLATION_VK_FA_SPLIT_MAX` 1, 4, 8, `TASLATION_VK_FA_MIN_N` 2, 9,
`TASLATION_VK_FA_DEQUANT_MIN_N` 16, 32, 64 (the cache as one tensor); for generation `TASLATION_VK_MMVQ_CUDA` 0, 1, `TASLATION_VK_MMVQ_CUDA_Q6K`
0, 1, `TASLATION_VK_MMVQ_CUDA_WARPS` 1, 2, 4, `TASLATION_VK_MMVQ_CUDA_ROWS` 1, 2, 4, `TASLATION_VK_MMV_Q4K` 0, 1 (with
`TASLATION_VK_MMVQ_CUDA=0`), `TASLATION_VK_MMV_Q4K_ROWS` 1, 2, 4, 8, `TASLATION_VK_MMV_Q4K_WG` 32, 64, 128 and
`TASLATION_VK_GRAPH_REPLAY` 0, 1 (with
`TASLATION_VK_HOST_TIMING=1` to see where the host's time goes; the perf logger turns the replay off). A setting kept for use is first checked on the GPU as below (the small-n
integer matmul uses the q8_1 activations of upstream's MMQ path, so it is as exact as that path, not as the
matrix-vector path in f16).

## Checking on a real GPU

Unpack `taslation-test-backend-ops-b13435-small-n` into an empty folder of its own (its `ggml-vulkan.dll` belongs to
its `test-backend-ops.exe` alone; the Visual C++ runtime and the GPU's Vulkan driver are needed) and run in
PowerShell from that folder, with no other program using the GPU. The cases are those of upstream's test-backend-ops
plus `test-cases.patch` (q4_K and q6_K with 1 to 129 columns, k = 2560, 3072, 10240, and the translation model's
few-row shapes 2560 x 10240 and 2560 x 3072 and 6170 rows with 2 to 64 columns, 200 rows with 17 to 64 columns over
several row tiles, where this GPU takes the stream-k
decomposition with ranges that end within a tile and ranges over several tiles; one column of q4_K with a
residual and a bias added in the matmul; the ops upstream's generated epilogues fuse, after q4_K and q6_K matmuls
the trial's shaders take). Each line clears the trial's settings first, so that only those named are
in use:

```powershell
function Clear-TasVk { Get-ChildItem Env:TASLATION_VK_* | ForEach-Object { Remove-Item "Env:$($_.Name)" } }
$p = 'type_a=(q4_K|q6_K),'

# 1. the trial as it runs on this GPU (defaults), every MUL_MAT case, then as upstream (TASLATION_VK_SMALL_N=0)
Clear-TasVk; .\test-backend-ops.exe test -o MUL_MAT -b Vulkan0 2>&1 | Tee-Object default.log
Clear-TasVk; $env:TASLATION_VK_SMALL_N = '0'; .\test-backend-ops.exe test -o MUL_MAT -b Vulkan0 2>&1 | Tee-Object upstream.log
# 2. the small-n integer matmul from one column up to 128
Clear-TasVk; $env:TASLATION_VK_MMQ_SMALL_MIN_N = '1'; $env:TASLATION_VK_MMQ_SMALL_MAX_N = '128'
.\test-backend-ops.exe test -o MUL_MAT -b Vulkan0 -p $p 2>&1 | Tee-Object min-n-1.log
# 3. each tile width alone (BN 8, 16, 32, 64)
foreach ($bn in 8, 16, 32, 64) {
  Clear-TasVk; $env:TASLATION_VK_MMQ_SMALL_MIN_N = '1'; $env:TASLATION_VK_MMQ_SMALL_MAX_N = '128'
  $env:TASLATION_VK_MMQ_SMALL_BN = "$bn"
  .\test-backend-ops.exe test -o MUL_MAT -b Vulkan0 -p $p 2>&1 | Tee-Object "bn-$bn.log"
}
# 4. the row tile 32 and 128
foreach ($bm in 32, 128) {
  Clear-TasVk; $env:TASLATION_VK_MMQ_SMALL_MIN_N = '1'; $env:TASLATION_VK_MMQ_SMALL_MAX_N = '128'
  $env:TASLATION_VK_MMQ_SMALL_BM = "$bm"
  .\test-backend-ops.exe test -o MUL_MAT -b Vulkan0 -p $p 2>&1 | Tee-Object "bm-$bm.log"
}
# 5. split-k fixed to 1 (none) and 3
foreach ($sk in 1, 3) {
  Clear-TasVk; $env:TASLATION_VK_MMQ_SMALL_MIN_N = '1'; $env:TASLATION_VK_MMQ_SMALL_MAX_N = '128'
  $env:TASLATION_VK_MMQ_SMALL_SPLIT_K = "$sk"
  .\test-backend-ops.exe test -o MUL_MAT -b Vulkan0 -p $p 2>&1 | Tee-Object "split-k-$sk.log"
}
# 6. one column on the integer-dot matrix-vector path for every k (the setting for generation)
Clear-TasVk; $env:TASLATION_VK_MMVQ_MIN_K = '0'; .\test-backend-ops.exe test -o MUL_MAT -b Vulkan0 2>&1 | Tee-Object mmvq-min-k-0.log
# 7. the q4_K matrix-vector product of round 4 with each row count and workgroup size, with the fused adds
foreach ($rows in 1, 2, 4, 8) { foreach ($wg in 32, 64, 128) {
  Clear-TasVk; $env:TASLATION_VK_MMVQ_CUDA = '0'; $env:TASLATION_VK_MMV_Q4K = '1'
  $env:TASLATION_VK_MMV_Q4K_ROWS = "$rows"; $env:TASLATION_VK_MMV_Q4K_WG = "$wg"
  .\test-backend-ops.exe test -o 'MUL_MAT,MUL_MAT_ADD,MUL_MAT_ADD_ADD' -b Vulkan0 -p 'type_a=q4_K,' 2>&1 | Tee-Object "mmv-q4k-r$rows-wg$wg.log"
} }
# 8. the port of the CUDA backend's one-column product with each warp and row count, with the fused adds
foreach ($warps in 1, 2, 4) { foreach ($rows in 1, 2, 4) {
  Clear-TasVk; $env:TASLATION_VK_MMVQ_CUDA_WARPS = "$warps"; $env:TASLATION_VK_MMVQ_CUDA_ROWS = "$rows"
  .\test-backend-ops.exe test -o 'MUL_MAT,MUL_MAT_ADD,MUL_MAT_ADD_ADD' -b Vulkan0 -p 'type_a=(q4_K|q6_K),' 2>&1 | Tee-Object "mmvq-cuda-w$warps-r$rows.log"
} }
# 9. upstream's generated epilogues around the trial's shaders (defaults), and with them off
Clear-TasVk; .\test-backend-ops.exe test -o 'MUL_MAT_EPILOGUE,EPILOGUE_ALIAS' -b Vulkan0 2>&1 | Tee-Object epilogue.log
Clear-TasVk; $env:GGML_VK_DISABLE_CODEGEN = '1'
.\test-backend-ops.exe test -o 'MUL_MAT_EPILOGUE,EPILOGUE_ALIAS' -b Vulkan0 2>&1 | Tee-Object epilogue-off.log
Remove-Item Env:GGML_VK_DISABLE_CODEGEN; Clear-TasVk
# 10. round 6: the small-n integer matmul with each workgroup size, q4_K packed and unpacked, stream-k on and off
foreach ($wg in 128, 256) { foreach ($pk in 0, 1) { foreach ($sk in 0, 1) {
  Clear-TasVk; $env:TASLATION_VK_MMQ_SMALL_MIN_N = '1'; $env:TASLATION_VK_MMQ_SMALL_MAX_N = '128'
  $env:TASLATION_VK_MMQ_SMALL_WG = "$wg"; $env:TASLATION_VK_MMQ_SMALL_Q4K_PACKED = "$pk"; $env:TASLATION_VK_MMQ_SMALL_STREAM_K = "$sk"
  $env:TASLATION_VK_MMQ_SMALL_STREAM_K_MAX_N = '128'; $env:TASLATION_VK_MMQ_SMALL_STREAM_K_MAX_M = '0'
  .\test-backend-ops.exe test -o MUL_MAT -b Vulkan0 -p $p 2>&1 | Tee-Object "r6-wg$wg-pk$pk-sk$sk.log"
} } }
# 11. stream-k with fewer and more workgroups a multiprocessor than the tile's own (ranges over several tiles)
foreach ($per in 1, 3, 8) {
  Clear-TasVk; $env:TASLATION_VK_MMQ_SMALL_MIN_N = '1'; $env:TASLATION_VK_MMQ_SMALL_MAX_N = '128'
  $env:TASLATION_VK_MMQ_SMALL_WG_PER_SM = "$per"
  $env:TASLATION_VK_MMQ_SMALL_STREAM_K_MAX_N = '128'; $env:TASLATION_VK_MMQ_SMALL_STREAM_K_MAX_M = '0'
  .\test-backend-ops.exe test -o MUL_MAT -b Vulkan0 -p $p 2>&1 | Tee-Object "r6-per-sm-$per.log"
}
# 12. round 7: the precompile, then every q4_K and q6_K case and the ops after them: nothing may be compiled later
#     (the first graph waits for it, so that a pipeline the list lacks is said as compiled after it)
Clear-TasVk; $env:TASLATION_VK_PRECOMPILE_WAIT = '1'; .\test-backend-ops.exe test -o 'MUL_MAT,MUL_MAT_ADD,MUL_MAT_ADD_ADD' -b Vulkan0 -p $p 2>&1 | Tee-Object precompile.log
Select-String -Path precompile.log -Pattern 'TASlation precompile|compiled after the precompile'
Clear-TasVk; $env:TASLATION_VK_PRECOMPILE = '0'
.\test-backend-ops.exe test -o 'MUL_MAT,MUL_MAT_ADD,MUL_MAT_ADD_ADD' -b Vulkan0 -p $p 2>&1 | Tee-Object precompile-off.log
# 13. round 9: the layouts of the scales, the prefetch and the workgroup size of the wide tiles
foreach ($sl in 0, 1) { foreach ($pf in 0, 1, 2) { foreach ($ww in 128, 256) {
  Clear-TasVk; $env:TASLATION_VK_MMQ_SMALL_MIN_N = '1'; $env:TASLATION_VK_MMQ_SMALL_MAX_N = '128'
  $env:TASLATION_VK_MMQ_SMALL_SCALE_LAYOUT = "$sl"; $env:TASLATION_VK_MMQ_SMALL_PREFETCH = "$pf"; $env:TASLATION_VK_MMQ_SMALL_WG_WIDE = "$ww"
  .\test-backend-ops.exe test -o MUL_MAT -b Vulkan0 -p $p 2>&1 | Tee-Object "r9-sl$sl-pf$pf-ww$ww.log"
} } }
# 14. round 10: the tiles of 32 columns with each workgroup size, and flash attention of a prompt with the trial's
#     tiling (defaults, from 2 tokens, one head a tile, the smaller tile, 64 KV rows a step, a fixed split, the cache
#     dequantized first from 16 tokens) and with it off
foreach ($w32 in 0, 128, 256) {
  Clear-TasVk; $env:TASLATION_VK_MMQ_SMALL_WG_32 = "$w32"
  .\test-backend-ops.exe test -o MUL_MAT -b Vulkan0 -p $p 2>&1 | Tee-Object "r10-wg32-$w32.log"
}
$fa = 'hsk=(64|128),hsv=(64|128),'
$faRuns = [ordered]@{
  'default'   = @{}
  'min-n-2'   = @{ TASLATION_VK_FA_MIN_N = '2' }
  'gqa-0'     = @{ TASLATION_VK_FA_GQA = '0' }
  'br-16'     = @{ TASLATION_VK_FA_BR = '16'; TASLATION_VK_FA_WARPS = '4' }
  'bc-64'     = @{ TASLATION_VK_FA_BC = '64' }
  'split-3'   = @{ TASLATION_VK_FA_SPLIT_K = '3' }
  'dequant-16' = @{ TASLATION_VK_FA_DEQUANT_MIN_N = '16' }
  'off'       = @{ TASLATION_VK_FA = '0' }
}
foreach ($name in $faRuns.Keys) {
  Clear-TasVk
  foreach ($kv in $faRuns[$name].GetEnumerator()) { Set-Item "Env:$($kv.Key)" $kv.Value }
  .\test-backend-ops.exe test -o FLASH_ATTN_EXT -b Vulkan0 -p $fa 2>&1 | Tee-Object "r10-fa-$name.log"
}
Clear-TasVk
Select-String -Path r10-fa-*.log -Pattern 'TASlation flash attention in use' | Select-Object -First 40
```

A run passes when every case line ends in `OK` (a `FAIL` line names the case and its error against the CPU; cases
the backend does not support are said as such and are not failures), and the run ends with `2/2 backends passed`
and `OK`. `Select-String -Path *.log -Pattern 'FAIL|backends passed'` lists both at once. That the trial's paths ran
is in the log's first lines: `ggml_vulkan: TASlation small-n on: ...` and `ggml_vulkan: TASlation small-n matmul
on: ...` with the values in use, and from runs 2 to 5, 10 and 11 one `ggml_vulkan: TASlation small-n matmul in use (...)`
line for each type and tile width that ran (in run 3 only the width set; in run 4 with `bm=32` or `bm=128`; in run 5
with `split_k=1` or `split_k=3` where k allows and `stream_k=0`; in run 10 with `wg=128` or `wg=256` for the tiles
of up to 16 columns, `wg=128` for those of 32 and `wg=256` for those of 64, `packed` for q4_K where set; in run 13 with `scale_layout=` as
set, `wg=` as set for the tiles of 32 and 64 columns, and `prefetch=1` for every tile with 1, for the tiles of up to
16 columns alone with 2, for none with 0; in run 14 `wg=` as set for the tiles of 32 columns, the tiles of 64
with 256 where it is not 0, and every tile with `scale_layout=0`); runs 2 to 4, 10 with stream-k on and 11 have a `ggml_vulkan: TASlation small-n matmul stream-k in
use (...)` line for q4_K and q6_K, runs 5 and 10 with stream-k off none. Run 1 with `TASLATION_VK_SMALL_N=0` has neither line. Run 14's flash attention runs have
`ggml_vulkan: TASlation flash attention in use (br=... gqa_ratio=... gqa_tok=..., first n=... kv=... split_k=...)`
lines for the cases of 9 to 128 tokens (2 to 128 with `min-n-2`; `gqa_ratio=6 gqa_tok=5` for the model's shape by
default, `gqa_ratio=1` with `gqa-0`, `br=16` with `br-16`, `bc=64` with `bc-64`, `split_k=3` where KV allows with
`split-3`), the run `off` none, and every case `OK`. Run 7 has
one `ggml_vulkan: TASlation q4_K mat-vec in use (rows=R wg=W, ...)` line with the values set; runs 1 and 8 have
`ggml_vulkan: TASlation n=1 MMVQ in use (q4_K warps=W rows=R, ...)` lines for q4_K and q6_K (in run 8 with the
warps set, and the rows set or, where k is short, as many rows as warps); run 9 has them too (with 5 and 8 columns
the small-n integer matmul's lines as well). Every run but the one of run 12 with `TASLATION_VK_PRECOMPILE=0` has
`ggml_vulkan: TASlation precompile: N pipelines in X ms (threads T), ...` before its first case; run 12 must end
with `ggml_vulkan: TASlation precompile: 0 pipelines compiled after it (0 of the trial's), ...` and have no
`compiled after the precompile` line (where it has one, that line names the pipeline the list lacks), and its run
with the precompile off neither line.

The precompile is timed with llama-server of the official package for b13435 (`llama-b13435-bin-win-vulkan-x64.zip`)
with the trial's `ggml-vulkan.dll` dropped over its own, in a folder of its own, and the translation model, from
its launch to the first `200` of `/health` (it answers `503` while it loads and warms up), then the first request,
three times with the precompile on (as round 8 runs it, and with round 7's wait) and off. Run it with TASlation closed (it uses the GPU and a port), and add the
flags TASlation starts the server with where they differ:

```powershell
$server = 'C:\path\to\llama-vulkan-trial\llama-server.exe'
$model = 'C:\path\to\the-model.gguf'
$body = @{ prompt = 'Translate into English: Good morning. It is raining again today.'; n_predict = 32; temperature = 0 } | ConvertTo-Json
foreach ($pc in '1-0', '1-1', '0-0') { foreach ($run in 1, 2, 3) {
  Clear-TasVk; $env:TASLATION_VK_PRECOMPILE = $pc.Split('-')[0]; $env:TASLATION_VK_PRECOMPILE_WAIT = $pc.Split('-')[1]
  $sw = [Diagnostics.Stopwatch]::StartNew()
  $proc = Start-Process -FilePath $server -PassThru -NoNewWindow -RedirectStandardError "server-pc$pc-$run.log" `
    -ArgumentList '-m', $model, '-ngl', '99', '-fa', 'on', '-ctk', 'q8_0', '-ctv', 'q8_0', '--host', '127.0.0.1', '--port', '8099'
  do {
    Start-Sleep -Milliseconds 20
    try { $ok = (Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 http://127.0.0.1:8099/health).StatusCode -eq 200 } catch { $ok = $false }
  } until ($ok -or $sw.Elapsed.TotalSeconds -gt 180)
  $ready = [int]$sw.Elapsed.TotalMilliseconds
  $sw.Restart()
  $r = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8099/completion -Body $body -ContentType 'application/json'
  $first = [int]$sw.Elapsed.TotalMilliseconds
  Stop-Process -Id $proc.Id; $proc.WaitForExit()
  "precompile-wait=$pc run=$run ready $ready ms, first request $first ms (prompt $([int]$r.timings.prompt_ms) ms, answer $([int]$r.timings.predicted_ms) ms)"
} }
Clear-TasVk
Select-String -Path server-pc1-*.log -Pattern 'TASlation precompile|compiled after the precompile|during the precompile'
```

The first run of each setting also pays for the driver's own cache of pipelines being filled; the second and
third say what a start costs from then on. The precompile pays where `first request` drops by more than `ready`
grows; the requests after the first are timed by TASlation's own measurement of the sample set as before.

The graph replay is checked with llama.cpp's own decode and the translation model (its GGUF file; `$model` below):
`test-tas-decode.exe` decodes the same 8 tokens and then 63 steps of one token (one of three in the middle, so
that the graph changes and comes back), the tokens drawn from a seed, and writes the logits of every step. The
replay must not change a single bit of them, and the second run must say that graphs were replayed:

```powershell
$model = 'C:\path\to\the-model.gguf'
Clear-TasVk; $env:TASLATION_VK_GRAPH_REPLAY = '0'
.\test-tas-decode.exe -m $model -o replay-off.bin -n 64 2>&1 | Tee-Object replay-off.log
Clear-TasVk; $env:TASLATION_VK_GRAPH_REPLAY = '1'; $env:TASLATION_VK_HOST_TIMING = '1'
.\test-tas-decode.exe -m $model -o replay-on.bin -n 64 2>&1 | Tee-Object replay-on.log
Clear-TasVk
(Get-FileHash replay-off.bin).Hash -eq (Get-FileHash replay-on.bin).Hash
Select-String -Path replay-on.log -Pattern 'graph replay|q4_K mat-vec in use|n=1 MMVQ in use'
Select-String -Path replay-on.log -Pattern 'host timing' | Select-Object -Last 5
```

It passes when the comparison says `True` and the log has `ggml_vulkan: TASlation graph replay: N of M graphs
replayed` with N near M (every step of one token after the first two of each run of them). `--cpu` runs the same
on the CPU backend for a comparison of the GPU's logits with the CPU's (close, not the same: slow with the
translation model).

## The same ops on CUDA and on Vulkan

`test-cases.patch` also adds to test-backend-ops' `perf` mode the ops of one generated token of the translation
model (PLaMo 3, Q4_K_M; KV cache q8_0): the matrix products q4_K 20480 x 2560 (FFN gate and up), 2560 x 10240 (FFN
down), 2560 x 3072 (attention output), 4096 x 2560 (QKV), q6_K 2560 x 10240 and 4096 x 2560 (the layers that keep
q6_K) and 107520 x 2560 (output), each with 1 column, and the first six with 16, 32 and 64 columns too; flash attention
with one query, 24 heads of 128 on 4 KV heads, 768 KV rows of q8_0, and (round 9) with 16, 32 and 64 queries (a
prompt) on 512, 1024 and 2048 KV rows, and (round 10) with 32 and 64 queries on 1024 and 2048 KV rows of a cache of
one tensor, as llama.cpp's is (`kv_view=0`: the cache dequantized to f16 first from 64 queries); RMS_NORM with its MUL (and with an ADD after);
the NEOX rope of q (128 x 24) and k (128 x 4), alone and fused with the norm before it (RMS_NORM_MUL_ROPE, as the
model's graph has it); SWIGLU of 2 x 10240; SET_ROWS of a q8_0 cache row; ADD of 2560. The model's graph fuses no ADD
into a matrix product (a norm stands between the attention output or the FFN and the residual add), so there is no
MUL_MAT_ADD case among them.

Unpack `taslation-test-backend-ops-b13435-cuda-tu11x` and `taslation-test-backend-ops-b13435-small-n` into two empty
folders of their own. The CUDA build holds no CUDA runtime: the folder of TASlation's CUDA engine (`engine` in
TASlation's folder, where `cudart64_*.dll` and `cublas64_*.dll` lie) goes on `PATH` for it. Then, in PowerShell,
with no other program using the GPU (TASlation closed):

```powershell
function Clear-TasVk { Get-ChildItem Env:TASLATION_VK_* | ForEach-Object { Remove-Item "Env:$($_.Name)" } }
$cuda = 'C:\path\to\cuda-tu11x'      # the unpacked CUDA test build
$vk = 'C:\path\to\small-n'           # the unpacked Vulkan test build
$engine = Split-Path (Get-ChildItem 'C:\path\to\TASlation\engine' -Recurse -Filter 'cudart64_*.dll' | Select-Object -First 1).FullName
$cases = [ordered]@{
  'MUL_MAT'           = 'type_a=(q4_K|q6_K),type_b=f32,m=(20480|2560|4096|107520),n=(1|16|32|64),k=(2560|3072|10240),bs=\[1,1\]'
  'FLASH_ATTN_EXT'    = 'hsk=128,hsv=128,nh=4,nr23=\[6,1\],kv=768,nb=1,'
  'RMS_NORM_MUL_ADD'  = 'ne=\[2560,1,1,1\]'
  'RMS_NORM_MUL_ROPE' = 'ne=\[128,(24|4),1,1\]'
  'ROPE'              = 'ne_a=\[128,(24|4),1,1\]'
  'SWIGLU'            = 'ne_a=\[20480,1,1,1\]'
  'SET_ROWS'          = 'type_dst=q8_0,type_idx=i64,ne=\[512,8192,1,1\]'
  'ADD'               = 'ne=\[2560,1,1,1\],nr=\[1,1,1,1\]'
}
function Invoke-TasPerf([string] $Dir, [string] $Backend, [string] $Log) {
  foreach ($op in $cases.Keys) {
    & (Join-Path $Dir 'test-backend-ops.exe') perf -b $Backend -o $op -p $cases[$op] 2>&1 | Tee-Object -Append $Log
  }
}
# CUDA (TASlation's build for these GPUs)
$path = $env:PATH; $env:PATH = "$cuda;$engine;$path"
Invoke-TasPerf $cuda 'CUDA0' perf-cuda.log
$env:PATH = $path
# Vulkan: the trial's defaults, upstream's paths, and the trial without the port of item 10
Clear-TasVk; Invoke-TasPerf $vk 'Vulkan0' perf-vk.log
Clear-TasVk; $env:TASLATION_VK_SMALL_N = '0'; Invoke-TasPerf $vk 'Vulkan0' perf-vk-upstream.log
Clear-TasVk; $env:TASLATION_VK_MMVQ_CUDA = '0'; Invoke-TasPerf $vk 'Vulkan0' perf-vk-no-port.log
Clear-TasVk; $env:TASLATION_VK_MMVQ_CUDA = '0'; $env:TASLATION_VK_MMV_Q4K = '1'; Invoke-TasPerf $vk 'Vulkan0' perf-vk-mmv-q4k.log
foreach ($w in 1, 4) { Clear-TasVk; $env:TASLATION_VK_MMVQ_CUDA_WARPS = "$w"; Invoke-TasPerf $vk 'Vulkan0' "perf-vk-warps-$w.log" }
foreach ($r in 1, 2) { Clear-TasVk; $env:TASLATION_VK_MMVQ_CUDA_ROWS = "$r"; Invoke-TasPerf $vk 'Vulkan0' "perf-vk-rows-$r.log" }
Clear-TasVk
Select-String -Path perf-*.log -Pattern 'us/run' | ForEach-Object { "$($_.Filename): $($_.Line.Trim())" }
```

Round 6's settings, one at a time, on the prompt's matrix products (16, 32 and 64 columns), against CUDA (same
folders and variables as above; each run is a log of its own):

```powershell
$prompt = 'type_a=(q4_K|q6_K),type_b=f32,m=(20480|2560|4096),n=(16|32|64),k=(2560|3072|10240),bs=\[1,1\]'
$path = $env:PATH; $env:PATH = "$cuda;$engine;$path"
& (Join-Path $cuda 'test-backend-ops.exe') perf -b CUDA0 -o MUL_MAT -p $prompt 2>&1 | Tee-Object prompt-cuda.log
$env:PATH = $path
$runs = [ordered]@{
  'default'     = @{}
  'round5'      = @{ TASLATION_VK_MMQ_SMALL_STREAM_K = '0'; TASLATION_VK_MMQ_SMALL_WG = '128'; TASLATION_VK_MMQ_SMALL_Q4K_PACKED = '0' }
  'stream-k-0'  = @{ TASLATION_VK_MMQ_SMALL_STREAM_K = '0' }
  'wg-128'      = @{ TASLATION_VK_MMQ_SMALL_WG = '128' }
  'wg-256'      = @{ TASLATION_VK_MMQ_SMALL_WG = '256' }
  'packed-0'    = @{ TASLATION_VK_MMQ_SMALL_Q4K_PACKED = '0' }
  'per-sm-2'    = @{ TASLATION_VK_MMQ_SMALL_WG_PER_SM = '2' }
  'per-sm-3'    = @{ TASLATION_VK_MMQ_SMALL_WG_PER_SM = '3' }
  'per-sm-4'    = @{ TASLATION_VK_MMQ_SMALL_WG_PER_SM = '4' }
  'per-sm-6'    = @{ TASLATION_VK_MMQ_SMALL_WG_PER_SM = '6' }
  'bm-128'      = @{ TASLATION_VK_MMQ_SMALL_BM = '128' }
  'bm-128-256'  = @{ TASLATION_VK_MMQ_SMALL_BM = '128'; TASLATION_VK_MMQ_SMALL_WG = '256' }
  'bm-32'       = @{ TASLATION_VK_MMQ_SMALL_BM = '32' }
}
foreach ($name in $runs.Keys) {
  Clear-TasVk
  foreach ($kv in $runs[$name].GetEnumerator()) { Set-Item "Env:$($kv.Key)" $kv.Value }
  & (Join-Path $vk 'test-backend-ops.exe') perf -b Vulkan0 -o MUL_MAT -p $prompt 2>&1 | Tee-Object "prompt-vk-$name.log"
}
Clear-TasVk
Select-String -Path prompt-*.log -Pattern 'us/run' | ForEach-Object { "$($_.Filename): $($_.Line.Trim())" }
```

Round 9's settings on the same products and flash attention of a prompt, against CUDA, each setting run 4 times in
turn with the others and the minimum taken for each case (a single Vulkan run varies too much; same folders and
variables as above):

```powershell
$prompt = 'type_a=(q4_K|q6_K),type_b=f32,m=(20480|2560|4096),n=(16|32|64),k=(2560|3072|10240),bs=\[1,1\]'
$fa = 'hsk=128,hsv=128,nh=4,nr23=\[6,1\],kv=(512|1024|2048),nb=(16|32|64),'
$runs = [ordered]@{
  'default'       = @{}
  'round8'        = @{ TASLATION_VK_MMQ_SMALL_WG_WIDE = '0'; TASLATION_VK_MMQ_SMALL_SCALE_LAYOUT = '0' }
  'layout-0'      = @{ TASLATION_VK_MMQ_SMALL_SCALE_LAYOUT = '0' }
  'prefetch-0'    = @{ TASLATION_VK_MMQ_SMALL_PREFETCH = '0' }
  'prefetch-2'    = @{ TASLATION_VK_MMQ_SMALL_PREFETCH = '2' }
  'wide-128'      = @{ TASLATION_VK_MMQ_SMALL_WG_WIDE = '128' }
  'wide-128-pf-0' = @{ TASLATION_VK_MMQ_SMALL_WG_WIDE = '128'; TASLATION_VK_MMQ_SMALL_PREFETCH = '0' }
  'wg-256-pf-0'   = @{ TASLATION_VK_MMQ_SMALL_WG = '256'; TASLATION_VK_MMQ_SMALL_PREFETCH = '0' }
  'bm-128'        = @{ TASLATION_VK_MMQ_SMALL_BM = '128' }
}
foreach ($round in 1..4) {
  $path = $env:PATH; $env:PATH = "$cuda;$engine;$path"
  & (Join-Path $cuda 'test-backend-ops.exe') perf -b CUDA0 -o MUL_MAT -p $prompt 2>&1 | Out-File -Append "r9-cuda-$round.log"
  & (Join-Path $cuda 'test-backend-ops.exe') perf -b CUDA0 -o FLASH_ATTN_EXT -p $fa 2>&1 | Out-File -Append "r9-cuda-$round.log"
  $env:PATH = $path
  foreach ($name in $runs.Keys) {
    Clear-TasVk
    foreach ($kv in $runs[$name].GetEnumerator()) { Set-Item "Env:$($kv.Key)" $kv.Value }
    & (Join-Path $vk 'test-backend-ops.exe') perf -b Vulkan0 -o MUL_MAT -p $prompt 2>&1 | Out-File -Append "r9-vk-$name-$round.log"
    if ($name -eq 'default') {
      & (Join-Path $vk 'test-backend-ops.exe') perf -b Vulkan0 -o FLASH_ATTN_EXT -p $fa 2>&1 | Out-File -Append "r9-vk-$name-$round.log"
    }
  }
}
Clear-TasVk
# the minimum of each case for each setting
Select-String -Path r9-*.log -Pattern '^\s*((MUL_MAT|FLASH_ATTN_EXT)\(.*\)):\s+\d+ runs -\s+([0-9.]+) us/run' | ForEach-Object {
  [pscustomobject]@{ Setting = ($_.Filename -replace '-\d+\.log$', ''); Case = $_.Matches[0].Groups[1].Value; Us = [double]$_.Matches[0].Groups[3].Value }
} | Group-Object Setting, Case | ForEach-Object {
  "{0}`t{1:N1}" -f $_.Name, ($_.Group | Measure-Object Us -Minimum).Minimum
} | Sort-Object
# the registers and shared memory the driver gave each of the trial's pipelines, with the prefetch and without
foreach ($pf in 1, 0) {
  Clear-TasVk; $env:GGML_VK_PIPELINE_STATS = 'tas_mmq_small'; $env:TASLATION_VK_MMQ_SMALL_PREFETCH = "$pf"
  & (Join-Path $vk 'test-backend-ops.exe') perf -b Vulkan0 -o MUL_MAT -p 'type_a=q4_K,type_b=f32,m=20480,n=(16|64),k=2560,' 2>&1 | Out-File "r9-stats-pf$pf.txt"
}
Remove-Item Env:GGML_VK_PIPELINE_STATS; Clear-TasVk
```

At 256 invocations a multiprocessor of this GPU holds 2 workgroups only with at most 128 registers a lane, at 128
invocations 4 with at most 128 and 3 with at most 170: where the stats show a wide pipeline above that with the
prefetch and below it without, `TASLATION_VK_MMQ_SMALL_PREFETCH` 0 or 2 is likely to pay at 32 and 64 columns.

`round5` is the round-5 schedule and layout (q6_K's integer scales aside, which have no setting). A setting is
worth keeping as a default where it is faster at n = 16 and 32 on most of the six products and not slower at 64;
the whole prompt (the sample set's ms a line) decides in the end.

Each case is one line: `MUL_MAT(type_a=q4_K,...,m=20480,n=1,k=2560,...): N runs - T us/run - F GFLOP/run - R
GFLOPS` (the other ops say `kB/run` and `GB/s` instead). Compare `us/run` of the same case across the logs; for a
matrix product with one column the memory's share is the weight's bytes (m x k x 0.5625 for q4_K, x 0.8203 for q6_K)
over `us/run`, against the GPU's 288 GB/s on a GTX 1660 Ti. `perf` repeats one op many times in one graph: on
Vulkan the column of an integer-dot product is quantized only for the first repetition (upstream's cache of the
quantized column keeps it while the same column is read again), so the one-column times of the trial's port and of
upstream's integer-dot path leave out the quantization (a small shader of k values) that CUDA's times hold; in the
model the column is quantized once for the products that read it. The graph replay does not take part in `perf`.
The whole token is the measure that counts (`llama-bench -n`, or the translation's own speed).

## Correctness on the runner (and the end-to-end decode)

Runners have no GPU: the workflow's lavapipe jobs build the same patched tree on Linux and run `test-backend-ops`
against llama.cpp's CPU backend on Mesa's lavapipe, with `TASLATION_VK_SMALL_N=1` and `TASLATION_VK_SHADER_CORES=24`
(MUL_MAT in two legs by weight type and MUL_MAT_ID in a third, as all of it does not end in 20 minutes on
lavapipe; MUL_MAT at the ends of the ranges; MUL_MAT with FP16; q4_K and q6_K with the small-n integer matmul built
without integer dot products, n up to 128: with its defaults (128 invocations for tiles of up to 32 columns and 256
for those of 64, round 8's layout of the scales, q4_K packed, stream-k up to 32 columns), with BM 32, q4_K unpacked,
round 9's layout of the scales and its split-k rule, with BM 128, 256 invocations, no prefetch and a fixed split-k,
and with stream-k for every n and m on one shader core holding 3 workgroups, so that ranges run over several tiles
(there with round 8's 128 invocations for every tile, round 9's layout of the scales and the prefetch for the
narrow tiles alone);
and with it off) and without any setting (upstream's paths). There `test-cases.patch` adds MUL_MAT cases with the
small-n integer matmul's shapes (q4_K and q6_K, n = 1..129 with odd n, m = 70, 100, 257, k = 2560, 3072, 10240,
m = 2560 and 6170 with 2 to 64 columns, and m = 200, k = 1024 with 17 to 64 columns) to `test-backend-ops`; it is
never applied to the DLL's build. Each leg checks from the log whether the small-n integer matmul ran where it should
and not elsewhere, whether its stream-k ran where it is on (and not where it is off) and with the workgroup sizes,
the layout of the scales and the prefetch set, and repeats its `in use` lines in the
job's log. Flash attention of a prompt through the trial's tiling (round 10) runs in the leg `forced-fa`, with FP16
on, K and V staged in shared memory (`TASLATION_VK_FA_STAGING=1`, as on NVIDIA) and from 2 tokens, and as a second op
of `forced-nodot-bm128`, with FP16 off, one head a tile of 16 rows in 4 subgroups, 64 KV rows a step and 3 parts
along KV: the FLASH_ATTN_EXT cases of `test-cases.patch` at the model's shape (2 to 64 tokens on 256, 1000 and 2048
KV rows, q8_0 and f16, other ratios of the heads, sinks, ALiBi, the cache as one tensor) and upstream's with heads of
64 and 32 and 75 tokens; each checks that the tiling ran (its `flash attention in use` lines), with the rows, KV step
and staging set, the heads of several tokens packed into a tile in `forced-fa` and never in `forced-nodot-bm128`. The precompile is off in these legs (`test-lavapipe.sh` sets `TASLATION_VK_PRECOMPILE=0` where the leg
does not set it: lavapipe compiles slowly, and each run of test-backend-ops would compile the whole list) and then
must not run; the leg `forced-nodot-precompile` runs it, with 2 threads, the trial's defaults and its builds
without dot products, on the MUL_MAT cases of `test-cases.patch` the trial takes (q4_K and q6_K, m = 70, 100, 257,
2560, 6170, n = 1 to 128), with the first graph waiting for it (`TASLATION_VK_PRECOMPILE_WAIT=1`): its log must
have the precompile's line and end with no pipeline compiled after it.
The replay legs run with the precompile on (its default, no graph waiting for it), end to end. What lavapipe cannot run is counted in the run's
summary. Lavapipe offers no integer dot product at all: the trial's integer-dot paths (the integer-dot shaders of
1-3 and 6, and the small-n integer matmul's build with dot products) are NOT compared with the CPU there - that is a
warning, not a failure, and the check for them is the run on a real GPU above; the small-n integer matmul's build
without them is compared there. A leg fails, with an error line in the job's log, for a failed case, an op cut by
its time, or the small-n integer matmul, the q4_K matrix-vector product or the port of item 10 running or not
running against the leg's expectation. Two legs run the q4_K matrix-vector product's fused adds (MUL_MAT_ADD,
MUL_MAT_ADD_ADD) with its defaults and with 8 rows and 128 invocations (switched on, the port off); others run it with
1 and 32, 2 and 32, and switched off. The port of item 10 is built without integer dot products there
(`TASLATION_VK_MMVQ_CUDA_NODOT=1`) and compared with the CPU for one column of q4_K and q6_K (`test-cases.patch` adds
k = 256 to 1280, where CUDA's `small_k` rule applies, 65600 rows, more workgroups than a dispatch holds along x, and
the fused adds for q6_K): with its defaults (2 warps, 4 rows), with 4 warps and 1 row, with 1 warp and 2 rows, and
with the fused adds; its build with dot products is checked on a real GPU (run 8 above). The leg `forced-epilogue`
runs upstream's generated epilogues (MUL_MAT_EPILOGUE, EPILOGUE_ALIAS; `test-cases.patch` adds q4_K and q6_K with
1, 5 and 8 columns and k = 2560 and ten chains of ops after them) and the fused adds with the trial forced on, the
port of item 10 and the small-n integer matmul built without dot products: the matmuls they take must give the
ops after them, run as ops of their own, the CPU's results, and both must have run.
The leg `replay` (`test-replay.sh`) runs llama.cpp's own decode end to end: a small random model made by
llama.cpp's test tooling (`test-llama-archs`, architecture llama, 2 layers, 256 wide; nothing downloaded), as it is
and quantized to Q4_K_M by `llama-quantize`, decoded by `test-tas-decode` with the graph replay off and on (with
`TASLATION_VK_HOST_TIMING=1`) and on the CPU backend, with the q4_K matrix-vector product of item 7 (leg `replay`)
and with the port of item 10 built without dot products (leg `replay-mmvq`). It fails when the logits with the
replay on are not the same to the bit as with it off, when no graph was replayed, when the host timing said nothing,
when the leg's one-column product did not run on the Q4_K_M model, or when the logits are far from the CPU's (NMSE
above 1e-2).

## Provenance

llama.cpp is MIT-licensed (its licence text is in the artifact). The patch is TASlation's; the ideas it takes from
upstream - narrow-n tiles with their split-k rule (coopmat1/coopmat2 paths) and four-row MMVQ (RDNA3/4) - are
already in b13435, the small-n integer matmul follows the tiling of the CUDA backend's integer MMQ kernels (written
anew in GLSL, with the q4_K and q6_K unpacking of upstream's `mul_mmq_funcs.glsl`), the one-column product of item 10
is a port of the CUDA backend's `mul_mat_vec_q` and its q4_K and q6_K dot products (the same arithmetic in GLSL), and
the graph replay follows the CUDA backend's reuse of CUDA graphs (its check that a graph's nodes are unchanged); no
code from later upstream changes. Raised to b13435 from the release before it: upstream's Vulkan changes in between
that touch the trial are the shaders compiled at run time by a built-in Shaderc (#33639), the generated epilogues
(#33412, item 11), the matrix-product paths named by `ggml_vk_mul_mat_path` with native FP8 (#33830), and its own
small-k and K-quant mat-vec work (#34261, #33704, #31022); the n-first quantized matmul for AMD GCN (#34197), the cm2
tile change (#34141) and the flash attention split-k changes (#32585, #33267) do not address few columns on GPUs
without matrix cores, and b13435 still has no narrow tile there.
