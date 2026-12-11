# Post-presentation optimization

The December 5 implementation and results remain the initial design. New measurements must not replace them silently. No peer implementation or peer data is used.

## Questions and evidence

1. How much work is actually visible? Measure delivered queue occupancy, blocked-head occupancy, accepted bypass position, boundary stops, candidate class rejection, scoreboard rejection, queued hazards, FU rejection, and arbitration losses. Existing `blocked_no_candidate` combines several distinct causes.
2. How much lookahead is useful? Keep storage and GTO fixed and sweep the number of examined positions. Inspect actual application and controlled workloads, including regressions.
3. Does cross-warp arbitration consume bypass opportunities usefully? Compare unchanged GTO against a head-first request filter, with matched in-order controls. Do not call a scheduler change an OoO benefit.
4. What causes RTL cost? Measure storage and combinational mapped cells; sweep scan depth with identical four-entry storage, interfaces, library, and timing constraints. Explore shared or cached checks only if the shallow-window results leave a worthwhile gap.
5. Does workload choice hide opportunities? Retain the complete existing application suite. Add controlled dependency/placement cases and larger application sizes only as labeled extensions; never replace unfavorable original points.

## Important capacity correction

The pinned SimX allocates `VX_CFG_IBUF_SIZE + 1` delivered slots: four configured buffer slots plus the staged head. The initial patch scans `available()` without an explicit four-position cap. It can therefore inspect up to five delivered positions. Both initial in-order and OoO modes have the same storage. The standalone RTL really stores four entries; its area is not the area of the complete SimX issue structure. Instrument the extra position before deciding how much it matters, and correct the final report's description.

## Candidate methods and decision criteria

| Method | Expected benefit | Cost / difficulty | Main risk |
|---|---|---|---|
| Bounded scan with unchanged storage | Remove rarely useful compare/select hardware | Low; software limit and RTL elaboration parameter | Miss useful deeper candidates; measure all losses |
| Head-first cross-warp filter | Prefer older work to optional bypass work | Low software complexity; hardware arbitration cost remains outside window | Reduced latency hiding or starvation; require ablation |
| Cached pair dependencies | Move repeated register comparisons off the selection path | Additional state and nontrivial compaction | Update correctness and area may worsen |
| Noncompacting queue | Reduce payload shifting | Age/order tracking and free-slot management | More complex selection and update logic |
| Broader safe instruction classes | Expose independent arithmetic across more older operations | Requires a new semantic contract and directed tests | Control, exceptions, FCSR, and memory-order mistakes |
| Larger storage | More supplied independent work | Storage/frontend cost; matched baseline also enlarged | Attribute added buffering to OoO incorrectly |

Choose from measurements, not this table's expectations. Preserve unsuccessful candidates when they explain a trade-off.

## Implementation order

1. Snapshot original PDFs, patch, RTL, source/build identity, and existing result hashes. Work in a separate Linux copy, not the validated checkout.
2. Add opt-in diagnostics and explicit scan depth; reproduce original cycles with legacy defaults before evaluating new policies.
3. Sweep depths and scheduling on existing applications and controlled cases; summarize occupancy and opportunity losses with correct denominators.
4. Implement the most promising cost reduction; check against an independent model across all supported depths and run mutation tests.
5. Synthesize and time every compared variant under the original constraints. Preserve netlists, logs, hashes, and cell counts. Do not translate module area into whole-core overhead without a supported denominator.
6. Repeat selected performance runs, retain all outcomes, and compute Pareto comparisons. SimX cycles and standalone timing remain separate metrics.
7. Prepare a factual results handoff with the initial design, measured bottleneck, alternatives, chosen architecture, validation, ablations, and limits. The user will have GPT write the report; do not modify the submitted report PDF.

The user clarified that this work should focus on implementation and performance/cost improvements; report writing is excluded. No deadline or page limit has been supplied.
