#!/usr/bin/env bash
set -euo pipefail
src=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
mkdir -p "${1:?pass an output directory}"
output=$(realpath "$1")
rtl=$(realpath "${2:-$src/src/rtl/issue_window.sv}")
verilator=${VERILATOR:-verilator}
obj_dir=$(mktemp -d /tmp/cs254a-reference.XXXXXX)
trap 'rm -rf -- "$obj_dir"' EXIT
cp "$src/tests/rtl/window_reference.cpp" "$obj_dir/window_reference.cpp"
for mode in ${RTL_MODES:-0 1}; do
    "$verilator" --cc --exe --build --assert -j 4 --top-module issue_window \
        "-GOOO=1'b$mode" --Mdir "$obj_dir/mode-$mode" "$rtl" \
        "$obj_dir/window_reference.cpp" > "$output/build-$mode.log" 2>&1
    for seed in ${RTL_SEEDS:-11 29 47 83 101}; do
        vectors="$output/vectors-$mode-$seed.txt"
        python3 "$src/tests/rtl/window_reference.py" "$vectors" --mode "$mode" \
            --seed "$seed" --cycles "${RTL_CYCLES:-20000}"
        "$obj_dir/mode-$mode/Vissue_window" "$vectors" 2>&1 | tee "$output/check-$mode-$seed.log"
    done
done
