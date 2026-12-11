# Third-round findings: supply, FCSR concurrency, and the remaining OoO limit

The main new performance result is removal of false serialization between ordinary FP flag writers after instruction supply improves. This is a useful architectural result, but it does **not** establish a 20–40% benefit from restricted OoO itself. The earlier area-efficient window work remains valid within its original contract.

## Repeated results and attribution

Every row below uses the same compiled kernel and retired instruction count within its group. One core, four lanes, explicit issue/fetch width one, GTO enabled, ordinary data-link latency zero, and four configured buffer slots plus a staged head. Each final point was run twice with identical counters. All serial controls track FCSR readers correctly.

| Upstream kernel/test | Configured warps | Original serial cycles | Faster frontend, serial flags | Faster frontend, shared flags, in-order | Faster frontend, shared flags, expanded OoO |
|---|---:|---:|---:|---:|---:|
| MixFU `-n8 -i16` | 1 | 87,648 | 63,659 | 34,943 | 34,412 |
| MixFU `-n16 -i64` | 1 | 1,200,480 | 895,883 | 464,543 | 459,356 |
| MixFU `-n8 -i16` | 4 | 22,390 | 19,198 | 17,447 | 17,365 |
| MixFU `-n16 -i64` | 4 | 301,102 | 262,918 | 240,605 | 240,119 |
| MixFU `-n8 -i16` | 8 | 17,566 | 17,261 | 17,148 | 17,120 |
| Conv3 `-n16` | 1 | 50,896 | 29,944 | 29,944 | 28,123 |

MixFU is an existing mixed-FU throughput test with a CPU reference, not a full application. It contains multiple FP/integer chains. Conv3 is an existing native convolution kernel. Neither source was edited for this table.

For the larger one-warp MixFU case:

- Frontend alone reduces cycles by 25.37%.
- Shared flag writers reduce cycles by **48.15% relative to the same faster-frontend in-order machine**.
- Expanded OoO adds **1.12% relative to the equally optimized in-order machine**.
- The combined 61.74% reduction is relative to original serial issue. It must not be called a 61.74% OoO gain, nor be generalized to applications.

For Conv3, the combined reduction is 44.74%, with **6.08% attributable to expanded OoO** against the same frontend. Flag overlap contributes zero. At eight warps, the small Conv3 case slightly regresses with OoO; that row remains in [ablation_summary.csv](results/ablation_summary.csv).

Increasing configured warps strongly reduces the need for this per-warp concurrency: the flag-only gain with the faster frontend is 45.11% / 9.12% / 0.65% for the small MixFU test at one/four/eight warps. These are controlled low-TLP configurations, not measurements of register-pressure-limited occupancy on a physical GPU. More warps remain much faster in absolute cycles than a single optimized warp.

## What the analysis found

**Supply and execution constraints interact.** A per-slice cached instruction line and earlier sequential handoff increase delivered instruction supply without widening issue/fetch bandwidth. On the original slower frontend, shared flags alone improve the larger MixFU test by only 0.23%. After frontend improvement, the same flag optimization saves 48.15%. This interaction is why reporting only the largest combined number would be misleading.

**FCSR creates a false dependency for independent ordinary FP operations.** The original scoreboard marks FFLAGS busy until writeback readiness. Most ordinary FP operations write exception flags even when their register results are unrelated. The existing FPU functional path updates flags by sticky OR, so these ordinary writes can commute. The selected method tracks readers/writers, permits only ordinary FP FFLAGS writers to overlap, blocks explicit CSR observers/clears and FRM changes, and enforces a count limit of 16. The larger MixFU run records peak flag-writer concurrency of six versus one in the serialized control. Shared-flag rows report zero FCSR-blocked readiness checks for these selected kernels; the counter counts checks, not unique stall cycles.

**The register-only OoO window is still not the dominant lever.** Supplying more instructions and admitting ordinary loads/FP candidates exposes more bypasses, but more bypasses do not reliably reduce elapsed cycles. Increasing buffer slots from eight to sixteen gives little or no benefit in the screened applications. True dependencies, control boundaries, FU arbitration, and memory ordering remain. We have not established one unique critical-path explanation for every regression.

## Candidate methods retained, including failures

| Method | Observed outcome | Decision |
|---|---|---|
| Instruction-line reuse | Large supply-related reductions on several kernels; also helps in-order | Keep as an explicit, separately ablated prototype |
| Early sequential handoff | Additional supply benefit; controls retain normal stall path | Keep with RV32/no-C/no-VM scope |
| Ordinary load candidates | Modest application gains, some regressions | Retain opt-in; preserve LSU issue order |
| Genuine ordinary FP candidates | Modest gains on Conv3/SGEMM; not the old integer-only FP-boundary relaxation | Retain opt-in, distinguish both mechanisms |
| Concurrent ordinary FFLAGS writers | Large low-warp MixFU gain only after supply improves | Main new performance-oriented method |
| Larger buffers / scan to 9 or 17 | Little improvement beyond smaller configurations | Do not select larger storage solely for a headline gain |
| Crossing ordinary stores with ALU work | No stable large benefit in initial screen | Archive opt-in experiment; not used in selected runs |
| Load-head priority | No stable large benefit | Archive; not used in selected runs |
| Useful-output integer hash/memory probes | Compiler-scheduled version has small gains; controlled assembly somewhat larger | Preserve both; do not present as real applications |

The focus sweep changes `VX_CFG_L1_LINK_LATENCY` to 0/8/24. This is the core-to-D-cache link delay in both request and response directions, **not DRAM latency**. The largest screened Conv3 marginal OoO reduction was about 9.03% at link delay 24, eight buffer slots. That point was a single-run screen, unlike the final repeated default-link table. The 20–40% marginal OoO target was not reached.

Softmax, Jacobi, Pathfinder, SGEMM, Dotproduct and mstress results, all negative results, and earlier zero-benefit controls are retained in the screen CSVs/logs. They are exploratory data from the evolving source. Final repeated comparisons are in `results/selected`, not a claim that every screen shares the final implementation.

## A correctness issue discovered during exploration

The directed test reads a dynamic-rounding FP result and immediately changes FRM. Writer-only FCSR protection does not account for an older in-flight FRM reader. It can let the later FRM write change the rounding mode too soon. The error is reproduced with head-only issue and the original frontend, as well as the faster frontend, for both GTO settings. `writer_only_diagnosis/checks.json` retains all four failures; error delta 4 identifies the rounding assertion. This is evidence about the preserved writer-only path in this project, not a claim that an untouched upstream checkout was separately built and tested.

Reader tracking fixes the conflict. The final control uses the same bounded tracking but allows only one flag writer; the optimized method additionally permits commutative writers. Thus the performance comparison does not use the known failing protection policy as its final control.

All 24 final integration cases pass: serial/shared policy, head-only/OoO, GTO off/on, four-thread and 32-thread configurations with four SIMD/FPU lanes. The latter exercises split packets; divergent branches exercise masks. Checks cover NV/DZ/OF/NX accumulation, exact results, FFLAGS observation/clear, dynamic rounding, FRM observation, and FCSR save/restore. There are 4,096 checked outputs. Eight further frontend regressions pass: module reload, multikernel, divergence, and fence, with/without OoO. These are targeted integration checks, not a new whole-GPU formal proof.

## Scoped hardware cost

The new synthesizable module implements the FCSR reservation/readiness controller. Both compared versions include reader tracking and the same count bound. Release inputs arrive at the registered-readiness boundary; commit/packet transport and the two-cycle readiness delay are outside this module.

| Warps represented | Serialized flag controller area (µm²) | Shared flag controller area (µm²) | Increment | Serial / shared setup slack (ns) |
|---:|---:|---:|---:|---:|
| 1 | 144.172 | 206.948 | 62.776 | +1.2871 / +1.2837 |
| 4 | 580.944 | 836.304 | 255.360 | +0.9146 / +0.8988 |

These are Nangate45 typical, 2 ns clock, 0.1 ns I/O delay, 5 fF output load, no wire parasitics, using the same synthesis/timing tools as the earlier studies. The shared design adds five flops per warp in this controller model. An independent outstanding-token reference checks 111,895 readiness/transition points across four parameter settings, including reader/writer saturation at 16, rejected offers, simultaneous issue/release, resets and multiple warps. Original build-path and constraint-setup mistakes were corrected before accepting results.

This supports the plausibility of a modest local controller increment, **not complete performance/area closure**. The instruction-line copy, early-PC control, expanded load/FP window checks, metadata transport, and whole core have not been synthesized together. The older cached integer-window area cannot simply be assigned to this expanded design. No combined Pareto frontier or whole-GPU area efficiency is claimed. Power, physical timing, and full-GPU RTL remain unmeasured.

## Evidence and next decision

[AUDIT.json](results/AUDIT.json) checks 641 original performance logs, including 192 final runs/96 repeat pairs, matched binaries/instruction counts, integration completion, and snapshot hashes. A separate quick-entrypoint run reproduces 32 matching rows. The complete new patch applies cleanly to pristine pinned source files and reproduces the exported changed sources byte for byte. The old patches, two review packages, reports and slides remain preserved.

The evidence supports a new story about **supply-aware removal of false FP serialization**, with bounded hardware state and measured local cost. It does not support claiming that restricted OoO alone now yields 20–40%, or that the professor's whole performance/area concern is fully resolved. An independent review should decide whether this new, carefully separated contribution is sufficient, or whether a larger integrated implementation is worth the remaining effort. No formal final report has been generated.
