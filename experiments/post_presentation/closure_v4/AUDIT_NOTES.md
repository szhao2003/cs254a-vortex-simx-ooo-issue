# Frontend and FCSR implementation audit

## Frontend transfer bandwidth

`Core::tick()` processes commit → issue → decode → fetch → schedule. Each fetch/decode latch is a two-entry `TFifo` with one-cycle delivery delay. `TFifo::try_push` delegates to `SimChannel::try_send`, which checks occupancy, not a per-cycle port budget. Therefore the v3 response block followed by its line-hit block could both enqueue into a slice's decode FIFO in one tick.

This was observed, not merely inferred. In the four-warp MixFU port diagnostic, legacy mode accepted two transfers in 229 cycles; Conv3 did so in 119. All these events reused a just-filled line. The strict version records max one transfer and zero fill-forward transfers. The diagnostic head-only cycles change 17,447 → 17,537 and 9,710 → 9,771 respectively. Main one-warp results do not change from this restriction because there was no second ready warp request to exploit it.

The v4 default enforces **one accepted response-or-hit per slice per cycle**, so total acceptance is bounded by configured fetch width. A response gets priority if it can be accepted; a blocked response does not prevent an unrelated ready local hit. An ordinary miss request may use the independent request channel in the same cycle as a response, which does not create a second decode transfer. Selection/issue width remains one in all measured configurations.

An accepted response fills one 64-byte copy for its frontend slice, not one per warp. Strict mode cannot transfer another word from that fill in the same cycle. A fill's tag may suppress a redundant miss; its data is consumed only on a later cycle. Hardware can implement this with one fill write path, one word read mux, response-priority output arbitration and a two-entry decode queue. The provided RTL includes these paths and the two-entry fetch staging queue. It has no dual decode write port.

## PC handoff and feedback timing

V3 `resume_sequential` clears both current and next stall masks. Because fetch runs before schedule, scheduler selection in the same tick sees both the new PC and newly available warp. A matching hardware implementation needs an acceptance-to-ready bypass and PC-forwarding path into warp arbitration and fetch staging. It is an explicit combinational timing assumption, not a registered feedback loop.

The v4 conservative option uses ordinary `resume`, changing only the next mask. The warp can be selected one cycle later. PC advances exactly once on successful acceptance; the trace records that advancement so decode does not repeat it. A blocked transfer does not advance PC or resume a warp. Both strict fast and conservative options are measured on the same final source.

The early classifier admits the same restricted RV32 sequential opcodes as v3. Branches, jumps, CSR, fences, custom control, macro operations and issue-yield/lock transitions use normal decode/commit handling. Decode aborts if an early-marked word disagrees with these control properties. No branch prediction, speculative control crossing, compressed instruction, or VM support is claimed. Queue/warp locks, typed dependencies and issue admission are unchanged.

Reset and explicit cache-flush callbacks invalidate the per-slice copy. Decode processes `fence.i` before fetch; a legitimate subsequent response may refill the copy. The RTL mirrors invalidate-before-fill ordering and never serves an old hit while invalidate is asserted. Module reload, multikernel, divergence, fence and additional raw/load-store ordering regressions pass with conservative feedback and expanded issue. This is not a proof of unrestricted self-modifying code or VM coherency.

## FCSR packet completion

The source provides a useful current-FPU invariant: Dispatcher sends an instruction's active lane packets to one block in increasing packet order; all its packets use the same arithmetic class and fixed class latency. `FpuUnit::execute` reads FRM and updates flags before placing a result into that class's FIFO. `respond` removes only that FIFO's head, through an ordered response channel. Other classes may interleave, but cannot reverse the packet order within this instruction. Under the measured one-block configuration, EOP completion therefore follows the instruction's earlier functional FRM/flag updates. This explains why v3's FP tests passed. It is not a generic invariant for every LSU/TCU/future packet path.

V4 removes the reliance on EOP for FCSR release anyway. Issue allocates one functional `fcsr_id`, copied by the packet copy constructor. `PacketCompletion` learns the expected active packet count from `num_pkts` at commit, tracks distinct packet IDs, and releases the instruction's reservation only after all have committed. The existing two-cycle scoreboard readiness delay still follows. Duplicate reservation/packet, changed count or unreserved completion raises an error instead of silently releasing. Both read-only and write reservations use this path, including destinations with no GPR writeback.

The functional token is necessary: the original trace UUID is zero in release builds and must not be used for functional correctness. The initial failed UUID-based attempt and subsequent correction are preserved. No performance result from that attempt is accepted.

The targeted test invokes the **actual helper compiled into SimX**, with EOP packet 7 arriving first, remaining packets scrambled, another instruction interleaved, matching IDs in different warps, single-packet completion, reset/reuse, and invalid sequences. It checks exactly one release after all packets. Integration tests cover four-thread and 32-thread/four-lane execution, both GTO settings, both feedback timings, and explicit CSR observation/clear/rounding/save/restore. No full RTL/SimX equivalence proof is claimed.

## Sticky flags and the CSR's scope

**Vortex stores FCSR per warp, not privately per lane.** `CsrUnit::get_csr`/`set_csr` access `warp.fcsr`. The v3 fixture's introductory comment about each lane's own FCSR should not be read as an architecture claim. In v4's added mixed-lane test, alternating active lanes perform 1/0 and 0/0 in the same FP instruction; the shared flag value must contain both DZ and NV. All 12 mixed-lane cases pass, including split packets.

Functional FP execution ORs each active lane's flags into the current warp value; multiple updates in a simulator tick are sequential OR operations and cannot lose a bit. Explicit writes/clears are noncommutative and remain excluded while conflicting readers/writers are pending. FRM writes wait for dynamic-rounding readers. The measured hardware configuration has one FP block and one issue slot; arbitrary multi-block concurrent flag-write ports are not claimed. A real multi-block implementation must merge flags for the same warp rather than overwrite them.

## Hardware correspondence and limits

The new frontend RTL measures the line copy, 26-bit RV32 tag, valid state, word selection, fill/replacement, fetch/decode staging, predecode, PC+4 and either combinational or registered handoff. It excludes full warp-PC storage/arbitration, I-cache/MSHRs, full decode and branch machinery. The registered variant is the conservative recommendation; positive slack at the module boundary does not close the external fast scheduler bypass.

The expanded window has a matched 35-bit metadata format: 24 typed register-ID bits, four mask bits, three class bits and four FCSR read/write bits. It caches register, special-register and memory-order dependencies at insertion. All compared in-order/integer/expanded variants use that same payload/capacity. Five entries correspond to four configured slots plus staging; nine to eight plus staging. In-flight readiness/FU admission and cross-warp arbitration stay external. Old 30-bit-window numbers are retained separately and cannot be silently relabeled.

FCSR reservation-controller costs are remapped with the same new timing-aware synthesis settings. The controller expects completed-instruction release metadata; packet tracking and transport are outside that cost. Software's map/set bookkeeping is not a hardware implementation or a claim of free hardware tracking. Existing per-instruction completion tags may be reusable, but that reuse has not been integrated or costed. Conditional area budgets therefore leave an explicit unmeasured increment. No whole-core area, power, physical timing, or integrated GPU cost is claimed.
