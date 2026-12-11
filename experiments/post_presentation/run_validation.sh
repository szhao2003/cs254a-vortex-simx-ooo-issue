#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
root=$(cd "$here/../.." && pwd)
stock=${VORTEX_STOCK:-/home/zhao2003/cs254a_project3/vortex_current}
research=${VORTEX_RESEARCH:-/home/zhao2003/cs254a_project3/vortex_research_20261210}
tools=${VORTEX_TOOLS:-/home/zhao2003/tools_vortex302}
export MAKEFLAGS=-j4 CONFIGS='-DVX_CFG_NUM_CORES=1 -DVX_CFG_NUM_WARPS=4 -DVX_CFG_NUM_THREADS=4'
export SIMX_GTO=0 SIMX_OOO_HEAD_FIRST=0 SIMX_OOO_STATS=1 SIMX_OOO_REJECT_FIRST_BYPASS=0
export SIMX_OOO_SCAN_DEPTH=2 SIMX_OOO_CROSS_FP=0
bash "$root/tests/correctness/run_checkpoint.sh" "$stock" "$research" "$tools" "$here/results/correctness-s2"
export SIMX_OOO_SCAN_DEPTH=5 SIMX_OOO_CROSS_FP=1
bash "$root/tests/correctness/run_checkpoint.sh" "$stock" "$research" "$tools" "$here/results/correctness-fp5"
for policy in baseline s2 fp2 fp5; do
    export SIMX_OOO_SCAN_DEPTH=2 SIMX_OOO_CROSS_FP=0
    mode=o4
    if [[ $policy == baseline ]]; then mode=b1; fi
    if [[ $policy == fp* ]]; then export SIMX_OOO_CROSS_FP=1; fi
    if [[ $policy == fp5 ]]; then export SIMX_OOO_SCAN_DEPTH=5; fi
    bash "$root/baseline/b0-probe/run.sh" "$research" "$tools" \
        "$here/results/fp-probe/$policy" "$here/fp_cross_probe.cpp" -n8 "$mode"
done
python3 "$here/check_fp_trace.py" "$here/results/fp-probe"
