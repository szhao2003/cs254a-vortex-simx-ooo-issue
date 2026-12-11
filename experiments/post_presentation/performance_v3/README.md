# Performance exploration, third round

Start with [RESULTS.md](RESULTS.md), [ablation_summary.csv](results/ablation_summary.csv), and [AUDIT.json](results/AUDIT.json). This published directory preserves the historical third-round screens and repeated design points. Its original-machine commands below are provenance for that phase. For the submitted final source and portable commands, use [the artifact reproduction guide](../../../docs/REPRODUCE.md); earlier evidence remains unchanged.

## What changed

- A single 64-byte instruction-line buffer per frontend slice reuses bytes from an actual I-cache response. No predicted PC, fabricated instructions, wider issue, or unlimited fetch bandwidth is introduced. Reset, explicit I-cache flush and `fence.i` invalidate the copy. Supported experimental scope is RV32, no compressed instructions, no virtual memory, and immutable kernel code during a launch.
- A guarded sequential-PC handoff moves advancement/resumption to acceptance of a recognized sequential instruction. Decode checks the classification and avoids doing the update twice. Branches, jumps, CSR, fences and custom controls retain the original path. One word per slice per cycle remains the upper bound.
- Optional ordinary load candidates may pass older register-only instructions; they cannot pass any queued LSU operation. Optional ordinary FP candidates use typed register and FCSR checks. No renaming, speculative memory access, store reordering, or branch crossing is added.
- Reference-counted FCSR reservations distinguish active readers, ordinary commutative FFLAGS writers, and exclusive CSR writers. Ordinary FP exception flags accumulate by bitwise OR. Explicit reads/clears/writes and FRM changes still wait for conflicts. Each reader/writer field count is bounded at 16. Register dependencies and FU admission remain unchanged.

`SIMX_FCSR_SERIAL_READERS=1` enables the same correct reader tracking but keeps flag writers serialized. This is the final matched control, including in the original-frontend rows. `SIMX_FCSR_OVERLAP=1` enables reader tracking and shared ordinary flag writers. With both flags zero, the historical writer-only behavior remains available for diagnosis.

## Reproduction on the configured WSL machine

The isolated Linux source is `/home/zhao2003/cs254a_project3/vortex_perf_20261210`. RV32 tools remain at `/home/zhao2003/tools_vortex302`. The pinned upstream is `da55a516a48b49013724f697d3c12a48932b449f`.

Run SimX jobs sequentially: they rebuild a shared simulator/kernel directory. Independent RTL jobs use temporary build directories.

```bash
study='/mnt/d/A Course UCLA/CS 254A/Project/Checkpoint_Repository/experiments/post_presentation/performance_v3'
python3 "$study/repeat_selected.py" --quick
python3 "$study/repeat_selected.py"
python3 "$study/check_flags.py" --final
python3 "$study/check_frontend.py"
python3 "$study/diagnose_writer_only.py"
python3 "$study/run_flag_rtl.py"
```

The quick entry point repeats 32 runs (two kernels, eight ablations, twice) and has been checked against the matching full-campaign rows. The full selected campaign has 192 runs. Both check application output and exact repeatability of reported cycles/counters. `--output /tmp/performance-check` selects another output directory for `repeat_selected.py`; otherwise runners replace their own result files, so keep the supplied evidence separately when reproducing.

`analyze.py` checks existing logs and writes tables/figures without running simulations. It requires matplotlib for figures. It was run with Windows Python 3.10 and matplotlib 3.10.8; the WSL Python has no matplotlib installed. In PowerShell:

```powershell
python 'Project/Checkpoint_Repository/experiments/post_presentation/performance_v3/analyze.py'
```

## Start from a clean source checkout

Follow the repository's Ubuntu/toolchain setup, using this upstream pin and toolchain v3.0.2. For the performance checkout, apply **only** `patches/simx_performance_v3_da55a516.patch` to the clean pinned source, instead of either earlier patch. It already contains the original issue window, earlier research hooks, and this round's changes. Do not stack the patches or run the one-time `prepare_*`/`enable_*` mutation scripts afterward.

```bash
project='/mnt/d/A Course UCLA/CS 254A/Project/Checkpoint_Repository'
perf='/home/zhao2003/cs254a_project3/vortex_perf_20261210'
# Start from a clean checkout at the stated pin, with its submodules initialized.
git -C "$perf" apply --check "$project/patches/simx_performance_v3_da55a516.patch"
git -C "$perf" apply "$project/patches/simx_performance_v3_da55a516.patch"
mkdir -p "$perf/build"
cd "$perf/build"
../configure --xlen=32 --tooldir=/home/zhao2003/tools_vortex302
make -C ../third_party softfloat
make -C ../third_party ramulator
make -C sw/kernel -j4
make -C sw/runtime/stub -j4
python3 "$project/experiments/post_presentation/performance_v3/repeat_selected.py" --quick
```

`repeat_selected.py` accepts a different checkout through `VORTEX_PERF`. Other archived screen/diagnostic scripts retain the recorded local checkout path. Adapt that constant when moving them. The RTL runner uses the previously installed Yosys, Verilator and OpenSTA paths and Nangate45 library documented in the parent study. No toolchain download or clean OS installation was repeated this round.

The exported patch was actually applied to pristine copies of every affected file and checked byte for byte against the running source. This validates source reconstruction, not a new full clean build. [SOURCE_SNAPSHOT.json](results/SOURCE_SNAPSHOT.json) identifies the exact final source; [source_snapshot](source_snapshot/) contains the changed files. `export_snapshot.py` repeats this export/check on the configured source.

## Evidence map

- `results/screen`, `load_screen`, `focus`, `fp_issue`, `handoff`, `mix`, `flags`, `apps`: single-run exploratory screens on the evolving prototype. Every successful row was reparsed against its log. `mix` includes both explicitly ordered assembly and compiler-scheduled useful-output integer kernels. They are controlled probes, not application results.
- `results/selected`: final bounded-counter implementation, 12 matched groups, eight ablations, two identical repetitions each. Four configured slots mean five delivered scan positions; eight slots mean nine. Issue/fetch width is explicitly one, four lanes, one core, GTO on, with no test holds/rejections.
- `results/selected_quick`: independently rerun quick entry point; exact comparison to full-campaign rows.
- `results/fcsr_validated`: 24 output-checked cases, GTO on/off, scalar/split SIMD and divergent masks; 4,096 checked outputs.
- `results/fcsr_diagnostics`, `writer_only_diagnosis`: deliberately preserved failures of writer-only FCSR protection. Error delta 4 identifies the dynamic-rounding assertion in `fcsr_kernel.cpp`. Final serialized-reader and shared-writer designs pass.
- `results/fcsr_harness_attempt`: initial statistics-parser failure caused by inherited hexadecimal stream formatting; application outputs passed. The subsequent counter-format correction and tests are retained.
- `results/frontend_checks`: module reload, multikernel, divergent control flow and fence tests, head-only and OoO.
- `results/fcsr_rtl`: local reservation-controller reference checks, saturation/concurrent release tests, mapped netlists, cell counts and STA. Both variants include reader protection. Release inputs represent the registered-readiness boundary; packet/commit transport and release delay are outside this module.

## Limits

MixFU is an upstream mixed-functional-unit throughput test with a CPU reference, not a full application. Conv3 is the native convolution kernel. A 60% total reduction on MixFU is not a 60% OoO gain. The final matched OoO marginal gains remain much smaller, and the controlled 20–40% OoO target was not reached.

The new FCSR RTL is separate from the older cached integer-only window RTL. This round has not synthesized an integrated frontend/FCSR/expanded-candidate window or whole GPU. Its area must not be added to old window percentages and described as complete design area. No power, physical clock closure, or whole-GPU performance/area result is supplied. The earlier formal proof does not cover the new FP/load/frontend behavior.
