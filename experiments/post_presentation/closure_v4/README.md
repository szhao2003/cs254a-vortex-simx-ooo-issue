# Final technical closure, v4

Read [RESULTS.md](RESULTS.md), [AUDIT_NOTES.md](AUDIT_NOTES.md), [headline_summary.csv](results/headline_summary.csv), and [AUDIT.json](results/AUDIT.json). This study is published on `final-evaluation`; earlier rounds and their evidence remain included. Reports/slides were not replaced. Historical notes elsewhere describe the snapshots before publication.

## Current reproduction entry point

Follow [docs/REPRODUCE.md](../../../docs/REPRODUCE.md) from a fresh checkout. It covers Ubuntu dependencies, the pinned Vortex source/toolchain, the complete final patch, SimX checks, public Nangate45 library verification and fresh RTL synthesis. Commands use reader-selected paths:

```bash
export VORTEX_ROOT="$HOME/cs254a-vortex-final"
export VORTEX_OUTPUT="$HOME/cs254a-reproduce-first"
export STUDY="$PWD/experiments/post_presentation/closure_v4"
python3 "$STUDY/run_smoke.py"
```

Configure and build Vortex before running the smoke test, as described in the guide. Apply `patches/simx_closure_v4_da55a516.patch` alone to clean upstream `da55a516a48b49013724f697d3c12a48932b449f`; never stack older patches. Use RV32 toolchain v3.0.2. Source hashes in [SOURCE_SNAPSHOT.json](results/SOURCE_SNAPSHOT.json) still identify the unchanged implementation; absolute paths in old raw records describe the original campaign only.

## Fresh runs and preserved evidence

Current runners accept `VORTEX_ROOT`, `VORTEX_OUTPUT`, `YOSYS`, `VERILATOR`, `STA` and `LIBERTY` as applicable. They create independent output folders, refuse existing nonempty result folders and never write into the archived study directories. The window runner now executes every synthesis point instead of skipping rows found in a committed CSV. Select a new output root for a rerun.

The optional `RTL_RUNTIME_PREFIX` supports relocatable tool distributions; ordinary installed tools need no author-specific runtime prefix. Recorded versions are Yosys 0.57+157 (b9dc57841), Verilator 5.028 and OpenSTA 2.0.17. Version changes can change mapping results even when functional checks pass.

Main experiment runners are `run_performance.py`, `run_boundary_controls.py`, `run_validation.py`, `check_mixed_flags.py`, `run_frontend_rtl.py`, `run_window_rtl.py` and `run_fcsr_cost.py`. Run SimX jobs sequentially; RTL jobs use independent temporary builds. Directed fixtures are checked in; wrappers no longer regenerate source files. Old preparation/export/cleanup scripts remain historical technical provenance, not required entry points.

The recorded campaign has 144 performance runs/72 matching pairs, 60 FCSR integration cases and 12 frontend/memory regressions. Capacity, GTO, timing assumptions, raw failed alternatives and model boundaries remain documented in [RESULTS.md](RESULTS.md) and [AUDIT_NOTES.md](AUDIT_NOTES.md). Fresh output is separate from published measurements. Cleanup verification is described in [SUBMISSION_CHECK.md](../../../docs/SUBMISSION_CHECK.md).

New local RTL comparisons retain Nangate45 typical, 2 ns, 0.1 ns I/O delay, 5 fF output load and matched drive/load-aware ABC mapping. Archived `frontend_rtl_raw` failures are not accepted timing results. Standalone positive slack is not whole-GPU clock closure. The unchanged FCSR controller reuses its prior functional validation, but its synthesis/netlist/timing execute afresh.

`analyze.py` is the historical evidence-analysis script, not a source build or synthesis command. It requires matplotlib and re-derives the archived tables/figures; ordinary readers can inspect the published CSVs and AUDIT.json without running it. Use the portable runners for fresh reproduction instead of executing historical one-time scripts.

## Cost-model interpretation

Frontend costs are per slice, FCSR controller costs per represented core's warp count, and metadata windows per warp. [conditional_area_budget.csv](results/conditional_area_budget.csv) uses an explicitly assumed composition of nonoverlapping components with replicated per-warp windows. It uses **area differences against functionally matched local baselines**, not the sum of unrelated absolute module areas.

The table is a conditional budget, not measured whole-core PPA. The baseline core area is unknown. Unmeasured integration/packet/transport increments are explicit assumptions (0/1000/5000 µm² illustrate sensitivity; they are not measured estimates). The zero-unknown row is an optimistic necessary threshold, not proof of area efficiency. Physical sharing, routing, timing and power remain unmeasured. See the audit notes before citing a combined result.

## Pinned installation and independent output verification

[REPRODUCE.md](../../../docs/REPRODUCE.md) now includes a checksum-pinned installation of the measured RTL tools, matplotlib, the earlier Direct/Bounded/Cached cost commands, and the limited induction-proof replay. Use `verify_fresh.py --output "$VORTEX_OUTPUT" --suite <smoke|performance|validation|rtl|legacy|formal|all>` after executing the corresponding runners. It checks fresh evidence against published expectations; `analyze.py` only analyzes the archive. Earlier default-ABC costs and final timing-aware costs remain separate flows.
