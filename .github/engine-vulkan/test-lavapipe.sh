#!/usr/bin/env bash
# One leg's check of the patched Vulkan backend on Mesa's lavapipe (a Vulkan device on the processor), against
# llama.cpp's CPU backend (.github/workflows/engine-vulkan.yml): test-backend-ops in its "test" mode for each op named,
# with the leg's environment (TASLATION_VK_* and GGML_VK_* as the workflow sets them). Each op's log goes to
# logs/<leg>-<op>.log; the leg's table goes to the run's summary. PARAMS, where set, keeps the cases whose parameters
# match it (test-backend-ops -p); OP_MINUTES bounds each op's run (20 by default). It fails when an op fails, when the run names no
# Vulkan device, or when a leg that forces the trial's paths on (TASLATION_VK_SMALL_N=1) does not say so. MMQ=dot or
# MMQ=nodot expects the small-n integer matmul (tas_mmq_small.comp) to run, with or without integer dot products; any
# other MMQ expects it not to run. Cases lavapipe cannot run are counted and named ("not supported"), never left out
# silently.
#
#     test-lavapipe.sh <test-backend-ops> <leg> <op>...
set -u
bin="$1"; leg="$2"; shift 2
mkdir -p logs
summary="${GITHUB_STEP_SUMMARY:-/dev/stdout}"
status=0

{
  echo "### Leg ${leg}"
  echo
  echo "Environment: \`$(env | grep -E '^(TASLATION_VK|GGML_VK)_' | sort | tr '\n' ' ')\`"
  echo
  echo "Cases: ${PARAMS:+those whose parameters match \`$PARAMS\`}${PARAMS:-all of each op}; at most ${OP_MINUTES:-20} min an op"
  echo
  echo "| op | result | passed | not supported by lavapipe | failed | minutes |"
  echo "|---|---|---:|---:|---:|---:|"
} >> "$summary"

for op in "$@"; do
  log="logs/${leg}-${op}.log"
  start=$(date +%s)
  if [ -n "${PARAMS:-}" ]; then
    timeout "${OP_MINUTES:-20}m" "$bin" test -b Vulkan0 -o "$op" -p "$PARAMS" > "$log" 2>&1
  else
    timeout "${OP_MINUTES:-20}m" "$bin" test -b Vulkan0 -o "$op" > "$log" 2>&1
  fi
  code=$?
  sed -i 's/\x1b\[[0-9;]*m//g' "$log"  # (its OK and FAIL come in colour)
  minutes=$(( ($(date +%s) - start + 30) / 60 ))
  passed=$(grep -cE '^  [A-Z_0-9]+\(.*OK$' "$log" || true)
  failed=$(grep -cE '^  [A-Z_0-9]+\(.*FAIL$' "$log" || true)
  unsupported=$(grep -cE 'not supported' "$log" || true)
  result="passed"
  if [ "$code" -eq 124 ]; then
    result="**TIMED OUT after ${OP_MINUTES:-20} min** (lavapipe too slow: the cases after the last line of its log did not run)"
    status=1
  elif [ "$code" -ne 0 ]; then
    result="**FAILED (exit $code)**"; status=1
  fi
  echo "| ${op} | ${result} | ${passed} | ${unsupported} | ${failed} | ${minutes} |" >> "$summary"
  tail -n 5 "$log"
done

first="logs/${leg}-$1.log"
{
  echo
  echo '```'
  grep -E '^ggml_vulkan: ' "$first" | head -n 8
  echo '```'
} >> "$summary"

if ! grep -qE '^ggml_vulkan: [0-9]+ = ' "$first"; then
  echo "* **no Vulkan device found**: nothing of the backend was tested" >> "$summary"
  status=1
fi
if grep -qE 'int dot: 0' "$first"; then
  echo "* lavapipe offers no integer dot product here: the integer-dot paths (MMQ, MMVQ, the narrow tiles) were NOT run" >> "$summary"
  echo "::warning::${leg}: no integer dot product on lavapipe, the trial's integer-dot paths were not exercised"
fi
if [ "${TASLATION_VK_SMALL_N:-}" = "1" ]; then
  if ! grep -q 'TASlation small-n on (forced)' "$first"; then
    echo "* **the trial's paths were not switched on** although TASLATION_VK_SMALL_N=1" >> "$summary"
    status=1
  fi
elif grep -q 'TASlation small-n on' "$first"; then
  echo "* **the trial's paths were on** on a device that is not an NVIDIA GPU without matrix cores" >> "$summary"
  status=1
fi
in_use='TASlation small-n matmul in use'
case "${MMQ:-}" in
  dot|nodot)
    if grep -q "$in_use" "$first"; then
      echo "* the small-n integer matmul ran: \`$(grep -m1 "$in_use" "$first" | sed 's/^ggml_vulkan: //')\`" >> "$summary"
      if [ "$MMQ" = "nodot" ] && ! grep -q "${in_use}.*no integer dot product" "$first"; then
        echo "* **the small-n integer matmul ran with integer dot products** in the leg of its build without them" >> "$summary"
        status=1
      fi
    elif [ "$MMQ" = "dot" ] && grep -q 'TASlation small-n matmul off (no signed integer dot product)' "$first"; then
      echo "* lavapipe offers no signed integer dot product here: the small-n integer matmul was NOT run in this leg (its build without them runs in the leg forced-nodot)" >> "$summary"
      echo "::warning::${leg}: no signed integer dot product on lavapipe, the small-n integer matmul was not exercised"
    else
      echo "* **the small-n integer matmul did not run** although this leg expects it (MMQ=${MMQ})" >> "$summary"
      status=1
    fi
    ;;
  *)
    if grep -q "$in_use" "$first"; then
      echo "* **the small-n integer matmul ran** in a leg that expects it not to" >> "$summary"
      status=1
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
  if grep -qE '^  [A-Z_0-9]+\(.*FAIL$' "$log"; then
    echo "" >> "$summary"
    echo "${op}: failed cases (first 40)" >> "$summary"
    echo '```' >> "$summary"
    grep -E '^  [A-Z_0-9]+\(.*FAIL$' "$log" | head -n 40 >> "$summary"
    echo '```' >> "$summary"
  fi
done
echo >> "$summary"
exit $status
