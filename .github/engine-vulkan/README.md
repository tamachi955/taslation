# Trial: llama.cpp's Vulkan backend for few new tokens on NVIDIA GPUs without matrix cores

A trial, not part of what TASlation installs. `vulkan-small-n.patch` changes llama.cpp's Vulkan backend (release
b12894, the one `engine-pin.json` pins) so that a prompt of a few new tokens (n = 2..64) on an NVIDIA GPU without
matrix cores (Turing GTX 16xx and older; no VK_KHR_cooperative_matrix, no VK_NV_cooperative_matrix2) is scheduled
more like llama.cpp's CUDA backend does it, and so that the generation of one token after another (n = 1) gets a
q4_K matrix-vector product of its own and replays the command buffers of a repeated graph, as the CUDA backend
replays its CUDA graphs. Every choice can be changed at run time by an environment variable, so one build can be
measured with several settings on the real GPU without building again.

Built by `.github/workflows/engine-vulkan.yml` for a push to a `ci/vk-*` branch (or by hand). The artifact
`taslation-ggml-vulkan-b12894-small-n` (kept 7 days) holds `ggml-vulkan.dll`, llama.cpp's licence text and
`BUILD-INFO.txt`; drop `ggml-vulkan.dll` over a copy of the official `llama-b12894-bin-win-vulkan-x64.zip` (every other
file of that package stays the official one; the patch touches nothing but `ggml/src/ggml-vulkan/`). A second
artifact, `taslation-test-backend-ops-b12894-small-n`, holds `test-backend-ops.exe` and `test-tas-decode.exe` of the
same patched tree with the DLLs they were built with, for checking on a real GPU (below); none of its files goes into
an engine folder.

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
   the integer MMQ kernels of llama.cpp's CUDA backend (`mmq.cuh`): a workgroup of 128 invocations takes BM weight
   rows (`TASLATION_VK_MMQ_SMALL_BM`, 64) and BN columns, BN = 8, 16, 32 or 64, the smallest that holds n
   (`TASLATION_VK_MMQ_SMALL_BN` fixes it; above 64 columns tiles of 64 side by side), so that the weights are read
   once for all columns, as CUDA picks its `mmq_x`. For every 128 values of k the weights are unpacked once to int8
   in shared memory (q6_K with its offset of 32 taken off) with their scales as floats (q4_K: d x scale and dmin x
   min per 32 values; q6_K: d x scale per 16), and the q8_1 activations of the MMQ path are copied there as they
   are; the global loads of the next 128 values are issued into registers before the current ones are computed.
   Each invocation multiplies TM rows by TN columns (BM x BN / 128 sums; with BM 64: 2 x 2 for BN 8, 2 x 4 for 16,
   4 x 4 for 32, 4 x 8 for 64; with BM 128 twice as many, up to 8 x 8) with packed 4 x 8-bit integer dot products
   and applies the scales once per 32 (q4_K) or 16 (q6_K) values. The tile sizes are compile-time constants, one
   SPIR-V module for each type, BM (32, 64, 128) and BN, so that every loop unrolls and the sums stay in
   registers; only the four of the BM in use are compiled at run time, when first used. Shared memory: 176 bytes
   for each row and each column of the tile (144 for the values, 32 for the scales), 22 KiB with BM 64 and BN 64,
   33 KiB with BM 128; BM is lowered for a tile width where the device has less shared memory. Where the tiles are
   fewer than `TASLATION_VK_MMQ_SMALL_WG_PER_SM` (4) a multiprocessor and k >= 1024, k is split into up to 8 parts
   of at least 512 so that about that many workgroups run (`TASLATION_VK_MMQ_SMALL_SPLIT_K` fixes the parts), added
   by upstream's split-k reduce shader. It needs signed integer dot products; `TASLATION_VK_MMQ_SMALL_NODOT=1` takes
   the same shader built without them (slower; for tests on devices that have none). The first use of each of its
   pipelines is logged once (`ggml_vulkan: TASlation small-n matmul in use (q4_K bm=64 bn=16, first m=... n=...
   k=... split_k=...)`).
6. **One column, the k up to which the float matrix-vector path is kept** (`TASLATION_VK_MMVQ_MIN_K`, upstream's
   4096 for NVIDIA): above it a q4_K (or other non-q6_K) matrix-vector product with n = 1 quantizes its column to
   q8_1 and takes the integer-dot matrix-vector shader. `0` sends the k = 2560 products of the translation model
   (q4_K 20480 x 2560 and 4096 x 2560) there too; q6_K stays on the float path unless `TASLATION_VK_MMVQ_Q6K=1`.
   Default as upstream (measured: `0` made a token 10.25 -> 11.0 ms slower on the GTX 1660 Ti).
7. **A matrix-vector product for one column of q4_K** (`vulkan-shaders/tas_mmv_q4k.comp`, new; on by default,
   `TASLATION_VK_MMV_Q4K=0` leaves it to upstream's float path): f32 activations, no quantization of the column. A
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

Flash attention, the n = 1 path of every type but q4_K (unless `TASLATION_VK_MMVQ_MIN_K` is set) and `MUL_MAT_ID`
are unchanged, and so is every shader of upstream's; two are added.

## Settings

Read once when the Vulkan device is made (at the program's start). A value that is not a number is ignored (the
default is used); a value outside its range is clamped; both are said in the log. When the trial is on, the log
has the lines `ggml_vulkan: TASlation small-n on: ...`, `ggml_vulkan: TASlation small-n matmul on: ...`,
`ggml_vulkan: TASlation q4_K mat-vec on: ...` and `ggml_vulkan: TASlation graph replay on` with every value in use.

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
| `TASLATION_VK_MMQ_SMALL_SPLIT_K` | `0` | 0..16 | `0`: split k where the tiles are fewer than `TASLATION_VK_MMQ_SMALL_WG_PER_SM` a multiprocessor; otherwise k is split into this many parts (fewer where k is short). |
| `TASLATION_VK_MMQ_SMALL_WG_PER_SM` | `4` | 1..64 | Workgroups of the small-n integer matmul a multiprocessor should get, for its own split-k rule. |
| `TASLATION_VK_MMVQ_MIN_K` | `4096` | 0..16777216 | n = 1 on NVIDIA: the largest k kept on the float matrix-vector path (upstream: 4096); `0` takes the integer-dot one for every k (q6_K only with `TASLATION_VK_MMVQ_Q6K=1`). |
| `TASLATION_VK_MMV_Q4K` | `1` | 0..1 | `0`: no q4_K matrix-vector product of the trial (one column of q4_K goes to upstream's float path). |
| `TASLATION_VK_MMV_Q4K_ROWS` | `4` | 1..8 | Rows a workgroup of the q4_K matrix-vector product computes, rounded down to a power of two (1, 2, 4, 8). |
| `TASLATION_VK_MMV_Q4K_WG` | `0` | 0..128 | Its invocations a workgroup: `0` 64 for k <= 4096 and 128 above; otherwise 32, 64 or 128 (rounded down to a power of two, at least 32). |
| `TASLATION_VK_GRAPH_REPLAY` | (by device) | `0` or `1` | Unset: on where the trial is on (`TASLATION_VK_SMALL_N`), off elsewhere. `1`: on for every device; `0`: off (every graph recorded, as upstream). |
| `TASLATION_VK_HOST_TIMING` | `0` | 0..1 | `1`: one line a graph with the host's times (item 9), on any device. |
| `TASLATION_VK_MMQ_SMALL_NODOT` | `0` | 0..1 | For tests only: `1` takes the build of the small-n integer matmul without integer dot products, also where the device has them. |
| `TASLATION_VK_SHADER_CORES` | `0` | 0..1024 | For tests only: the multiprocessor count the schedules assume where the device does not say it (lavapipe); `0` keeps the device's own. |

Upstream's own variables still work (`GGML_VK_DISABLE_INTEGER_DOT_PRODUCT`, `GGML_VK_DISABLE_NARROW_MUL_MAT` - the
latter also removes the narrow tiles -, `GGML_VK_PERF_LOGGER`, ...).

## Measuring

`GGML_VK_PERF_LOGGER=1` names each matrix product `MUL_MAT_VEC` up to the column limit in use and `MUL_MAT` above it,
with m, n, k and the time (the name follows the column limit only: q4_K and q6_K from
`TASLATION_VK_MMQ_SMALL_MIN_N` columns run the small-n integer matmul under either name). Settings worth trying one
at a time from the defaults: `TASLATION_VK_MMQ_SMALL` 0, 1; `TASLATION_VK_MMQ_SMALL_BM` 32, 64, 128 (128 most
likely at n = 17..64); `TASLATION_VK_MMQ_SMALL_MAX_N` 64, 128 (n = 65..128); `TASLATION_VK_MMQ_SMALL_WG_PER_SM` 2,
4, 8; `TASLATION_VK_MMQ_SMALL_SPLIT_K` 0, 1, 2, 4; `TASLATION_VK_MMVQ_MIN_K` 4096, 0 (generation; unlike
`GGML_VK_FORCE_MMVQ=1` it leaves q6_K, among them the 107520 x 2560 output matrix, on the float path);
`TASLATION_VK_MMV_MAX_COLS` 2, 4, 8; `TASLATION_VK_MMVQ_ROWS` 0, 2, 4, 8; `TASLATION_VK_MMVQ_Q6K` 0, 1;
`TASLATION_VK_NARROW_BM` 32, 64, 128; `TASLATION_VK_NARROW_N` 0, 32, 64; `TASLATION_VK_SPLIT_K_MAX` 1, 4, 8, 16;
`TASLATION_VK_SPLIT_K_WG_PER_SM` 4, 8, 16; for generation `TASLATION_VK_MMV_Q4K` 0, 1, `TASLATION_VK_MMV_Q4K_ROWS` 1,
2, 4, 8, `TASLATION_VK_MMV_Q4K_WG` 32, 64, 128 and `TASLATION_VK_GRAPH_REPLAY` 0, 1 (with
`TASLATION_VK_HOST_TIMING=1` to see where the host's time goes; the perf logger turns the replay off). A setting kept for use is first checked on the GPU as below (the small-n
integer matmul uses the q8_1 activations of upstream's MMQ path, so it is as exact as that path, not as the
matrix-vector path in f16).

## Checking on a real GPU

Unpack `taslation-test-backend-ops-b12894-small-n` into an empty folder of its own (its `ggml-vulkan.dll` belongs to
its `test-backend-ops.exe` alone; the Visual C++ runtime and the GPU's Vulkan driver are needed) and run in
PowerShell from that folder, with no other program using the GPU. The cases are those of upstream's test-backend-ops
plus `test-cases.patch` (q4_K and q6_K with 1 to 129 columns, k = 2560, 3072, 10240; one column of q4_K with a
residual and a bias added in the matmul). Each line clears the trial's settings first, so that only those named are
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
# 7. the q4_K matrix-vector product with each row count and workgroup size, with the fused adds
foreach ($rows in 1, 2, 4, 8) { foreach ($wg in 32, 64, 128) {
  Clear-TasVk; $env:TASLATION_VK_MMV_Q4K_ROWS = "$rows"; $env:TASLATION_VK_MMV_Q4K_WG = "$wg"
  .\test-backend-ops.exe test -o 'MUL_MAT,MUL_MAT_ADD,MUL_MAT_ADD_ADD' -b Vulkan0 -p 'type_a=q4_K,' 2>&1 | Tee-Object "mmv-q4k-r$rows-wg$wg.log"
} }
Clear-TasVk
```

A run passes when every case line ends in `OK` (a `FAIL` line names the case and its error against the CPU; cases
the backend does not support are said as such and are not failures), and the run ends with `2/2 backends passed`
and `OK`. `Select-String -Path *.log -Pattern 'FAIL|backends passed'` lists both at once. That the trial's paths ran
is in the log's first lines: `ggml_vulkan: TASlation small-n on: ...` and `ggml_vulkan: TASlation small-n matmul
on: ...` with the values in use, and from runs 2 to 5 one `ggml_vulkan: TASlation small-n matmul in use (...)` line
for each type and tile width that ran (in run 3 only the width set; in run 4 with `bm=32` or `bm=128`; in run 5
with `split_k=1` or `split_k=3` where k allows). Run 1 with `TASLATION_VK_SMALL_N=0` has neither line. Run 7 has
one `ggml_vulkan: TASlation q4_K mat-vec in use (rows=R wg=W, ...)` line with the values set.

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
Select-String -Path replay-on.log -Pattern 'graph replay|q4_K mat-vec in use'
Select-String -Path replay-on.log -Pattern 'host timing' | Select-Object -Last 5
```

It passes when the comparison says `True` and the log has `ggml_vulkan: TASlation graph replay: N of M graphs
replayed` with N near M (every step of one token after the first two of each run of them). `--cpu` runs the same
on the CPU backend for a comparison of the GPU's logits with the CPU's (close, not the same: slow with the
translation model).

## Correctness on the runner (and the end-to-end decode)

Runners have no GPU: the workflow's lavapipe jobs build the same patched tree on Linux and run `test-backend-ops`
against llama.cpp's CPU backend on Mesa's lavapipe, with `TASLATION_VK_SMALL_N=1` and `TASLATION_VK_SHADER_CORES=24`
(MUL_MAT in two legs by weight type and MUL_MAT_ID in a third, as all of it does not end in 20 minutes on
lavapipe; MUL_MAT at the ends of the ranges; MUL_MAT with FP16; q4_K and q6_K with the small-n integer matmul built
without integer dot products, with the default rows, BM 32 and BM 128, n up to 128; and with it off) and without any
setting (upstream's paths). There `test-cases.patch` adds MUL_MAT cases with the small-n integer matmul's shapes
(q4_K and q6_K, n = 1..129 with odd n, m = 70, 100, 257, k = 2560, 3072, 10240) to `test-backend-ops`; it is never
applied to the DLL's build. Each leg checks from the log whether the small-n integer matmul ran where it should and
not elsewhere, and repeats its `in use` lines in the job's log. What lavapipe cannot run is counted in the run's
summary. Lavapipe offers no integer dot product at all: the trial's integer-dot paths (the integer-dot shaders of
1-3 and 6, and the small-n integer matmul's build with dot products) are NOT compared with the CPU there - that is a
warning, not a failure, and the check for them is the run on a real GPU above; the small-n integer matmul's build
without them is compared there. A leg fails, with an error line in the job's log, for a failed case, an op cut by
its time, or the small-n integer matmul or the q4_K matrix-vector product running or not running against the
leg's expectation. Two legs run the q4_K matrix-vector product's fused adds (MUL_MAT_ADD, MUL_MAT_ADD_ADD) with its
defaults and with 8 rows and 128 invocations; others run it with 1 and 32, 2 and 32, 8 and 128, and switched off.
The leg `replay` (`test-replay.sh`) runs llama.cpp's own decode end to end: a small random model made by
llama.cpp's test tooling (`test-llama-archs`, architecture llama, 2 layers, 256 wide; nothing downloaded), as it is
and quantized to Q4_K_M by `llama-quantize`, decoded by `test-tas-decode` with the graph replay off and on (with
`TASLATION_VK_HOST_TIMING=1`) and on the CPU backend. It fails when the logits with the replay on are not the same
to the bit as with it off, when no graph was replayed, when the host timing said nothing, when the q4_K
matrix-vector product did not run on the Q4_K_M model, or when the logits are far from the CPU's (NMSE above 1e-2).

## Provenance

llama.cpp is MIT-licensed (its licence text is in the artifact). The patch is TASlation's; the ideas it takes from
upstream - narrow-n tiles with their split-k rule (coopmat1/coopmat2 paths) and four-row MMVQ (RDNA3/4) - are
already in b12894, the small-n integer matmul follows the tiling of the CUDA backend's integer MMQ kernels of
b12894 (written anew in GLSL, with the q4_K and q6_K unpacking of upstream's `mul_mmq_funcs.glsl`), and the graph
replay follows the CUDA backend's reuse of CUDA graphs (its check that a graph's nodes are unchanged); no code from
later upstream changes. Upstream's later Vulkan pull requests looked at (#34261 idle
thread groups for small-K K-quant mat-vec, #34197 n-first quantized matmul for AMD GCN, #34141, #32585, #33267) do
not address few columns on GPUs without matrix cores; upstream's code of mid-December 2026 still has no narrow
tile there.
