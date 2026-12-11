# Second technical review: evidence completion

Preserve all initial and first-review results. This round does not write the final report or change the historical PDFs.

## Reuse before rerunning

- Software applications already cover head-only and depths 2, 3, 4, 5 at fixed four buffer slots plus staging head. The controlled matrix covers the same depths. Depth 1 is head-only; add an explicit depth-1 ablation only to verify this identity.
- Five-entry direct RTL has depths 1, 2, 5; add only 3 and 4. Five-entry cached RTL has full depth 5; add 1 through 4 to evaluate cached/bounded combinations. Existing four-entry measurements remain separate.
- Existing SGEMM2 DSE covers sizes 16/32, cores 1/4, warps 4/8/32 for head-only, adjacent, full, and FP crossing. Add depths 3/4; reuse earlier baseline/depth-2/depth-5 rows. Compare more warps versus deeper scanning within each fixed workload/core/input group.

## Priority work

1. Same-input direct/cached cycle comparison at capacities 4/5 and every supported depth, including valid queue contents and the triangular cached-dependency invariant. Attempt induction with Yosys SAT; clearly separate proof, bounded checks, simulation, and full-GPU equivalence.
2. Complete five-entry RTL cost DSE with unchanged library, constraints, interfaces, and synthesis flow. Include the initial encode/compare queue update at five entries as a separate historical-style implementation, not the initial four-entry result.
3. Complete software depth/warp DSE and add a fixed suite of existing upstream applications after checking their semantics and legal launch sizes. Select meaningful dependency structures before measuring results.
4. Run GTO-enabled directed probes across depths, including deep-index bypass, exactly-once issue/commit, rejected-transfer retry, RAW/WAR/WAW, masks and ordering. Match UUID/PC identities before interpreting trace comparisons.
5. Collect representative four-core regression traces. Align issue/commit/loads by per-warp dynamic identity, inspect arbitration/FU/memory observations, and distinguish observations from unresolved causal explanations.
6. Build per-configuration Pareto plots of standalone area versus SimX cycles, marking timing failures and metadata-model boundaries. Do not call these GPU performance/area or equal-area measurements. Assess a broader-cost model only with explicit measured or sourced scope.
7. Update evidence, results, reproduction entry points, work log and a versioned review package. Preserve the first package byte-for-byte.
