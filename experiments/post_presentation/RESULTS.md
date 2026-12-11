# Checked optimization results

These are experiment notes for a later report, not a rewritten final report. The initial implementation, original CSVs, and submitted PDFs are retained.

## Main findings

- Buffer capacity and scan depth are different. The original SimX scans up to five delivered entries (four configured buffer slots plus the staged head). Both software modes share that capacity. The original standalone RTL has four entries. Call the initial software policy `legacy5`, rather than silently treating its cost as the four-entry module's cost.
- Native workloads frequently expose only one or two delivered entries. OpenCL has more deeper occupancy. Accepted adjacent bypasses are common, but rare deeper selections can still change subsequent execution substantially; do not predict cycle preservation from bypass-position percentages alone.
- Adjacent-only scanning is a low-cost alternative, not a universal performance replacement. It preserves the 4.06% best original controlled-probe reduction and improves single-core SGEMM2 from 18,656 to 18,318 cycles, but loses some four-core OpenCL benefits and regresses some workloads.
- Full-lookahead dependency caching preserves the window's selection contract. Comparisons are performed against the incoming instruction and cached in a triangular matrix. Both dependency-matrix rows and columns compact on removal; simultaneous refill uses the surviving older entries. Extra state is six bits for four entries and ten bits for five entries.
- Four-entry cached O4 area is 1,524.978 um² versus 1,643.348 for the initial module, with slack +0.5037 ns versus +0.4249 ns. Its own matched in-order implementation is 1,048.040 um²; the initial in-order implementation is 1,046.710 um². Keep these baselines explicit.
- For the five-entry extended cost model, direct full scanning costs 2,266.054 um² and fails the 2 ns constraint (slack -0.8408 ns). Cached full scanning costs 1,934.086 um² and passes (+0.4233 ns). Adjacent-only costs 1,433.208 um² (+0.2912 ns); its in-order baseline costs 1,301.006 um² (+0.8153 ns).
- Head-first cross-warp filtering and FP-boundary relaxation do not consistently improve the application suite. Leave them disabled by default. FP crossing leaves the younger class restricted to pure integer ALUs and still protects register hazards, memory order, control, macros, and masks; this is an experimental extension, not a claimed full GPU implementation.
- Folding boundary checks into the cached dependency bits was also tested. It is worse than the register-only cache on area in both capacities, so retain the register-only cache.

## All original applications

| workload | cores | baseline_cycles | legacy5_cycles | s2_cycles | fp2_cycles |
| --- | --- | --- | --- | --- | --- |
| memory_probe | 1 | 27539 | 27395 | 27395 | 27395 |
| multikernel | 1 | 44595 | 44510 | 44510 | 44510 |
| regression_sgemm | 1 | 18358 | 18358 | 18358 | 18350 |
| memory_probe | 4 | 14036 | 13933 | 13933 | 13933 |
| multikernel | 4 | 19779 | 19741 | 19741 | 19741 |
| regression_sgemm | 4 | 4899 | 4890 | 4891 | 4876 |
| opencl_sgemm | 1 | 209696 | 209904 | 209863 | 209689 |
| opencl_sgemm2 | 1 | 18656 | 18816 | 18318 | 18452 |
| opencl_sgemm3 | 1 | 26270 | 26130 | 25981 | 25981 |
| opencl_sgemm | 4 | 75594 | 72760 | 76136 | 79319 |
| opencl_sgemm2 | 4 | 13271 | 12593 | 13079 | 12796 |
| opencl_sgemm3 | 4 | 15772 | 15674 | 16259 | 16259 |

## How to interpret the measurements

All original baseline/legacy application cycles and all 21 controlled baseline/legacy configurations were reproduced. Every new performance row is repeated twice and requires output correctness and identical counters. The fixed DSE includes one/four cores, 4/8/32 warps, and SGEMM2 sizes 16/32; all points, including regressions, are retained. Any improvement from a changed configuration must be labeled as a configuration study, not attributed to a new scheduling method.

SimX cycles, standalone metadata-window area, and pre-layout timing are separate measurements. The cached RTL is checked against an independent queue/register-set model; it is not integrated into Vortex RTL and does not establish a 5% end-to-end SimX/RTL match. The extended five-entry model aligns entry-count accounting, not every detail of a real GPU staging/scoreboard interface. It excludes full instruction payload storage, scoreboard, cross-warp arbitration, FUs, and memory system. FP decode classification is outside the cost boundary. No whole-core area, power, energy, place-and-route, or physical clock measurement is claimed.

Do not divide a 5% GPU cycle reduction by a 57% local-module area increase and call it GPU efficiency. If a baseline core area A and W replicated windows were known, an explicitly conditional model could use overhead W*(A_O-A_I)/A. Neither A nor complete integration cost has been measured here, so no whole-core efficiency number is supplied.

Occupancy percentages use nonempty per-warp issue observations, not all GPU cycles. Blocked occupancy excludes lock/yield/sequence-start cases that never reach the scan. Candidate rejection counts are scan events, not a disjoint cycle breakdown. Unaccepted bypass offers include arbitration and downstream availability; they are not purely scheduler losses.

## Audit totals

- release_logs_verified: 660
- configuration_policy_rows: 330
- rtl_reference_cycles: 2444710
- detected_new_mutations: 22
- mutation_controls: 2
- initial_applications_reproduced: 12
- initial_controlled_configurations_reproduced: 21
- notes: Independent RTL model checks are not full SimX/RTL equivalence. Two deterministic repetitions are not a statistical performance study.

<!-- SECOND_REVIEW -->

## Second review completed

See [review_v2/RESULTS.md](review_v2/RESULTS.md) for direct/cached equivalence and formal proof, complete five-entry cost/depth sweeps, fixed-width More Warps comparisons, new applications, GTO checks, and regression traces. The original cross-warp DSE also changes issue/fetch width at 32 warps; use the corrected fixed-width figure for an isolated warp-count comparison. First-round results above are retained as history.
