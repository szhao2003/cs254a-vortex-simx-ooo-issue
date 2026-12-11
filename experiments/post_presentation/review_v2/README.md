# Second optimization review: reproduction and evidence

Read [RESULTS.md](RESULTS.md), [TRACE_FINDINGS.md](TRACE_FINDINGS.md), [AUDIT.json](results/AUDIT.json), and the two [figures](figures/) first. This round completes evidence around the existing Cached Dependency and Bounded Scan implementations; it does not produce a final report.

## Architecture terms

- Configured instruction-buffer storage: four slots per warp in the pinned configuration.
- Staged head: one additional delivered position represented in SimX's container.
- Scan depth: one through five, including the head. Reducing depth does not reduce storage.
- Standalone entries: four in the historical prototype, five in this round's matched cost study. Entries hold 30-bit metadata, not full `ibuffer_t` payloads.

The old `O4` label is historical. The old software scan can reach position five; it is called `legacy5` in the new datasets. No historical result was changed to make the name fit.

## Reuse and new measurements

| Evidence | Reused | Added |
|---|---|---|
| Original application depth sweep | Head-only and depths 2–5 | No repeat |
| Original controlled matrix | Head-only and depths 2–5 | GTO deep-window correctness stress |
| Five-entry direct RTL | Depths 1/2/5 | Depths 3/4 |
| Five-entry cached RTL | Full depth 5 | Depths 1/2/3/4 |
| SGEMM2 size/core/warp DSE | Head-only, depth 2, depth 5 | Middle depths 3/4; fixed-width W=32 controls |
| Independent reference checking | All first-round campaigns | Same-input Direct/Cached checks and a scoped formal proof |
| Applications | Entire first-round suite | Native SGEMV, stencil3d, integer Sort, pointer Chase |

## Run on the configured WSL machine

Use Ubuntu Bash. The first-round README documents tools, source pin, and paths. These scripts operate on the isolated research checkout. A clean source checkout should apply the complete `patches/simx_ooo_research_da55a516.patch` instead of the initial patch; it already includes observation/test hooks. Do not run `prepare_*_hooks.py` again on that source.

```bash
study='/mnt/d/A Course UCLA/CS 254A/Project/Checkpoint_Repository/experiments/post_presentation'
v2="$study/review_v2"
```

Independent RTL work may run concurrently. SimX performance, GTO correctness and application-trace jobs must run sequentially because they share the research build directory.

```bash
python3 "$v2/equivalence.py"
# Retry only a failed tool setup/proof, without repeating simulations:
python3 "$v2/run_formal.py"
python3 "$v2/formal_negative_control.py"
python3 "$v2/run_rtl_missing.py"
python3 "$v2/run_initial_style.py"

python3 "$v2/run_performance.py"
python3 "$v2/run_fixed_width.py"
python3 "$v2/run_gto_correctness.py"
python3 "$v2/check_gto_writeback.py"
python3 "$v2/run_application_traces.py"
python3 "$v2/assess_broader_cost.py"
```

`run_performance.py` reuses completed policy groups and writes only unfinished ones; the prior data must be from the same code/configuration. Other runners write their own named result directories. Historical first-round result directories are retained. The oversized initial Sort trial is retained separately and excluded from the fixed-size comparison. The script `stop_oversized_trial.py` was a one-time cleanup for that owned trial, not a reproduction prerequisite.

The old SGEMM2 cross-warp DSE uses upstream defaults, which set issue/fetch width two at 32 warps versus one at 4/8. This round's isolated warp-count comparison reuses width-one W=4/8 rows and newly measures W=32 with `-DVX_CFG_ISSUE_WIDTH=1 -DVX_CFG_FETCH_WIDTH=1`. Both the default-width and fixed-width results remain in `software_depths.csv` with explicit width columns. Only fixed-width rows appear in `warps_vs_depth.png`.

## Check/plot without rerunning experiments

Python needs numpy and matplotlib for figures. These analysis scripts run on Windows or Linux:

```bash
python3 "$v2/analyze_traces.py"
python3 "$v2/trace_notes.py"
python3 "$v2/check_gto_writeback.py"
python3 "$v2/analyze_design_space.py"
python3 "$v2/write_findings.py"
```

`analyze_design_space.py` checks all 184 new release logs, original-data consistency at overlapping design points, reference checks, formal status/negative control, and GTO campaign completion. `analyze_traces.py` verifies gzip hashes and instruction counts, replays GTO separately per issue slot, distinguishes packet commits from instruction-count/release events, and writes load timing/identity tables. No extra simulation is implied by running the analysis.

## Key files

- `results/equivalence/`: shared-input miter sources, 90 seed-run logs/coverage files, direct/cached valid-state comparisons and formal evidence. Only the five-entry/full-scan/OoO parameter setting has a completed inductive proof; other parameters have cycle comparisons.
- `results/formal_negative_control/`: intentionally broken cached-column update, SAT failure log and a counterexample VCD. This is a sensitivity check, not a design failure.
- `results/rtl_direct_missing/`, `rtl_cached_bounded/`, `rtl_initial_style/`: source hashes, model checks, mapped netlists, cell counts and timing reports. The initial-style five-entry row is newly reconstructed/measured, not a historical result.
- `results/performance/`: two repetitions per missing-depth/application point; correctness output and counters. Sort's total input is fixed at 256 elements across core counts.
- `results/fixed_width_warps/`: explicit width-one W=32 runs, two repetitions per point.
- `results/gto_correctness/`: 20 directed runs, source/disassembly, packet-aware traces, injected-retry and deep-index checks, and writeback-release audit. Disassembly is captured after the upstream driver finishes rebuilding the executable.
- `results/application_traces/`: six full compressed traces and uncompressed hashes, per-instruction compressed CSVs, grant audit, first divergences, matched load deltas and selected raw excerpts. Linux originals remain at `/home/zhao2003/cs254a_project3/review_v2_traces`.
- `results/broader_cost/`: source-package elaboration finds `ibuffer_t=116` bits, `scoreboard_t=111` bits, 64 register IDs/two special IDs for the recorded configuration; installed synthesis frontend assessment.
- `results/joint_design_space.csv`: 374 scoped joint performance/window-cost points across 34 complete configurations, with feasible Pareto labels.
- `results/conditional_area_thresholds.csv`: conditional baseline-core area thresholds, not actual GPU area or efficiency.

## Correctness and claim boundaries

The formal miter assumes reset on the first edge, then permits arbitrary metadata, readiness, push/accept and later reset. It compares outputs only when valid, all occupied payload slots, occupancy/handshakes, and each valid cached relation. Debug ports expose state but do not change queue transitions; measured synthesis uses the original sources without those extra debug ports/assertions.

The GTO deep test's explicit head hold is debug-only, opt-in and compiled out of release builds. It is never enabled in application performance or regression traces. The FP option still reorders only younger integer ALUs. No scheme here supplies full GPU RTL integration, whole-core area, equal-area hardware, power/energy, physical clock closure or end-to-end 5% SimX/RTL cycle agreement.
