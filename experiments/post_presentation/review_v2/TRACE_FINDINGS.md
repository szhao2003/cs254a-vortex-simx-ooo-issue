# Representative regression trace findings

All six DEBUG=4 runs match the archived release cycle and instruction counts. Test-only head holding and injected rejection are disabled in these application runs. The original default-width configurations are retained: 32 warps, issue/fetch width two, four cores and four lanes. GTO is independently replayed per issue slot, with zero grant-history mismatches across all snapshots.

## Observations

| Workload / policy | Cycles | Bypasses | Issue→first LSU req | First req→last LSU rsp | Last rsp→release |
|---|---:|---:|---:|---:|---:|
| sgemm3 / i4 | 15772 | 0 | 19.222 | 58.895 | 4.327 |
| sgemm3 / legacy5 | 15674 | 162 | 21.509 | 57.463 | 4.252 |
| sgemm3 / s2 | 16259 | 131 | 21.351 | 72.096 | 4.298 |
| sgemm2 / legacy5 | 12593 | 308 | 11.968 | 19.343 | 3.982 |
| sgemm2 / head_first5 | 13107 | 21 | 11.858 | 20.390 | 3.988 |
| sgemm2 / fp5 | 12676 | 564 | 11.933 | 19.065 | 4.046 |

Times are means over all loads with a scoreboard release and observed LSU request/response events. Every load in these traces has all timing components. Their sum equals issue-to-scoreboard-release time. These intervals include on-chip scheduling, local/global memory and packet effects; the middle column is not a measured DRAM latency. LSU request counts are not off-chip transactions.

### Adjacent-only regression: four-core SGEMM3

The baseline takes 15,772 cycles, full scan 15,674, and adjacent-only 16,259. All execute 37,888 unique instructions and issue 8,896 LSU request packets. Full scan accepts 162 bypasses at positions 1/2/3/4 (109/36/12/5); adjacent-only accepts 131 at position 1. A first per-core instruction-order divergence on core 0 occurs at cycle 2,365: full scan chooses warp 11's integer instruction at PC 0x8000031c from position 3; adjacent-only instead issues warp 9's head at PC 0x8000030c. The raw request masks, FU flags and issue events are in selected_trace_excerpts.txt.

Mean issue-to-first-request delay is similar (21.509 versus 21.351 cycles), while first-LSU-request to last-LSU-response rises from 57.463 to 72.096 cycles with adjacent-only. This localizes much of the observed average load-latency change downstream of LSU injection, rather than just in operand/dispatch waiting. The last load release is 15,625 versus 16,214. It does not prove that a particular cache miss, bank conflict, memory-controller decision or load is the unique critical-path cause of the 585-cycle difference. Independent cache/memory counter isolation or counterfactual replay would be needed for that stronger claim.

### Head-first and FP-boundary relaxation: four-core SGEMM2

Full scan takes 12,593 cycles with 308 bypasses. Head-first takes 13,107 with 21 bypasses. In full scan, 299 successful bypasses are selected while another warp offers a ready head; head-first permits none in that situation. This directly demonstrates the opportunities removed by the filter, although it does not turn their count into saved cycles. Mean LSU-request-to-response time increases from 19.343 to 20.390 cycles.

FP-boundary relaxation accepts 564 bypasses yet takes 12,676 cycles. Its mean request-to-response time is slightly lower (19.065), so the slowdown cannot be explained merely by a higher mean memory latency. Issue sequence, warp ownership and the overlap/tail timing change; the last load release moves from 12,546 to 12,629. More bypasses and a lower mean latency therefore do not establish a shorter program critical path. The mechanism still issues only eligible younger integer ALUs early; it is not floating-point OoO issue.

## Alignment and limits

The comparison tables match core, warp, CTA identifier, PC, lane mask and per-PC occurrence. These cases match all dynamic instruction identities, but that is not proof of global logical CTA identity under every scheduling change. Later CTA assignment can vary in other workloads. Instruction-count events are checked once per UUID; ordinary commit lines are packet beats and can legitimately repeat. Scoreboard-release events occur when all writeback packets have committed. Absolute trace timestamps and active-cycle performance counters are different conventions; use the recorded PERF cycles for speedup.

The full compressed traces, their uncompressed SHA-256 hashes, per-instruction CSVs, first sequence divergences and matched load issue/request/release deltas are retained. These observations explain concrete mechanism changes and rule out some simple explanations, but do not claim an isolated causal model of the whole GPU.
