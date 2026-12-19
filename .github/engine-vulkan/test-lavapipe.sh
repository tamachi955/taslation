#!/usr/bin/env bash
# One leg's check of the patched Vulkan backend on Mesa's lavapipe (a Vulkan device on the processor), against
# llama.cpp's CPU backend (.github/workflows/engine-vulkan.yml): test-backend-ops in its "test" mode for each op named,
# with the leg's environment (TASLATION_VK_* and GGML_VK_* as the workflow sets them). Each op's log goes to
# logs/<leg>-<op>.log; the leg's table goes to the run's summary. PARAMS, where set, keeps the cases whose parameters
# match it (test-backend-ops -p), FA_PARAMS, where set, those of FLASH_ATTN_EXT instead; OP_MINUTES bounds each op's run (20 by default). It fails when an op fails, when the run names no
# Vulkan device, or when a leg that forces the trial's paths on (TASLATION_VK_SMALL_N=1) does not say so. MMQ=dot or
# MMQ=nodot expects the small-n integer matmul (tas_mmq_small.comp) to run, with or without integer dot products; any
# other MMQ expects it not to run; where lavapipe has no signed integer dot product, MMQ=dot only warns. Where it
# runs, its stream-k decomposition must run too unless TASLATION_VK_MMQ_SMALL_STREAM_K=0 or a fixed
# TASLATION_VK_MMQ_SMALL_SPLIT_K turns it off (then it must not), and its pipelines must have the workgroup size of
# TASLATION_VK_MMQ_SMALL_WG where that is 128 or 256 (tiles of up to 16 columns), of TASLATION_VK_MMQ_SMALL_WG_32
# (tiles of 32) and of TASLATION_VK_MMQ_SMALL_WG_WIDE (tiles of 64), and the layout of the scales and the prefetch the
# leg sets. FA=on expects the trial's tiling of flash attention (round 10) to run in the log of FLASH_ATTN_EXT, with
# the rows, KV step and staging the leg sets, its query heads packed into a tile's rows unless TASLATION_VK_FA_GQA=0 (and
# never with it); FA=off expects it not to run there. MMV=on or
# MMV=off expects the q4_K matrix-vector product (tas_mmv_q4k.comp) to run or not, with the rows and workgroup of
# TASLATION_VK_MMV_Q4K_ROWS and _WG where they are set. MMVC=dot or MMVC=nodot expects the port of the CUDA backend's
# one-column matrix-vector product (tas_mmvq_cuda.comp) to run, with or without integer dot products, with the warps
# of TASLATION_VK_MMVQ_CUDA_WARPS and the rows of TASLATION_VK_MMVQ_CUDA_ROWS where they are set; MMVC=off expects it
# not to run; where lavapipe has no signed integer dot product, MMVC=dot only warns. The precompile
# (TASLATION_VK_PRECOMPILE) is off unless the leg sets it (lavapipe compiles slowly, and each op's run would compile
# the whole list); where the trial is on and the leg sets it to 1, each op's log must have its line and, where the
# first graph waits for it (TASLATION_VK_PRECOMPILE_WAIT=1, so that nothing a case takes is compiled by a graph
# before it ends), end with no pipeline compiled after it (without the wait the count is only said); where it is 0,
# neither line may be there. Cases lavapipe
# cannot run are counted and named ("not supported"), never left out silently. Every reason a leg fails is also an
# error line of the job's log (::error::), and the lines that say what ran are repeated there.
#
#     test-lavapipe.sh <test-backend-ops> <leg> <op>...
set -u
bin="$1"; leg="$2"; shift 2
export TASLATION_VK_PRECOMPILE="${TASLATION_VK_PRECOMPILE:-0}"
mkdir -p logs
summary="${GITHUB_STEP_SUMMARY:-/dev/stdout}"
status=0

fail() {  # a reason the leg fails: in the summary and in the job's log
  echo "* **$1**" >> "$summary"
  echo "::error::${leg}: $1"
  status=1
}

{
  echo "### Leg ${leg}"
  echo
  echo "Environment: \`$(env | grep -E '^(TASLATION_VK|GGML_VK)_' | sort | tr '\n' ' ')\`"
  echo
  echo "Cases: ${PARAMS:+those whose parameters match \`$PARAMS\`}${PARAMS:-all of each op}${FA_PARAMS:+ (FLASH_ATTN_EXT: \`$FA_PARAMS\`)}; at most ${OP_MINUTES:-20} min an op"
  echo
  echo "| op | result | passed | not supported by lavapipe | failed | minutes |"
  echo "|---|---|---:|---:|---:|---:|"
} >> "$summary"

for op in "$@"; do
  log="logs/${leg}-${op}.log"
  start=$(date +%s)
  params="${PARAMS:-}"
  if [ "$op" = "FLASH_ATTN_EXT" ] && [ -n "${FA_PARAMS:-}" ]; then
    params="$FA_PARAMS"
  fi
  if [ -n "$params" ]; then
    timeout "${OP_MINUTES:-20}m" "$bin" test -b Vulkan0 -o "$op" -p "$params" > "$log" 2>&1
  else
    timeout "${OP_MINUTES:-20}m" "$bin" test -b Vulkan0 -o "$op" > "$log" 2>&1
  fi
  code=$?
  sed -i 's/\x1b\[[0-9;]*m//g' "$log"  # (its OK and FAIL come in colour)
  minutes=$(( ($(date +%s) - start + 30) / 60 ))
  passed=$(grep -cE '^  [A-Z_0-9]+\(.*OK$' "$log" || true)
  # a case's line may be broken by another worker's message (test-backend-ops runs cases in parallel and some of
  # its messages are not locked), so the cases are counted from the list it ends with, "Failing tests:", as well
  failed=$(grep -cE '[A-Z_0-9]+\(.*\): .*FAIL$' "$log" || true)
  listed=$(sed -n '/^Failing tests:$/,/^[^ ]/p' "$log" | grep -cE '^  [A-Z_0-9]+\(' || true)
  if [ "$listed" -gt "$failed" ]; then failed=$listed; fi
  unsupported=$(grep -cE 'not supported' "$log" || true)
  result="passed"
  if [ "$code" -eq 124 ]; then
    result="**TIMED OUT after ${OP_MINUTES:-20} min** (lavapipe too slow: the cases after the last line of its log did not run)"
  elif [ "$code" -ne 0 ]; then
    result="**FAILED (exit $code)**"
  fi
  echo "| ${op} | ${result} | ${passed} | ${unsupported} | ${failed} | ${minutes} |" >> "$summary"
  tail -n 5 "$log"
  grep -E '^  [0-9]+/[0-9]+ tests passed$' "$log" || true
  if [ "$listed" -gt 0 ]; then
    sed -n '/^Failing tests:$/,/^[^ ]/p' "$log" | grep -E '^  [A-Z_0-9]+\(' | head -n 20 |
      while read -r name; do echo "::error::${leg}: ${op} failed: ${name}"; done
  fi
  echo "${leg} ${op}: exit ${code}, ${passed} passed, ${failed} failed, ${unsupported} not supported, ${minutes} min"
  if [ "$code" -eq 124 ]; then
    echo "::error::${leg}: ${op} TIMED OUT after ${OP_MINUTES:-20} min (the cases after the last line of its log did not run)"
    status=1
  elif [ "$code" -ne 0 ]; then
    echo "::error::${leg}: ${op} FAILED (exit ${code}, ${failed} cases failed)"
    status=1
  fi
done

first="logs/${leg}-$1.log"
{
  echo
  echo '```'
  grep -E '^ggml_vulkan: ' "$first" | head -n 12
  echo '```'
} >> "$summary"
echo "--- what the backend said (${first}):"
grep -E '^ggml_vulkan: ' "$first" | head -n 12

if ! grep -qE '^ggml_vulkan: [0-9]+ = ' "$first"; then
  fail "no Vulkan device found: nothing of the backend was tested"
fi
if grep -qE 'int dot: 0' "$first"; then
  echo "* lavapipe offers no integer dot product here: the integer-dot paths (MMQ, MMVQ, the narrow tiles) were NOT run" >> "$summary"
  echo "::warning::${leg}: no integer dot product on lavapipe, the trial's integer-dot paths were not exercised"
fi
if [ "${TASLATION_VK_SMALL_N:-}" = "1" ]; then
  if ! grep -q 'TASlation small-n on (forced)' "$first"; then
    fail "the trial's paths were not switched on although TASLATION_VK_SMALL_N=1"
  fi
elif grep -q 'TASlation small-n on' "$first"; then
  fail "the trial's paths were on on a device that is not an NVIDIA GPU without matrix cores"
fi
in_use='TASlation small-n matmul in use'
case "${MMQ:-}" in
  dot|nodot)
    if grep -q "$in_use" "$first"; then
      uses=$(grep -c "$in_use" "$first")
      echo "* the small-n integer matmul ran (${uses} of its pipelines; the first use of each):" >> "$summary"
      echo '```' >> "$summary"
      grep "$in_use" "$first" >> "$summary"
      echo '```' >> "$summary"
      grep "$in_use" "$first" | while read -r line; do echo "::notice::${leg}: ${line#ggml_vulkan: }"; done
      if [ "$MMQ" = "nodot" ] && grep "$in_use" "$first" | grep -qv 'no integer dot product'; then
        fail "the small-n integer matmul ran with integer dot products in the leg of its build without them"
      fi
      # (tiles of up to 16 columns: TASLATION_VK_MMQ_SMALL_WG; of 32 and 64: TASLATION_VK_MMQ_SMALL_WG_WIDE, 256 where
      # unset, and where it is 0 what TASLATION_VK_MMQ_SMALL_WG says for them)
      case "${TASLATION_VK_MMQ_SMALL_WG:-}" in
        128|256)
          if grep "$in_use" "$first" | grep -E ' bn=(8|16) ' | grep -qv " wg=${TASLATION_VK_MMQ_SMALL_WG}[ ,]"; then
            fail "the small-n integer matmul ran tiles of up to 16 columns with another workgroup size than TASLATION_VK_MMQ_SMALL_WG=${TASLATION_VK_MMQ_SMALL_WG}"
          fi
          ;;
      esac
      # (round 10: tiles of 64 columns TASLATION_VK_MMQ_SMALL_WG_WIDE, 256 where unset, and where it is 0 what
      # TASLATION_VK_MMQ_SMALL_WG says for them; tiles of 32 TASLATION_VK_MMQ_SMALL_WG_32, 128 where unset, and where
      # it is 0 what the tiles of 64 take)
      wg_wide="${TASLATION_VK_MMQ_SMALL_WG_WIDE:-256}"
      if [ "$wg_wide" = "0" ]; then
        wg_wide="${TASLATION_VK_MMQ_SMALL_WG:-}"
      fi
      wg_32="${TASLATION_VK_MMQ_SMALL_WG_32:-128}"
      if [ "$wg_32" = "0" ]; then
        wg_32="$wg_wide"
      fi
      case "$wg_wide" in
        128|256)
          if grep "$in_use" "$first" | grep -E ' bn=64 ' | grep -qv " wg=${wg_wide}[ ,]"; then
            fail "the small-n integer matmul ran tiles of 64 columns with another workgroup size than ${wg_wide} (TASLATION_VK_MMQ_SMALL_WG_WIDE)"
          fi
          ;;
      esac
      case "$wg_32" in
        128|256)
          if grep "$in_use" "$first" | grep -E ' bn=32 ' | grep -qv " wg=${wg_32}[ ,]"; then
            fail "the small-n integer matmul ran tiles of 32 columns with another workgroup size than ${wg_32} (TASLATION_VK_MMQ_SMALL_WG_32)"
          fi
          ;;
      esac
      # (the layout of the scales and the prefetch as the leg sets them; the prefetch 2 is for tiles of up to 16 columns)
      if grep "$in_use" "$first" | grep -qv " scale_layout=${TASLATION_VK_MMQ_SMALL_SCALE_LAYOUT:-0} "; then
        fail "the small-n integer matmul ran with another layout of its scales than TASLATION_VK_MMQ_SMALL_SCALE_LAYOUT=${TASLATION_VK_MMQ_SMALL_SCALE_LAYOUT:-0}"
      fi
      case "${TASLATION_VK_MMQ_SMALL_PREFETCH:-1}" in
        0|1) pf_narrow="${TASLATION_VK_MMQ_SMALL_PREFETCH:-1}"; pf_wide="$pf_narrow" ;;
        *) pf_narrow=1; pf_wide=0 ;;
      esac
      if grep "$in_use" "$first" | grep -E ' bn=(8|16) ' | grep -qv " prefetch=${pf_narrow},"; then
        fail "the small-n integer matmul ran tiles of up to 16 columns with another prefetch than TASLATION_VK_MMQ_SMALL_PREFETCH says"
      fi
      if grep "$in_use" "$first" | grep -E ' bn=(32|64) ' | grep -qv " prefetch=${pf_wide},"; then
        fail "the small-n integer matmul ran tiles of 32 or 64 columns with another prefetch than TASLATION_VK_MMQ_SMALL_PREFETCH says"
      fi
      sk_use='TASlation small-n matmul stream-k in use'
      if [ "${TASLATION_VK_MMQ_SMALL_STREAM_K:-1}" != "0" ] && [ "${TASLATION_VK_MMQ_SMALL_SPLIT_K:-0}" = "0" ]; then
        if grep -q "$sk_use" "$first"; then
          echo '* its stream-k decomposition ran (the first use for each weight type):' >> "$summary"
          echo '```' >> "$summary"
          grep "$sk_use" "$first" >> "$summary"
          echo '```' >> "$summary"
          grep "$sk_use" "$first" | while read -r line; do echo "::notice::${leg}: ${line#ggml_vulkan: }"; done
        else
          fail "the stream-k decomposition of the small-n integer matmul did not run although this leg expects it"
        fi
      elif grep -q "$sk_use" "$first"; then
        fail "the stream-k decomposition of the small-n integer matmul ran although this leg turns it off"
      fi
    elif [ "$MMQ" = "dot" ] && grep -q 'TASlation small-n matmul off (no signed integer dot product)' "$first"; then
      echo "* lavapipe offers no signed integer dot product here: the small-n integer matmul was NOT run in this leg (its build without them runs in the leg forced-nodot)" >> "$summary"
      echo "::warning::${leg}: no signed integer dot product on lavapipe, the small-n integer matmul was not exercised (only warned)"
    else
      fail "the small-n integer matmul did not run although this leg expects it (MMQ=${MMQ})"
    fi
    ;;
  *)
    if grep -q "$in_use" "$first"; then
      fail "the small-n integer matmul ran in a leg that expects it not to"
    fi
    ;;
esac
pc_line='TASlation precompile: [0-9]+ pipelines in'
pc_late='TASlation precompile: [0-9]+ pipelines compiled after it'
if [ "${TASLATION_VK_SMALL_N:-}" = "1" ] && [ "$TASLATION_VK_PRECOMPILE" != "0" ]; then
  for op in "$@"; do
    log="logs/${leg}-${op}.log"
    if ! grep -qE "$pc_line" "$log"; then
      fail "${op}: the precompile said nothing although TASLATION_VK_PRECOMPILE=${TASLATION_VK_PRECOMPILE}"
      continue
    fi
    grep -E "$pc_line" "$log" | head -n 1 | while read -r line; do echo "::notice::${leg}: ${op}: ${line#ggml_vulkan: }"; done
    echo "* ${op}: $(grep -E "$pc_line" "$log" | head -n 1 | sed 's/^ggml_vulkan: //')" >> "$summary"
    late=$(grep -E "$pc_late" "$log" | tail -n 1)
    if [ -z "$late" ]; then
      fail "${op}: the backend's end did not say how many pipelines were compiled after the precompile"
    elif [ "${TASLATION_VK_PRECOMPILE_WAIT:-0}" != "1" ]; then
      echo "::notice::${leg}: ${op}: ${late#ggml_vulkan: }"
    elif ! echo "$late" | grep -qE 'precompile: 0 pipelines compiled after it'; then
      fail "${op}: pipelines were compiled after the precompile (${late#ggml_vulkan: })"
      grep -E 'compiled after the precompile: ' "$log" | sort | uniq | head -n 20 |
        while read -r line; do echo "::error::${leg}: ${op}: ${line#ggml_vulkan: }"; done
    fi
  done
elif grep -qE "$pc_line|$pc_late" "logs/${leg}-$1.log"; then
  fail "the precompile ran although TASLATION_VK_PRECOMPILE=${TASLATION_VK_PRECOMPILE} or the trial is off"
fi
fa_use='TASlation flash attention in use'
fa_log="logs/${leg}-FLASH_ATTN_EXT.log"
case "${FA:-}" in
  on)
    if [ ! -f "$fa_log" ]; then
      fail "the leg expects the trial's flash attention (FA=on) but does not run FLASH_ATTN_EXT"
    elif grep -q "$fa_use" "$fa_log"; then
      echo "* the trial's tiling of flash attention ran ($(grep -c "$fa_use" "$fa_log") of its tilings; the first use of each):" >> "$summary"
      echo '```' >> "$summary"
      grep "$fa_use" "$fa_log" | head -n 40 >> "$summary"
      echo '```' >> "$summary"
      grep "$fa_use" "$fa_log" | head -n 20 | while read -r line; do echo "::notice::${leg}: ${line#ggml_vulkan: }"; done
      if [ -n "${TASLATION_VK_FA_BR:-}" ] && ! grep "$fa_use" "$fa_log" | grep -q "(br=${TASLATION_VK_FA_BR} "; then
        fail "the trial's flash attention never ran with the rows of TASLATION_VK_FA_BR=${TASLATION_VK_FA_BR}"
      fi
      if [ -n "${TASLATION_VK_FA_BC:-}" ] && grep "$fa_use" "$fa_log" | grep -qv " bc=${TASLATION_VK_FA_BC} "; then
        fail "the trial's flash attention ran with another KV step than TASLATION_VK_FA_BC=${TASLATION_VK_FA_BC}"
      fi
      if [ "${TASLATION_VK_FA_STAGING:-0}" = "1" ] && grep "$fa_use" "$fa_log" | grep -qv " staging=1 "; then
        fail "the trial's flash attention ran without its K/V in shared memory although TASLATION_VK_FA_STAGING=1"
      fi
      if [ "${TASLATION_VK_FA_GQA:-1}" = "0" ]; then
        if grep "$fa_use" "$fa_log" | grep -qv " gqa_ratio=1 "; then
          fail "the trial's flash attention packed query heads into a tile although TASLATION_VK_FA_GQA=0"
        fi
      elif ! grep "$fa_use" "$fa_log" | grep -qE ' gqa_ratio=[2-9][0-9]* gqa_tok=[2-9]'; then
        fail "the trial's flash attention never packed the query heads of several tokens into a tile (TASLATION_VK_FA_GQA)"
      fi
    else
      fail "the trial's flash attention did not run although this leg expects it (FA=on)"
    fi
    ;;
  off)
    if [ -f "$fa_log" ] && grep -q "$fa_use" "$fa_log"; then
      fail "the trial's flash attention ran in a leg that expects it not to"
    fi
    ;;
esac
mmv_use='TASlation q4_K mat-vec in use'
case "${MMV:-}" in
  on)
    if grep -q "$mmv_use" "$first"; then
      echo "* the q4_K matrix-vector product ran ($(grep -c "$mmv_use" "$first") of its pipelines; the first use of each):" >> "$summary"
      echo '```' >> "$summary"
      grep "$mmv_use" "$first" >> "$summary"
      echo '```' >> "$summary"
      grep "$mmv_use" "$first" | while read -r line; do echo "::notice::${leg}: ${line#ggml_vulkan: }"; done
      if [ -n "${TASLATION_VK_MMV_Q4K_ROWS:-}" ] && grep "$mmv_use" "$first" | grep -qv "(rows=${TASLATION_VK_MMV_Q4K_ROWS} "; then
        fail "the q4_K matrix-vector product ran with other rows than TASLATION_VK_MMV_Q4K_ROWS=${TASLATION_VK_MMV_Q4K_ROWS}"
      fi
      if [ -n "${TASLATION_VK_MMV_Q4K_WG:-}" ] && grep "$mmv_use" "$first" | grep -qv " wg=${TASLATION_VK_MMV_Q4K_WG},"; then
        fail "the q4_K matrix-vector product ran with another workgroup than TASLATION_VK_MMV_Q4K_WG=${TASLATION_VK_MMV_Q4K_WG}"
      fi
    else
      fail "the q4_K matrix-vector product did not run although this leg expects it (MMV=on)"
    fi
    ;;
  off)
    if grep -q "$mmv_use" "$first"; then
      fail "the q4_K matrix-vector product ran in a leg that expects it not to"
    fi
    ;;
esac
mmvc_use='TASlation n=1 MMVQ in use'
case "${MMVC:-}" in
  dot|nodot)
    if grep -q "$mmvc_use" "$first"; then
      echo "* the port of the CUDA backend's matrix-vector product ran ($(grep -c "$mmvc_use" "$first") of its pipelines; the first use of each):" >> "$summary"
      echo '```' >> "$summary"
      grep "$mmvc_use" "$first" >> "$summary"
      echo '```' >> "$summary"
      grep "$mmvc_use" "$first" | while read -r line; do echo "::notice::${leg}: ${line#ggml_vulkan: }"; done
      if [ "$MMVC" = "nodot" ] && grep "$mmvc_use" "$first" | grep -qv 'no integer dot product'; then
        fail "the port of the CUDA backend's matrix-vector product ran with integer dot products in a leg of its build without them"
      fi
      if [ -n "${TASLATION_VK_MMVQ_CUDA_WARPS:-}" ] && grep "$mmvc_use" "$first" | grep -qv " warps=${TASLATION_VK_MMVQ_CUDA_WARPS} "; then
        fail "the port of the CUDA backend's matrix-vector product ran with other warps than TASLATION_VK_MMVQ_CUDA_WARPS=${TASLATION_VK_MMVQ_CUDA_WARPS}"
      fi
      if [ -n "${TASLATION_VK_MMVQ_CUDA_ROWS:-}" ] && ! grep "$mmvc_use" "$first" | grep -q " rows=${TASLATION_VK_MMVQ_CUDA_ROWS},"; then
        fail "the port of the CUDA backend's matrix-vector product never ran with the rows of TASLATION_VK_MMVQ_CUDA_ROWS=${TASLATION_VK_MMVQ_CUDA_ROWS}"
      fi
    elif [ "$MMVC" = "dot" ] && grep -q 'TASlation n=1 MMVQ off (no signed integer dot product)' "$first"; then
      echo "* lavapipe offers no signed integer dot product here: the port of the CUDA backend's matrix-vector product was NOT run in this leg (its build without them runs in the legs forced-nodot, forced-add-mmvq and forced-mmvq-w1)" >> "$summary"
      echo "::warning::${leg}: no signed integer dot product on lavapipe, the port of the CUDA backend's matrix-vector product was not exercised (only warned)"
    else
      fail "the port of the CUDA backend's matrix-vector product did not run although this leg expects it (MMVC=${MMVC})"
    fi
    ;;
  off)
    if grep -q "$mmvc_use" "$first"; then
      fail "the port of the CUDA backend's matrix-vector product ran in a leg that expects it not to"
    fi
    ;;
esac
for op in "$@"; do
  log="logs/${leg}-${op}.log"
  if grep -qE 'not supported' "$log"; then
    echo "" >> "$summary"
    echo "<details><summary>${op}: cases lavapipe does not support (first 40)</summary>" >> "$summary"
    echo "" >> "$summary"
    echo '```' >> "$summary"
    grep -E 'not supported' "$log" | head -n 40 >> "$summary"
    echo '```' >> "$summary"
    echo "</details>" >> "$summary"
  fi
  if grep -qE '[A-Z_0-9]+\(.*\): .*FAIL$|^Failing tests:$' "$log"; then
    echo "" >> "$summary"
    echo "${op}: failed cases (first 40), their lines and the list test-backend-ops ends with" >> "$summary"
    echo '```' >> "$summary"
    grep -E '[A-Z_0-9]+\(.*\): .*FAIL$' "$log" | head -n 40 >> "$summary"
    sed -n '/^Failing tests:$/,/^[^ ]/p' "$log" | head -n 41 >> "$summary"
    echo '```' >> "$summary"
  fi
done
echo >> "$summary"
exit $status
