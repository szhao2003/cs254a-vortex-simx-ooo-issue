# Performance-oriented exploration

Preserve both earlier rounds and their packages. Use a separate Linux checkout, `vortex_perf_20261210`. Do not write the final report. Screen performance first; only promising methods receive additional validation and cost analysis.

## Hypotheses to test, not conclusions

1. Per-warp fetch-to-decode round trips limit supplied candidates. A single cached instruction line per frontend slice may reduce repeated same-line fetch latency. It must use the normal decode/stall/PC rules, finite bandwidth and valid buffer capacity. Both in-order and OoO receive the same frontend optimization.
2. Five delivered positions may be too few after supply improves. Compare larger buffers with a head-only baseline of the same capacity. Keep issue/fetch width, lane/FU resources and workload fixed explicitly.
3. Pure younger integer ALUs may cross an older ordinary store safely when typed RAW/WAR/WAW checks protect all operands. Memory instructions themselves stay in order. Atomics, fences, branches, macros and control effects remain boundaries. Treat this as a separate experimental policy, not the old store-boundary contract.
4. Load-head priority may advance long-latency work. If attempted, apply it to both in-order and OoO and separate scheduler-only effects.

## Screening plan

- Begin with low-warp controlled probes whose independent work is explicitly identified, then existing integer/memory applications such as mstress and ordinary application baselines. Label synthetic opportunity tests separately from applications.
- Use fixed issue/fetch width one initially. Hold buffer capacity, workload, memory settings and FU resources equal within each in-order/OoO pair.
- Frontend ablation: original in-order, original OoO, line-buffer in-order, line-buffer OoO. Report OoO's marginal reduction against line-buffer in-order separately from total improvement against the original machine.
- Preserve zero/negative results and setup failures. Repeat promising results before selecting methods. Do not tune the baseline into an unfairly weak implementation or label a scenario improvement a universal result.
- Initial scope for the line-buffer prototype is RV32 without compressed instructions or virtual memory; refill only from actual I-cache responses. Invalidate on reset and explicit I-cache flush. No prediction, speculative decode, multi-instruction issue, or zero-latency decode is assumed.
- A 20–40% cycle-reduction target is exploratory. Distinguish actual achieved gains, front-end-only gains, OoO marginal gains, and unresolved causes.
