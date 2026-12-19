#!/usr/bin/env bash
# The replay leg of .github/workflows/engine-vulkan.yml on Mesa's lavapipe: llama.cpp's own decode, end to end, with
# the trial's graph replay off and on (TASLATION_VK_GRAPH_REPLAY=0 and 1, the trial's paths forced on by the leg's
# TASLATION_VK_SMALL_N=1). The model is a small random one made by llama.cpp's own test tooling (test-llama-archs,
# architecture llama: 2 layers, 256 wide, 128 tokens; nothing downloaded), as it is (F32) and quantized to Q4_K_M with
# llama-quantize (so that a one-column product of q4_K runs too: the round-4 q4_K matrix-vector product where MMV=on,
# the port of the CUDA backend's where MMVC=dot or nodot). test-tas-decode decodes the same 8-token prompt
# and 47 more steps of one token (one of three in the middle) with each, writing the logits of every step.
# It fails when the logits with the replay on are not the same to the bit as with it off, when no graph was replayed,
# when HOST_TIMING says nothing, when the one-column product the leg expects did not run on the Q4_K_M model, or when the
# logits are far from those of the CPU backend (normalized mean squared error above 1e-2: a check that the run is
# sound at all, not of the replay). Logs and logits go to logs/; every reason it fails is an error line of the job's
# log.
#
#     test-replay.sh <build/bin> <leg>
set -u
bin="$1"; leg="$2"
mkdir -p logs models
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
} >> "$summary"

if ! "$bin/test-llama-archs" -a llama -s 1 -o models > logs/replay-model.log 2>&1 || [ ! -f models/llama-dense.gguf ]; then
  fail "test-llama-archs made no model (logs/replay-model.log)"
  tail -n 20 logs/replay-model.log
  exit 1
fi
if ! "$bin/llama-quantize" models/llama-dense.gguf models/llama-q4km.gguf Q4_K_M > logs/replay-quantize.log 2>&1; then
  fail "llama-quantize failed (logs/replay-quantize.log)"
  tail -n 20 logs/replay-quantize.log
  exit 1
fi
ls -l models

decode() {  # decode <model> <name> <gpu|cpu> [VAR=value...]: one run of test-tas-decode, its logits in logs/<name>.bin
  local model="$1" name="$2" where="$3"
  shift 3
  local args=(-m "models/${model}.gguf" -o "logs/${name}.bin" -n 48 -s 1)
  if [ "$where" = "cpu" ]; then args+=(--cpu); fi
  if ! env "$@" "$bin/test-tas-decode" "${args[@]}" > "logs/replay-${name}.log" 2>&1; then
    fail "test-tas-decode ${name} failed (logs/replay-${name}.log)"
    tail -n 20 "logs/replay-${name}.log"
    return
  fi
  grep -E '^test-tas-decode: |TASlation (graph replay|q4_K mat-vec|n=1 MMVQ)' "logs/replay-${name}.log" | head -n 8
}

nmse() {  # nmse <a.bin> <b.bin>: the normalized mean squared error of a against b
  python3 - "$1" "$2" <<'EOF'
import array, sys
a = array.array("f"); b = array.array("f")
a.frombytes(open(sys.argv[1], "rb").read()); b.frombytes(open(sys.argv[2], "rb").read())
assert len(a) == len(b) and len(a) > 0, "different lengths"
err = sum((x - y) ** 2 for x, y in zip(a, b)); ref = sum(y * y for y in b)
print("%.3g" % (err / ref if ref > 0 else err))
EOF
}

echo "| model | replay off vs on | graphs replayed | host timing lines | NMSE vs CPU |" >> "$summary"
echo "|---|---|---|---:|---:|" >> "$summary"
for model in llama-dense llama-q4km; do
  decode "$model" "${model}-off" gpu TASLATION_VK_GRAPH_REPLAY=0
  decode "$model" "${model}-on" gpu TASLATION_VK_GRAPH_REPLAY=1 TASLATION_VK_HOST_TIMING=1
  decode "$model" "${model}-cpu" cpu TASLATION_VK_GRAPH_REPLAY=0
  same="no"
  if [ -f "logs/${model}-off.bin" ] && cmp -s "logs/${model}-off.bin" "logs/${model}-on.bin"; then
    same="the same to the bit"
  else
    fail "${model}: the logits with the replay on differ from those with it off"
  fi
  replayed=$(grep -oE 'TASlation graph replay: [0-9]+ of [0-9]+ graphs replayed' "logs/replay-${model}-on.log" | tail -n 1)
  count=$(echo "$replayed" | grep -oE '[0-9]+' | head -n 1)
  if [ -z "$count" ] || [ "$count" -eq 0 ]; then
    fail "${model}: no graph was replayed with TASLATION_VK_GRAPH_REPLAY=1"
    grep -E 'TASlation graph replay' "logs/replay-${model}-on.log" | head -n 10
  fi
  if grep -q 'TASlation graph replay: [1-9]' "logs/replay-${model}-off.log"; then
    fail "${model}: graphs were replayed with TASLATION_VK_GRAPH_REPLAY=0"
  fi
  timing=$(grep -c 'TASlation host timing: ' "logs/replay-${model}-on.log" || true)
  if [ "$timing" -eq 0 ]; then
    fail "${model}: TASLATION_VK_HOST_TIMING=1 logged nothing"
  else
    grep 'TASlation host timing: ' "logs/replay-${model}-on.log" | sed -n '1,3p;$p'
  fi
  if [ "$model" = "llama-q4km" ] && [ "${MMV:-}" = "on" ] && ! grep -q 'TASlation q4_K mat-vec in use' "logs/replay-${model}-on.log"; then
    fail "${model}: the q4_K matrix-vector product did not run"
  fi
  if [ "$model" = "llama-q4km" ] && [ -n "${MMVC:-}" ] && [ "${MMVC}" != "off" ] &&
     ! grep -q 'TASlation n=1 MMVQ in use' "logs/replay-${model}-on.log"; then
    fail "${model}: the port of the CUDA backend's matrix-vector product did not run"
  fi
  err="-"
  if [ -f "logs/${model}-cpu.bin" ] && [ -f "logs/${model}-on.bin" ]; then
    err=$(nmse "logs/${model}-on.bin" "logs/${model}-cpu.bin")
    if ! python3 -c "import sys; sys.exit(0 if float('$err') <= 1e-2 else 1)"; then
      fail "${model}: the logits are far from the CPU backend's (NMSE ${err})"
    fi
  fi
  echo "| ${model} | ${same} | ${replayed:-none} | ${timing} | ${err} |" >> "$summary"
  echo "${leg} ${model}: replay off vs on ${same}; ${replayed:-no replay line}; ${timing} host timing lines; NMSE vs CPU ${err}"
done
{
  echo
  echo '```'
  grep -hE '^ggml_vulkan: .*TASlation' logs/replay-llama-q4km-on.log | grep -v 'host timing' | head -n 12
  echo '```'
} >> "$summary"
echo >> "$summary"
exit $status
