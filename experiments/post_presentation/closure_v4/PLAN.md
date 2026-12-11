# Final technical closure

Preserve v1/v2/v3. No kernel search, broad parameter sweep, report writing or GitHub push.

1. Audit frontend stage/channel semantics and FCSR packet completion. Enforce one decode transfer per slice per cycle; retain a legacy diagnostic mode. Add registered-feedback conservative mode. Count FCSR packets by instruction rather than EOP.
2. Measure a small, explicit frontend/issue/FCSR ablation set on unchanged upstream MixFU and Conv3, with repeats and matched resources. Repeat the prior delayed-link Conv3 point if feasible.
3. Build and verify a standalone per-slice frontend RTL model with actual 64-byte line storage, tag/valid, word selection, response priority, finite decode queue, PC handoff and backpressure. Measure with the previous Nangate45/2 ns constraints. Include the registered-feedback variant.
4. If tractable, extend a matched standalone window contract for ordinary FP/load candidates and special-register/memory dependencies; keep its area boundary separate from whole GPU.
5. Recheck logs/source reconstruction, record limits and performance sensitivity, update the work log, then produce v4 package with a new review prompt.
