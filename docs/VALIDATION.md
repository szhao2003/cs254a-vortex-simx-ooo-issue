# Validation and scope

## Post-presentation extension

The December 10 [research study](../experiments/post_presentation/README.md) retains the initial results below and adds bounded scanning, cached-dependency RTL, performance ablations, reference campaigns, and a capacity correction. The initial SimX scans up to four configured buffer slots plus a staged head; the original RTL stores four entries. The extension evaluates both four- and five-entry standalone models without claiming whole-GPU integration. See the study's `RESULTS.md` and `results/AUDIT.json` for current measurements; the historical audit table below is not the optimized hardware table.

## Checked entry points

On December 5, 2026, the commands in README Steps 3 and 5 were rerun from this repository using the configured Ubuntu 22.04 WSL environment. This was not a fresh operating-system or toolchain installation.

| Check | Result |
|---|---|
| Patch application to clean Vortex `da55a516` | `git apply --check` passed |
| Stock / patched in-order / O4 probe | 168 instructions; 622 / 622 / 619 cycles |
| Rejected younger issue | Rejected at cycle 478; issued once at 479; operands at 481 |
| Register hazards | Passed; 220 instructions, 736 cycles |
| Lane masks and store boundaries | Passed; 940 instructions, 2,959 cycles; 32 mask-preserving bypasses and 32 store-order checks |
| Standalone RTL testbench | Dependency, ordering, masks, backpressure, and refill checks passed |
| Yosys mapped area | In-order 1,045.114; O4 1,623.132 square micrometers |
| OpenSTA setup slack, 2 ns clock | In-order +0.7005 ns; O4 -0.4935 ns |
| Shell entry points | `bash -n` passed |

The performance CSVs record earlier experiment runs; the full application suite was not rerun during this entry-point audit. The controlled matrix repeats each configuration twice. The OpenCL application table is not a statistical performance study.

## What the comparisons mean

- In the quick correctness check, GTO is disabled. B0 and B1 must reproduce the same stock issue trace.
- In the GTO performance matrix, B1 and O4 both use the optional RTL-style GTO arbiter. B0 uses upstream arbitration. Compare B1 with O4 to isolate the window.
- GTO follows Vortex RTL's grant-history rule. It is not an independent implementation of launch-age scheduling.
- The in-order and O4 RTL variants both have four entries. Their area ratio is a module-level comparison at matching capacity.
- OpenCL SGEMM programs are paper-listed workloads. The paper artifact's exact launch arguments and full benchmark suite have not been reproduced.

## Remaining limits

After the entry-point audit above, the standalone RTL gained an independent list-based reference checker and a queue-control timing optimization. Both original and optimized RTL passed 203,630 checked cycles. All nine injected faults were detected through functional mismatches. Current in-order/O4 areas are 1,046.710/1,643.348 square micrometers, with +1.0102/+0.4249 ns setup slack at 2 ns. See [RTL validation and timing](RTL_VALIDATION.md) for before/after evidence and reproduction commands. The earlier measurements in the audit table are retained as history.

The restricted SimX design and standalone RTL prototype are separate implementations. There is no integrated Vortex RTL implementation or end-to-end SimX/RTL cycle comparison within 5%. The randomized comparison validates the module contract against a Python reference; it is not exhaustive or an equivalence proof against SimX.

The RTL stores register identifiers, a four-bit lane mask, and an instruction class. Readiness comes from external inputs. Full instruction storage, scoreboard implementation, functional-unit handshakes, and cross-warp arbitration are outside the measured boundary. There is no measured whole-GPU area or equal-area GPU configuration comparison.

Timing uses Nangate45 typical cells, a 2 ns clock, 0.1 ns input/output delays, and 5 fF output loads, without extracted wire parasitics. Both optimized variants pass the 2 ns constraint. The reported minimum periods are estimates for this isolated module, not integrated GPU operating frequencies. Cycle savings cannot be converted to elapsed-time savings without accounting for clock frequency.

Power, energy, place and route, and SDF timing simulation have not been measured. Results from other teams or libraries are not part of this project's data.

The project slides identify a four-entry SimX design as the default scope and RTL as a stretch goal. Their methodology also mentions equal-area comparisons and SimX/RTL agreement. Those broader methodology items remain unverified and should not be described as completed.

December 10, third-round local snapshot: `experiments/post_presentation/performance_v3/` contains repeated supply/FCSR/OoO ablations, targeted integration checks, and a separate FCSR controller RTL cost study. Its full patch applies to pristine pinned source files and reconstructs the exported sources. This is not a new whole-GPU implementation or a clean OS/toolchain installation test. The earlier formal proof does not cover the new load/FP candidates, frontend, or concurrent flag tracking; see that directory's scope and audit before citing results.
