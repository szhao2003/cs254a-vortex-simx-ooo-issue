# Post-presentation performance and cost study

The [v4 closure](closure_v4/README.md) completes the targeted bandwidth/feedback and packet audit, conservative performance sensitivity, matched frontend RTL and expanded-window cost models. Its [results](closure_v4/RESULTS.md) supersede v3 only where explicitly corrected; historical results remain in their original directories.

The [third round](performance_v3/README.md) explores performance-oriented changes. Its [results](performance_v3/RESULTS.md) distinguish instruction supply, concurrent FP flag updates, and the remaining incremental OoO benefit. Earlier sources, evidence and packages are retained; none of the new frontend/FP behavior is covered by the earlier integer-window formal proof.

The [second review](review_v2/README.md) adds direct/cached equivalence and a scoped inductive proof, complete five-entry depth/cost sweeps, GTO-on correctness, diverse upstream applications, fixed-width More Warps comparisons and packet-aware regression analysis. Use [its findings](review_v2/RESULTS.md) for the current interpretation; this page retains the first-round measurements and reproduction flow.

Start with [checked findings](RESULTS.md), [all application comparisons](results/application_comparison.csv), and [RTL costs](results/all_rtl_costs.csv). [PLAN.md](PLAN.md) records the questions and candidate methods before implementation. This work does not modify the submitted final report or presentation.

## What changed

| Method | Implementation | Result |
|---|---|---|
| Explicit scan depth | `SIMX_OOO_SCAN_DEPTH=1..5` | Separates storage capacity from comparison/selection depth |
| Adjacent-only bypass | Depth 2, same storage and GTO | Much lower window cost; some applications improve, others lose deeper-window benefits |
| Insertion-time dependency cache | `issue_window_cached.sv` | Full-lookahead behavior with fewer repeated comparisons; lower area and improved timing |
| Head-first warp filter | `SIMX_OOO_HEAD_FIRST=1` | Evaluated; inconsistent performance, disabled by default |
| FP-boundary relaxation | `SIMX_OOO_CROSS_FP=1` | Evaluated with conversions, hazards, and masks; inconsistent performance, disabled by default |
| Cached ordering boundaries | `issue_window_cached_boundary.sv` | Evaluated; worse mapped area than register-only caching, not selected |

The selected deliverables are the full-lookahead register-dependency cache and a separately measured low-cost adjacent-only alternative. There is no claim that one software policy wins every workload.

## Capacity correction

The initial patched SimX allocates four configured buffer slots **plus a staged head**, and scans all delivered entries. Its maximum scan depth is five. Initial baseline and OoO modes share this capacity. The original four-entry RTL is a separate metadata-window cost experiment. We retain the old `O4` labels in historical files, use `legacy5` in the new sweeps, and explicitly evaluate both four- and five-entry RTL boundaries. Five-entry RTL is still a standalone contract model, not integrated GPU hardware.

## Important results

All areas below use Nangate45 typical cells, a 2 ns clock, 0.1 ns I/O delays, and 5 fF loads, without extracted wires.

| Standalone RTL | Entries | Area (um2) | Setup slack (ns) |
|---|---:|---:|---:|
| Initial in-order | 4 | 1046.710 | +1.0102 |
| Initial full scan | 4 | 1643.348 | +0.4249 |
| Adjacent-only | 4 | 1178.114 | +0.3510 |
| Cached full scan | 4 | 1524.978 | +0.5037 |
| Extended in-order model | 5 | 1301.006 | +0.8153 |
| Extended direct full scan | 5 | 2266.054 | -0.8408 |
| Extended adjacent-only | 5 | 1433.208 | +0.2912 |
| Extended cached full scan | 5 | 1934.086 | +0.4233 |

The cached four-entry implementation's own in-order area is 1048.040 um2, not 1046.710; both are recorded. Adjacent-only overhead is 12.55% at four entries and 10.16% at five entries. Full-lookahead caching reduces total window area by 7.20% at four entries and 14.65% at five entries relative to the corresponding direct full scan. These percentages are not whole-core overheads.

Adjacent-only preserves the original best controlled result, 3100 to 2974 cycles, and changes one-core OpenCL SGEMM2 from 18656 to 18318 cycles. It also regresses four-core SGEMM and SGEMM3 relative to their in-order baselines, so retain the full application table. Cached full scanning is a hardware reorganization of the same selection contract; the software full-scan results are not newly measured integrated-RTL performance.

## Reproduce on the existing project machine

Run in Ubuntu/WSL, not directly in PowerShell. Paths below refer to the checked local machine. The research checkout is separate from the validated initial checkout.

```bash
study='/mnt/d/A Course UCLA/CS 254A/Project/Checkpoint_Repository/experiments/post_presentation'
export VORTEX_RESEARCH=/home/zhao2003/cs254a_project3/vortex_research_20261210
export VORTEX_STOCK=/home/zhao2003/cs254a_project3/vortex_current
export VORTEX_TOOLS=/home/zhao2003/tools_vortex302
cd "$VORTEX_RESEARCH/build"
../configure --xlen=32 --tooldir="$VORTEX_TOOLS"
make -C sw/runtime/simx -j4
```

For a new research checkout, use the root README's pinned source/toolchain setup but apply `patches/simx_ooo_research_da55a516.patch` **instead of** the initial patch. It is a complete patch against clean `da55a516`, and `git apply --check` passed on the clean baseline. Do not stack the two full patches. `prepare_simx.py` and `enable_fp_cross.py` document how this particular research copy was developed; do not run them again on an already patched research source.

Run the sweeps sequentially: they share a build/configuration directory.

```bash
python3 "$study/run_simx.py" apps
python3 "$study/run_simx.py" matrix
python3 "$study/run_simx.py" apps --fp --output "$study/results/fp"
python3 "$study/run_dse.py"
bash "$study/run_validation.sh"
```

Every policy uses matched storage, workload, lanes, warp count, core count, and GTO within its comparison. Each row repeats twice and must pass result verification and counter consistency. Initial baseline/full-scan applications and controlled results are checked against the original CSVs. DSE is a fixed factorial study of SGEMM2 sizes 16/32, 4/8/32 warps, and one/four cores; it does not replace the original application suite.

For an individual application invocation, retain its normal `CONFIGS` and use:

```bash
export SIMX_GTO=1 SIMX_OOO_WINDOW=1 SIMX_OOO_STATS=1
export SIMX_OOO_SCAN_DEPTH=2
export SIMX_OOO_HEAD_FIRST=0 SIMX_OOO_CROSS_FP=0
```

Depth 5 with the two optional flags disabled reproduces the initial selection policy. Depth 1 is head-only selection. `SIMX_OOO_WINDOW=0` disables bypass regardless of the depth.

## Reproduce RTL studies

The scripts use the existing tool locations by default. Other machines can set `VERILATOR`, `YOSYS`, `STA`, and `LIBERTY`. Install the versions and library specified in the root README; a fresh OS installation has not been tested here.

```bash
cd "$study"
python3 make_capacity_study.py
python3 make_cached_study.py
python3 make_boundary_cached_study.py
python3 run_rtl.py
python3 run_capacity_rtl.py
python3 run_cached_rtl.py
python3 run_boundary_cached_rtl.py
python3 check_bounded_mutations.py
python3 check_cached_mutations.py
```

Each RTL variant is checked against an independent list/register-set model in both modes, with five seeds, 20000 random cycles per seed, and directed/drain cases. Those cases exercise masks, typed register IDs, all legal selection positions, rejected transfers, reset, compaction, and simultaneous full refill. The new mutation campaigns include passing controls and 22 detected functional faults; compilation failures never count as detections.

For the cached design, the new instruction's dependency against each surviving older instruction is computed on insertion. Each cached bit records register RAW/WAR/WAW conflict; ordering checks remain live in the selected version. Removing an instruction compacts both matrix rows and columns. The source parameter defaults are four entries/full scan; the five-entry experiments elaborate the same source at capacity/depth five. The stable source copies are `src/rtl/issue_window_cached.sv` and `src/rtl/issue_window_bounded.sv`. Only one alternative should be compiled as module `issue_window` at a time.

## Audit and figures

```bash
python3 "$study/analyze_results.py"
```

This requires Python with matplotlib and numpy. It independently checks the 660 release logs against 330 configuration/policy rows, checks original results, aggregates the reference and mutation checks, and writes `results/AUDIT.json`, derived tables, and figures. Reference-vector files are generated temporarily; coverage JSON, checker logs, mapped netlists, cell counts, timing reports, and source/library hashes are retained. `results/fp-probe/checks.json` records actual FP crossings and WAR/mask checks.

The original PDFs and published initial CSVs remain unchanged. No GitHub push is part of this local study. No peer-group code, data, or design conclusions were used.
