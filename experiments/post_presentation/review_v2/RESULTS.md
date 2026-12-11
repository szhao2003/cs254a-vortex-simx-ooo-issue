# Second review: checked findings

This is a research-results handoff, not the final report. No historical performance table or submitted PDF was rewritten. Cached Dependency remains the primary hardware contribution; Bounded Scan remains a cost/performance option. All first-round unsuccessful methods and data remain available.

## Corrections to carry into future writing

- Storage capacity, staging and scan depth are different: the initial SimX has four configured buffer slots plus a staged head, and scans up to five delivered positions. The fifth position was used. Historical `O4` labels are retained as history; `legacy5` names the actual full software scan in new tables. The initial standalone RTL stores four metadata entries. The five-entry study matches the number of visible positions, not the complete GPU pipeline.
- A second configuration issue was found through arbitration traces: the pinned default is `ISSUE_WIDTH = 2^clog2(up(NUM_WARPS/16))`, with fetch width derived from issue width. At 4/8 warps the widths are one; at 32 warps they are two. Original within-configuration In-order/OoO comparisons are matched and valid. Original cross-warp curves combine context count and front/backend width; they are not an isolated more-warps experiment. New W=32 runs explicitly fix both widths to one, and reuse W=4/8 points whose defaults already equal one. The updated warp figure uses only that fixed-width comparison.
- Ordinary pipeline-commit lines are packet events. LSU instructions can emit several legitimate commit beats. GTO checks now use separate eop instruction-count and last-packet scoreboard-release observations instead of interpreting repeated packet commits as duplicate instruction execution.

## A. Direct versus Cached equivalence

The same inputs drive both RTL variants at capacities four and five, every supported scan depth and both in-order/OoO modes: 18 configurations, five seeds each, 1,833,820 checked cycles. In addition to external selection/metadata/occupancy/ready outputs, the checker compares every valid queue entry and each valid cached RAW/WAR/WAW relation before and after clock edges. Invalid output metadata and invalid queue slots are outside the contract.

For five-entry full-scan OoO, Yosys SAT proves the assertions by temporal induction. The assumption is reset on the first clock edge; subsequent reset, push, accept, ready bits and metadata inputs are unrestricted. Valid queue equality, bounded/equal occupancy, equal output/handshake behavior, and the cached-dependency invariant are inductive assertions. A deliberately broken column-compaction implementation yields a real SAT counterexample; compilation or tool failures do not count as detection. Logs, scripts, source hashes, and the negative-control VCD are retained. This is a proof of the standalone metadata contract at that parameter setting, not full SimX/RTL or GPU equivalence. Other depth/capacity settings have same-input cycle checks, not a claim of parameterized formal proof.

## B. Five-entry hardware design space

All rows use the same 30-bit entry contract, five stored entries, interface, Nangate45 typical library, synthesis/ABC flow, 2 ns clock, 0.1 ns I/O and 5 fF load, with no extracted wires. The initial-style row reconstructs the earlier encode/compare queue-update method at capacity five; it is newly measured and is not a historical five-entry result. `direct` is the prefix-OR queue update originally optimized at capacity four. Its timing improvement does not automatically transfer to capacity five: both direct full-scan versions fail 2 ns here. Cached full scan passes.

| variant | entries | area_um2 | slack_ns | meets_2ns |
| --- | --- | --- | --- | --- |
| direct_d2 | 5 | 1433.208 | 0.2912 | True |
| direct_inorder | 5 | 1301.006 | 0.8153 | True |
| direct_d5 | 5 | 2266.054 | -0.8408 | False |
| direct_d3 | 5 | 1633.24 | -0.138 | False |
| direct_d4 | 5 | 1926.106 | 0.3323 | True |
| cached_d5 | 5 | 1934.086 | 0.4233 | True |
| cached_d2 | 5 | 1874.236 | 0.1348 | True |
| cached_d3 | 5 | 1912.54 | 0.3291 | True |
| cached_d4 | 5 | 1954.834 | 0.3413 | True |
| initial_style_inorder | 5 | 1293.292 | 0.5632 | True |
| initial_style_d5 | 5 | 2242.912 | -0.3635 | False |

Cached+Bounded is measured, not assumed to combine both benefits. At shallow depths its dependency-state/update machinery costs more than direct bounded scanning. Caching the whole relation can preserve state needed after later compaction, even when only a short prefix is currently searched. The library mapping is not monotonic in depth; use the measured table rather than extrapolating comparisons into area or frequency. The initial-style and prefix-OR head-only baselines are both included, so a slightly smaller valid in-order implementation is not hidden.

## C. More warps versus deeper scanning

All rows below fix input size, core count within each group, four lanes, GTO, four configured buffer slots plus staging, and issue/fetch width one. D1 is matched head-only; D2–D5 vary only scan depth within a row. Native W=4/8 hardware defaults are reused and W=32 is newly measured at width one. More warps can be more useful than deeper scanning, but the small blocked SGEMM2 workload also shows nonmonotonic behavior; neither more warps nor deeper scans are guaranteed improvements.

| cores | n | warps | issue_fetch | D1 | D2 | D3 | D4 | D5 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 16 | 4 | 1 / 1 | 55923 | 55923 | 55923 | 55923 | 55923 |
| 1 | 16 | 8 | 1 / 1 | 36225 | 36472 | 36576 | 36643 | 36643 |
| 1 | 16 | 32 | 1 / 1 | 31011 | 30719 | 30598 | 31005 | 31005 |
| 1 | 32 | 4 | 1 / 1 | 365268 | 365268 | 365268 | 365268 | 365268 |
| 1 | 32 | 8 | 1 / 1 | 230550 | 230290 | 228974 | 229904 | 229904 |
| 1 | 32 | 32 | 1 / 1 | 165134 | 165765 | 165451 | 166085 | 166085 |
| 4 | 16 | 4 | 1 / 1 | 17697 | 17697 | 17697 | 17697 | 17697 |
| 4 | 16 | 8 | 1 / 1 | 13587 | 14128 | 14231 | 14231 | 14231 |
| 4 | 16 | 32 | 1 / 1 | 15699 | 15798 | 15932 | 15786 | 15786 |
| 4 | 32 | 4 | 1 / 1 | 96381 | 96381 | 96381 | 96381 | 96381 |
| 4 | 32 | 8 | 1 / 1 | 72417 | 69816 | 68511 | 68099 | 68099 |
| 4 | 32 | 32 | 1 / 1 | 66492 | 65360 | 67156 | 65924 | 65924 |

## D. Additional upstream applications

The suite was chosen from source semantics before looking at speedups: vectorized SGEMV, a 27-neighbor 3D stencil, integer ranking sort, and a pointer-chasing latency workload. No kernel was rewritten to expose artificial ILP. For Sort, upstream `-n` multiplies by hardware threads. A first oversized 4096-element trial was stopped during the second repetition; its completed first baseline and incomplete logs are retained but are not a matched performance comparison. Subsequent runs hold total elements at 256 (arguments 16/4 at one/four cores). The stencil uses a valid `-n8` and the upstream default block size two; its `-b` option parser is inconsistent, so that option was not used. Pointer chase deliberately exposes a serial dependence chain and launches one thread; it is not evidence of parallel multi-core scaling. All results, including regressions and zero gains, are below.

| application | cores | input | D1 | D2 | D3 | D4 | D5 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| native_sgemv | 1 | -m64 -n64 | 12851 | 12851 | 12851 | 12851 | 12851 |
| native_sgemv | 4 | -m64 -n64 | 3683 | 3683 | 3683 | 3683 | 3683 |
| native_stencil3d | 1 | -n8 | 65206 | 65204 | 65204 | 65204 | 65204 |
| native_stencil3d | 4 | -n8 | 16842 | 16842 | 16842 | 16842 | 16842 |
| native_sort | 1 | 256 total elements | 446973 | 446973 | 446980 | 446976 | 446976 |
| native_sort | 4 | 256 total elements | 112152 | 112152 | 112157 | 112168 | 112168 |
| native_chase | 1 | -b65536 -i256 -w0 | 12969 | 12960 | 12960 | 12960 | 12960 |
| native_chase | 4 | -b65536 -i256 -w0 | 13489 | 13480 | 13480 | 13480 | 13480 |

## E. Regression analysis

See TRACE_FINDINGS.md and the full compressed traces. Six representative DEBUG=4 traces reproduce the release counts. GTO grant history is replayed independently per issue slot, with zero mismatches. Four-core SGEMM3 full scan versus adjacent-only executes the same 37,888 dynamic instruction identities and the same 8,896 LSU request packets. The first core-0 sequence divergence is a position-3 full-scan ALU versus another warp's head at cycle 2365. Mean first-LSU-request-to-last-response time increases from 57.463 to 72.096 cycles in adjacent-only, while issue-to-injection means remain similar. This localizes an observed latency change but does not isolate the responsible cache/bank/controller event or prove a unique critical-path cause.

Head-first suppresses most SGEMM2 bypasses and changes overlap. FP-boundary relaxation yields more bypasses but still takes more total cycles than full scan, despite slightly lower mean LSU request/response latency. It still issues only younger eligible integer ALUs early; no floating-point OoO candidate issue was added. These are mechanism-level observations and failed alternatives, not discarded data.

## F. GTO-on directed checks

Twenty runs cover head-only controls and depths 2–5 for the quick/retry, register hazards, divergent mask/store boundary, and deep-window probes. Every issued UUID is counted exactly once and all architectural instruction identities match their controls. A separate audit of all twenty traces verifies exactly one scoreboard release for each writeback instruction, never before its last writeback packet. The four depth variants exercise one-shot rejection and later exactly-once acceptance. Each boundary test preserves 32 partial-mask bypasses and 32 store-order checks. The deep stress test uses a debug-only, opt-in, 150-cycle hold of one identified ready head so all five delivered positions can fill. It exercises indices 1/2/3/4 as the allowed depth increases. This is correctness stress, not a performance experiment; the hook is compiled out of release builds and unset in all application traces.

## Performance/area interpretation and broader cost

joint_design_space.csv combines 34 complete workload/configuration groups with eleven hardware choices (374 points), using equivalent software selection depth for direct/cached variants. Each group has a feasible Pareto frontier at the 2 ns module constraint. Infeasible direct variants are marked and are not treated as meeting the target. A single global best configuration is not selected from favorable workloads.

These are joint SimX-cycle and standalone metadata-window costs, not measured GPU throughput per chip area. A per-core replicated-window area column is W times the measured module area and excludes arbitration, storage payload, scoreboard, FUs and memory. conditional_area_thresholds.csv gives an explicitly conditional break-even baseline-core area: W*delta_window_area/(cycle_speedup-1), assuming unchanged GPU frequency and zero other added integration cost. Negative or zero speedups have no favorable finite threshold from positive area overhead. Actual baseline-core area is unknown, so the file is a condition, not a GPU efficiency result.

A broader boundary was assessed from the actual package: for RV32 / four cores / 32 warps / four lanes, Verilator elaborates ibuffer_t at 116 bits and scoreboard_t at 111 bits, with 64 general register IDs and two special IDs. This establishes omitted fields; it does not measure their implementation cost. The installed Yosys lacks read_slang, which the upstream synthesis flow needs. A complete buffer/scoreboard/window integration and cycle calibration remain a separate implementation task. No whole-core area, equal-area GPU, power, energy, physical timing or integrated 5% cycle agreement is claimed. No arbitrary common-area denominator was invented to make the trade-off look better.

## Audit and decision

- new_release_logs_checked: 184
- new_performance_rows: 92
- reused_round1_release_logs: 660
- distinct_complete_software_depth_groups: 34
- joined_design_points: 374
- pairwise_cycle_checks: 1833820
- pairwise_configurations: 18
- additional_rtl_reference_cycles: 1427020
- formal_status: proved_inductively
- formal_negative_control: True
- gto_directed_runs: 20
- gto_writeback_audits: 20
- gto_deep_index: 4
- note: Counts across model variants are not unique stimuli or exhaustive coverage. Trace analysis is reported separately.

The defensible architectural result is a full-capacity cached window with preserved selection behavior and lower cost/timing than the corresponding direct full scan, plus a cheaper bounded family whose useful depth depends on the workload. Hardware proof and the completed design space strengthen this conclusion; they do not demonstrate broad application speedup or whole-GPU performance/area. Keep cached full scan as the primary contribution, direct bounded depths as alternatives, and the failed scheduling/classification attempts as ablations. Report writing is still deferred.
