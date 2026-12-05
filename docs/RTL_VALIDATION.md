# Standalone RTL validation and timing

## Module contract

The module stores four entries, each containing three six-bit source register IDs, a six-bit destination ID, a four-bit lane mask, and a two-bit ordering class. ID zero means no dependency; the bank bit is part of the ID. ALU is class 0, load is 1, and classes 2 and 3 are ordering boundaries. Upstream logic must encode metadata consistently with this contract.

External readiness represents scoreboard and functional-unit availability for each current queue position. In-order selects a ready head. O4 selects the oldest eligible entry; only an ALU can bypass older entries, which must all be ALUs or loads. Queued RAW, WAR, and WAW conflicts block bypass. Selection is consumed only when `accept` is high. On simultaneous acceptance and insertion, the selected entry is removed, younger entries retain their order, and the new entry is appended. Reset clears occupancy and wins over both operations. Invalid output metadata is unspecified. A candidate can change while stalled if external readiness changes; the queue itself must retain its contents until acceptance.

## Independent cycle checks

`tests/rtl/window_reference.py` models entries as Python tuples in a list. It uses register-set intersections and list deletion/append, rather than copying the RTL's bitwise hazard comparisons or queue-update equations. It generates expected selection, metadata, ready/valid, current occupancy, and next occupancy for each cycle. The C++ harness drives the compiled RTL and compares these expectations before and after the clock edge.

Each mode runs seeds 11, 29, 47, 83, and 101. Each seed includes 363 directed/drain cycles and 20,000 randomized cycles. The original and optimized RTL each passed all ten runs: 203,630 cycles per RTL version. Directed cases cover RAW and WAR in all three source positions, WAW, zero IDs, register banks, both boundary classes, every mask and instruction class, oldest-ready priority, each O4 selection index, rejected insertion, held candidates, full refill, compaction, and reset while nonempty. Coverage counters are written alongside the vectors; generation fails if required coverage is absent.

The checker was also tested against nine deliberately faulty variants: missing RAW, WAR, WAW, or boundary protection; lost masks; removal without acceptance; broken compaction; youngest-first priority; and treating ID zero as a dependency. All nine produced a functional mismatch. Build failures are rejected as evidence. These variants are generated only in the chosen output directory and do not replace the checked-in RTL.

- [Reference results](../results/rtl_reference_checks.csv)
- [Fault detection results, including failing cycles and signals](../results/rtl_mutation_checks.csv)

This checks the standalone scheduling contract. It does not execute GPU instructions or validate the full SimX implementation against RTL.

## Timing change

The original queue update encoded the winning candidate into `selected_index`, compared each queue position against that index, and used occupancy subtraction to find the insertion slot. This put dependency selection, priority encoding/decoding, and queue write control on one feedback path.

The revised queue uses a prefix OR of eligible entries to decide whether each position shifts. Because the oldest eligible candidate wins, a position shifts exactly when an eligible candidate exists at or before it and the issue is accepted. Separate small occupancy comparisons choose the insertion slot for pop and no-pop cases. Ports, storage, scheduling rules, and cycle behavior are unchanged.

Both versions were synthesized and timed with the same Yosys 0.57+157, OpenSTA 2.0.17, Nangate45 typical Liberty file, and constraints: 2 ns clock, 0.1 ns input/output delays, 5 fF output load, no extracted wire parasitics. Verilator 5.028 ran the directed and reference tests. The cost measurements were repeated after the change and reproduced the same area/slack values.

| RTL version | Mode | Cell area (square micrometers) | Setup slack at 2 ns |
|---|---|---:|---:|
| Original | In-order, four entries | 1,045.114 | +0.7005 ns |
| Original | O4 | 1,623.132 | -0.4935 ns |
| Optimized | In-order, four entries | 1,046.710 | +1.0102 ns |
| Optimized | O4 | 1,643.348 | +0.4249 ns |

The optimized O4 uses 1.25% more area than original O4. Its area is 57.0% above the optimized in-order window. Both optimized modes meet the 2 ns constraint under these assumptions.

In the original worst O4 path, `entries[0][21]` feeds logic ending at `entries[2][0]`, with a 2.4473 ns arrival time. Two late control nets have fanouts of 31 and 30, with cell delays of 0.9430 and 0.6894 ns. The optimized worst path starts at `occupancy[1]` and ends at `entries[0][0]`, with a 1.5311 ns arrival time. The critical path has moved to occupancy and write control; significant fanout remains. This is a measured improvement for this mapping flow, not evidence that physical timing is closed in a GPU.

- [Original costs](../results/rtl_window_cost_before.csv) and [current costs](../results/rtl_window_cost.csv)
- [Original O4 path report](../results/rtl_timing/before-1.rpt) and [optimized O4 path report](../results/rtl_timing/optimized-1.rpt)
- [Original source/library hashes](../results/rtl_timing/before-provenance.json) and [optimized hashes](../results/rtl_timing/optimized-provenance.json)

The cost runner writes `cost.csv`, `provenance.json`, mapped netlists, synthesis logs, setup reports, detailed top-five paths, and a register-to-register path report in the output directory. The CSV's frequency column is derived from constrained slack; it is not a measured GPU clock. The in-order optimized worst overall path starts at an input port, so compare the explicitly constrained paths rather than treating all periods as intrinsic register-to-register delays.

The published provenance was checked against the exact original tagged Git source and current Git source, with LF line endings. Both were measured again and reproduced the table. The runner records the actual byte hash and an LF-normalized hash so Windows line-ending conversion does not obscure which source was used. SystemVerilog files are checked out with LF through `.gitattributes`.

## Reproduce

Follow the root README for tools, then run from the repository root:

```bash
bash scripts/run_rtl_reference.sh ./rtl-reference-output
python3 tests/rtl/check_mutations.py ./rtl-mutation-output
bash scripts/run_rtl_window.sh ./rtl-output /absolute/path/to/NangateOpenCellLibrary_typical.lib
```

To repeat the original measurements without replacing the current source:

```bash
git show evaluation-audit-2026-12-05:src/rtl/issue_window.sv > /tmp/cs254a-original-window.sv
bash scripts/run_rtl_reference.sh ./rtl-before-reference /tmp/cs254a-original-window.sv
bash scripts/run_rtl_window.sh ./rtl-before-cost /absolute/path/to/NangateOpenCellLibrary_typical.lib /tmp/cs254a-original-window.sv
```

`VERILATOR`, `YOSYS`, and `STA` select tool executables. `RTL_SEEDS` and `RTL_CYCLES` can extend reference runs. Defaults reproduce the recorded campaign. Keep before/after output directories separate.

## Limits

The measured boundary excludes the full instruction payload, scoreboard logic, warp arbitration, execution units, and memory system. There is no integrated GPU RTL, end-to-end SimX/RTL 5% cycle comparison, whole-GPU equal-area comparison, power/energy measurement, physical implementation, or SDF timing simulation. Positive setup slack here does not establish whole-GPU frequency or convert the SimX cycle improvements into measured elapsed-time savings.
