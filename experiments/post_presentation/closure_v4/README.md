# Final technical closure, v4

Read [RESULTS.md](RESULTS.md), [AUDIT_NOTES.md](AUDIT_NOTES.md), [headline_summary.csv](results/headline_summary.csv), and [AUDIT.json](results/AUDIT.json). This study is published on `final-evaluation`; earlier rounds and their evidence remain included. Reports/slides were not replaced. Historical notes elsewhere describe the snapshots before publication.

## Source and experiment boundaries

The final isolated source is `/home/zhao2003/cs254a_project3/vortex_closure_20261210`, pinned to upstream `da55a516a48b49013724f697d3c12a48932b449f`, using the existing RV32 v3.0.2 toolchain at `/home/zhao2003/tools_vortex302`.

Apply `patches/simx_closure_v4_da55a516.patch` **alone** to clean pinned upstream source. It includes all required earlier functionality and the new packet header. Do not stack it with an old patch or rerun one-time mutation scripts. The full patch was applied to pristine files and resulting sources compared byte for byte with this checkout; see [SOURCE_SNAPSHOT.json](results/SOURCE_SNAPSHOT.json). No new clean OS/toolchain installation was tested.

When copying an existing configured checkout, rerun configure: generated `VORTEX_HOME` is absolute. A first copied-path attempt here was rejected because new audit counters were absent. This was fixed before accepting v4 measurements.

```bash
cd /home/zhao2003/cs254a_project3/vortex_closure_20261210/build
../configure --xlen=32 --tooldir=/home/zhao2003/tools_vortex302
grep VORTEX_HOME config.mk
```

## Run on the configured machine

Use Ubuntu Bash. Run SimX jobs one at a time; they share a build directory. RTL jobs use independent temporary builds.

```bash
study='/mnt/d/A Course UCLA/CS 254A/Project/Checkpoint_Repository/experiments/post_presentation/closure_v4'
python3 "$study/run_performance.py"
python3 "$study/run_boundary_controls.py"
python3 "$study/run_validation.py"
python3 "$study/check_mixed_flags.py"
python3 "$study/run_frontend_rtl.py"
python3 "$study/run_window_rtl.py"
python3 "$study/run_fcsr_cost.py"
```

Performance has 128 main runs plus 16 boundary-attribution controls (72 repeat pairs), all output checked. It is a targeted ablation set: original/line-only/early-only/combined frontend, correct serial/shared FCSR, integer-only/FP-only/load-only/expanded issue, plus selected four-warp and delayed-link controls. The added controls distinguish younger integer ALUs crossing older FP instructions from genuine FP candidates. It is not a full Cartesian sweep. The first run in each configuration invokes upstream `blackbox.sh`; subsequent policies reuse the same compiled kernel. Comparison flags fix one core, four lanes, issue/fetch width one and GTO enabled. Main MixFU uses four slots plus staging; Conv3 uses eight plus staging. Capacity stays matched within every comparison.

Default frontend behavior is strict single transfer per slice per cycle. Set `SIMX_FRONTEND_CONSERVATIVE=1` to register early feedback. `SIMX_FRONTEND_LEGACY_PORTS=1` restores v3's potentially double-transfer behavior for diagnostics only; conservative mode always enforces strict ports. `SIMX_FCSR_SERIAL_READERS=1` is the final correct serial control; `SIMX_FCSR_OVERLAP=1` additionally permits ordinary commutative flag writers. Test holds/rejection injection are disabled in performance runs.

Validation runs 48 ordinary FCSR cases across both timing modes, 12 mixed-lane flag cases, 12 frontend/memory regressions, and a focused arbitrary-packet-order helper test. `prepare_validation.py` derives the existing directed fixtures; it does not alter v3 sources/data. New helpers and their errors are included in the complete patch.

The tools are the previously installed Yosys, Verilator and OpenSTA documented in earlier rounds. New local RTL comparisons all use Nangate45 typical, 2 ns clock, 0.1 ns I/O delay, 5 fF output load, no wire parasitics, and ABC timing-aware mapping with `BUF_X1`, 5 fF load, and 2000 ps target. Raw unconstrained-ABC frontend results are retained in `results/frontend_rtl_raw`: their severe high-fanout timing failures are **not** the accepted timing results. The buffered results include the buffer/drive-strength area. These settings differ from the earlier default-ABC area tables, so only matched new tables should be subtracted here.

`run_window_rtl.py` reuses completed measured rows. To rerun all six points, use a new output copy rather than mixing old and changed sources. The nine-entry Verilator model is compiled at `-O0` solely to avoid a very slow host C++ optimizer; RTL synthesis settings and simulation behavior do not change. The stopped initial compiler attempt is retained. One-time `stop_slow_validation_build.py` is historical cleanup, not a reproduction step.

## Check and plot existing evidence

Run with Windows Python/matplotlib, or a Linux Python with matplotlib installed. This does not run simulations:

```powershell
python 'Project/Checkpoint_Repository/experiments/post_presentation/closure_v4/analyze.py'
```

It reparses performance logs, checks repeatability and matched binaries/instruction counts, verifies strict-port counters, integration completion, RTL model checks, cell-area sums, positive buffered timing and source hashes, then writes the summaries and two figures. `export_snapshot.py` regenerates the full patch/source snapshot on the configured Linux checkout.

## Cost-model interpretation

Frontend costs are per slice, FCSR controller costs per represented core's warp count, and metadata windows per warp. [conditional_area_budget.csv](results/conditional_area_budget.csv) uses an explicitly assumed composition of nonoverlapping components with replicated per-warp windows. It uses **area differences against functionally matched local baselines**, not the sum of unrelated absolute module areas.

The table is a conditional budget, not measured whole-core PPA. The baseline core area is unknown. Unmeasured integration/packet/transport increments are explicit assumptions (0/1000/5000 µm² illustrate sensitivity; they are not measured estimates). The zero-unknown row is an optimistic necessary threshold, not proof of area efficiency. Physical sharing, routing, timing and power remain unmeasured. See the audit notes before citing a combined result.
