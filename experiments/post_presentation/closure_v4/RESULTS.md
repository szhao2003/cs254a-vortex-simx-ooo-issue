# Final technical closure: checked timing, packet release and local cost

The main performance results survive a stricter hardware-facing frontend. V4 fixes a real double-transfer opportunity, makes FCSR release independent of EOP ordering, repeats the key ablations, and adds matched frontend/expanded-window hardware costs. It does not claim whole-GPU RTL integration or measured whole-core performance/area.

## What changed after v3

1. **One frontend transfer per slice per cycle is now enforced.** The old two-entry FIFO capacity check did not enforce port bandwidth. Four-warp diagnostics observed two accepted words in a cycle; those are removed in the default mode. Old data is preserved as historical evidence, not overwritten.
2. **Registered early feedback is available and measured.** Fast handoff remains an explicitly optimistic combinational scheduler-bypass option. The conservative option makes the warp available one cycle later.
3. **FCSR release counts all committed packets.** A dedicated functional token survives release builds and packet copying; packet count, distinct IDs and single release are checked. EOP-first/scrambled arrival is tested directly using the actual helper.
4. **The major new hardware paths are synthesized.** There are baseline/line/early/combined frontend models, both feedback timings, and matched integer/expanded metadata-window models. Unchanged FCSR controller RTL is remapped with the same timing-aware settings.

The precise source/path/timing evidence and limits are in [AUDIT_NOTES.md](AUDIT_NOTES.md).

## Main repeated performance results

One core, four lanes, explicit issue/fetch width one, GTO enabled, unchanged upstream kernels and matched capacity. MixFU uses four configured slots plus staging; Conv3 uses eight plus staging. Each final point was run twice with identical counters and output checks.

| Workload | Warps | Original frontend, correct serial in-order | Strict fast combined pipeline | Registered-feedback combined pipeline | Registered total reduction |
|---|---:|---:|---:|---:|---:|
| MixFU `-n16 -i64` | 1 | 1,200,480 | 459,356 | 509,820 | 57.53% |
| Conv3 `-n16` | 1 | 50,896 | 28,030 | 28,553 | 43.90% |
| MixFU `-n16 -i64` | 4 | 301,102 | 239,996 | 241,666 | 19.74% |
| Conv3 `-n16` | 4 | 13,019 | 9,153 | 9,551 | 26.64% |

The one-warp strict-fast results reproduce the v3 headline reductions (61.74% MixFU and 44.93% Conv3). They are not driven by double transfer in those one-warp runs. The four-warp numbers change slightly after enforcing the port. Fast module timing alone does not establish timing closure through the external warp scheduler; the registered version is the conservative conclusion.

MixFU is an upstream mixed-FU throughput test with a CPU reference, not a complete application. Conv3 is a native convolution kernel. These percentages are total pipeline cycle reductions, **not pure OoO gains**. No energy or physical wall-clock speedup is measured.

## Attribution and interactions

The complete frontend, FCSR and issue tables are in [performance/cycles.csv](results/performance/cycles.csv), [headline_summary.csv](results/headline_summary.csv), and [issue_attribution.csv](results/issue_attribution.csv).

For one-warp MixFU, registered-feedback in-order cycles are:

| Design | Cycles |
|---|---:|
| Original frontend, serial FCSR | 1,200,480 |
| Line reuse only, serial FCSR | 899,349 |
| Early handoff only, registered, serial FCSR | 1,085,849 |
| Combined registered frontend, serial FCSR | 897,043 |
| Combined registered frontend, concurrent flags, in-order | 506,294 |
| Same frontend/flags, expanded OoO | 509,820 |

Concurrent flags save **43.56% against the same registered frontend**, versus 48.15% with fast feedback. With the original frontend, concurrent flags alone save only 0.23%. Supply and false-dependency removal interact; their percentages cannot simply be added. Expanded OoO slightly regresses relative to optimized in-order on conservative MixFU (−0.70%). That result is retained, and optimized in-order is a legitimate alternative design point.

For one-warp Conv3, line reuse alone gives 31,368 cycles; registered early-only gives 47,086; their combination gives 30,467. Concurrent flags add no benefit. Expanded issue reduces 30,467 → 28,553, a **6.28% marginal reduction**. At the earlier delayed-link point, final-source repeat runs give 42,627 → 38,824, **8.92% marginal reduction** with registered feedback; the fast point still gives 9.03%. Link delay 24 is the D-cache request/response link setting, not DRAM latency.

The issue ablation distinguishes integer-only, FP-boundary crossing by integer work, load-only, FP-candidate support, and full expanded issue. Enabling FP candidates also permits safe crossing of older FP instructions, so it must not be treated as an isolated candidate-class toggle. Added boundary-only controls separate those effects. For conservative Conv3: original integer-only 30,467; integer FP-boundary crossing 29,891; load plus that boundary crossing 29,100; FP-candidate mode 28,745; expanded 28,553. For conservative MixFU, boundary-only gives 505,406 while genuine FP-candidate mode gives 509,820: more eligible instruction classes are not always better for elapsed cycles. These are attribution controls, not a new kernel/design search.

## Frontend hardware evidence

The model is **per frontend slice**, with a 64-byte data copy, 26-bit RV32 line tag, valid state, address match, word selection, fill/replacement control, two-entry fetch and decode staging, early predecode/PC+4, finite handshakes/backpressure and optional feedback registers. Line data is shared by the slice's warps, as in SimX. It is not multiplied by warp count. Full I-cache/MSHR, warp-PC storage/arbitration and full decode are outside both matched variants.

Selected one-warp/single-slice results:

| Frontend | Area (µm²) | Sequential / combinational area (µm²) | Setup slack at 2 ns |
|---|---:|---:|---:|
| Matched baseline | 2,587.914 | 931.532 / 1,656.382 | +0.7236 ns |
| Line reuse only | 7,107.254 | 3,368.890 / 3,738.364 | +0.4927 ns |
| Early handoff, fast | 2,594.564 | 940.576 / 1,653.988 | +0.6446 ns |
| Early handoff, registered | 2,839.284 | 1,094.324 / 1,744.960 | +0.6643 ns |
| Combined, fast | 7,270.578 | 3,377.934 / 3,892.644 | +0.5678 ns |
| Combined, registered | 7,464.758 | 3,531.682 / 3,933.076 | +0.4705 ns |

Thus the conservative frontend increment is **4,876.844 µm² per slice** in this model, not a whole-core percentage. The four-warp-addressing version has baseline 2,623.292 and combined registered 7,610.260 µm² (+4,986.968); its slack is +0.4600 ns. Increased storage/fanout is a real cost, not assumed free.

All 12 frontend configurations pass independent cycle/reference checks (144,000 cycles total). They cover response/hit contention, fresh-fill handling, full queues, simultaneous pop/push, backpressure, reset/invalidate, every word position, and feedback state. Raw default-ABC mapping had severe high-fanout violations. Those failed results remain under `frontend_rtl_raw`. Accepted results use matched drive/load-aware ABC buffering/sizing for **all** baselines and variants, with buffer costs included. All use the same Nangate45 typical library, 2 ns clock, 0.1 ns I/O delays, 5 fF output load, no wire parasitics. This is pre-layout local timing, not physical clock closure through the GPU.

## Expanded window and FCSR hardware

The window uses a common 35-bit metadata format for all modes, including FCSR masks and wider instruction classes. It caches typed register/FCSR/memory-order conflicts at insertion. In-flight readiness, full instructions, FU admission and warp arbitration stay external.

| Entries | In-order area | Integer-only cached area | Expanded cached area | Expanded setup slack |
|---:|---:|---:|---:|---:|
| 5 | 1,533.490 | 2,278.290 | 2,346.120 µm² | +1.0052 ns |
| 9 | 2,743.524 | 4,314.786 | 4,470.662 µm² | +0.8535 ns |

The integer baseline does not implement disabled FP/load dependency checks. Expanded checking/selection adds 67.830 µm² at five entries and 155.876 µm² at nine entries, about 3.0% / 3.6% of the matched integer-only cached window. Both modes already store the common 35-bit metadata; this is not the full integrated cost of FP/load support. Initial generic-comparator models are preserved separately but do not set the accepted increment. These tables must not be directly substituted for the historical 30-bit-window area tables. All six final parameter settings pass reference selection/metadata/queue checks (108,000 cycles), including actual FP/load bypass, boundaries, FCSR conflicts, full refill and resets. Earlier formal proofs are retained but do not cover this new contract.

Remapped FCSR reservation-controller costs are 144.970 → 210.140 µm² for one warp and 590.520 → 847.476 for four warps. Both variants track readers correctly; concurrent writers add 65.170 / 256.956 µm² respectively. All four meet the local 2 ns constraint. Packet completion/transport and a full FPU are excluded; no free hardware implementation of the new software bookkeeping is assumed.

## Conditional performance/area interpretation

[conditional_area_budget.csv](results/conditional_area_budget.csv) explicitly assumes one frontend slice, separate FCSR controller, and replicated per-warp metadata windows at the stated matched capacity. It subtracts matched local baseline areas. It does not sum unrelated absolute areas or claim a measured whole-core Pareto frontier.

For one-warp conservative frontend + concurrent FCSR **in-order**, the known component increment is 4,942.014 µm². Adding the expanded window gives 5,754.644 for five entries or 6,669.152 for nine entries. These are structural component budgets; shared logic, full scoreboards, packet tracking, interfaces and routing have not been integrated. The table includes separate illustrative unmeasured increments of 0/1,000/5,000 µm², not fabricated measured costs.

With baseline core area `A`, known increment `D`, unmeasured increment `U`, and simulated speedup `S`, an area-efficiency break-even condition at equal frequency is `A > (D + U) / (S - 1)`. With `U=0`, the conservative MixFU in-order point requires `A > 3,604 µm²`; the conservative Conv3 expanded point requires `A > 8,523 µm²`. **These are optimistic conditional thresholds, not measured GPU area or proof that efficiency improves.** Extra unmeasured hardware raises the threshold. The CSV retains that sensitivity rather than assuming unknown cost is zero.

This now gives the instructor evidence for the main frontend cost and its timing, a checked FCSR mechanism, and a scoped expanded-window increment. It still does not provide whole-core area, power, end-to-end 5% SimX/RTL agreement, physical timing or full GPU integration.

## Closure status

- P0 frontend bandwidth/feedback audit: completed; real port issue fixed, legacy diagnostics preserved, strict and registered results measured.
- P0 FCSR packet audit: completed for the declared configuration; all-packet release implemented and targeted/integration tests pass.
- P0 frontend RTL synthesis/timing: completed with matching local baseline, both feedback choices and full line storage.
- P1 key ablations and expanded-window local cost: completed, including boundary/candidate attribution and negative outcomes.
- Evidence checks: 144 performance runs/72 identical repeat pairs, 60 FCSR integration runs/10,496 checked outputs, 12 frontend/memory regressions, local RTL reference campaigns, mapped-cell area sums, and clean patch/source reconstruction.

Use registered-feedback results as the conservative main conclusion and fast results as a timing-assumption comparison. Preserve optimized in-order as an alternative when expanded issue does not help. Source/patch hashes identify the published implementation. The report is submitted separately; [the artifact guide](../../../docs/REPRODUCE.md) provides portable build and fresh-synthesis commands.
