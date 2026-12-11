"""Readable trace findings and small raw excerpts; retain full compressed logs."""
import csv
import gzip
import json
from pathlib import Path
import re
HERE=Path(__file__).resolve().parent;OUT=HERE/'results/application_traces'
summaries=json.loads((OUT/'summary.json').read_text())
rows=list(csv.DictReader((OUT/'first_sequence_divergence.csv').open()))
selectors={}
for row in rows:
    if row['core']!='cluster0-socket0-core0':continue
    for policy,column in (('legacy5','full_cycle'),(row['other'],'other_cycle')):
        selectors.setdefault((row['workload'],policy),[]).append((int(row[column]),row['core']))
with (OUT/'selected_trace_excerpts.txt').open('w',encoding='utf-8') as target:
 for item in json.loads((OUT/'manifest.json').read_text()):
    key=item['workload'],item['policy'];target.write(f'\n=== {key}: first sequence-divergence neighborhoods ===\n')
    with gzip.open(OUT/item['gzip_file'],'rt') as source:
      for line in source:
        cycle=re.match(r'^TRACE\s+(\d+):',line)
        if not cycle:continue
        if not any(core in line and abs(int(cycle[1])-time)<=4 for time,core in selectors.get(key,[])):continue
        if any(marker in line for marker in ('window arb:','pipeline issue:','scoreboard release:','mem-req:','mem-rsp:')):
            target.write(line)
table='| Workload / policy | Cycles | Bypasses | Issue→first LSU req | First req→last LSU rsp | Last rsp→release |\n|---|---:|---:|---:|---:|---:|\n'
for r in summaries:
    table+=f"| {r['workload']} / {r['policy']} | {r['cycles']} | {r['bypasses']} | {r['mean_issue_to_first_lsu_request']:.3f} | {r['mean_first_request_to_last_lsu_response']:.3f} | {r['mean_last_lsu_response_to_scoreboard_release']:.3f} |\n"
text='''# Representative regression trace findings

All six DEBUG=4 runs match the archived release cycle and instruction counts. Test-only head holding and injected rejection are disabled in these application runs. The original default-width configurations are retained: 32 warps, issue/fetch width two, four cores and four lanes. GTO is independently replayed per issue slot, with zero grant-history mismatches across all snapshots.

## Observations

'''+table+'''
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
'''
(HERE/'TRACE_FINDINGS.md').write_text(text,encoding='utf-8')
