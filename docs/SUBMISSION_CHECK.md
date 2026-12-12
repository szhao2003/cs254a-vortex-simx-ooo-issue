# Submission cleanup verification

The recorded evaluation was published as `8e98ae7`. This subsequent cleanup improves the public entry points and removes obsolete publication wording; it does not change the final Vortex patch, RTL designs, raw measurements or recorded validation data. Use the final `final-evaluation` HEAD as the artifact revision in the report.

## Repository content

- The remote tree at `8e98ae7` did **not** contain `experiments/post_presentation/closure_v4/REVIEW_REQUEST.txt`; it had been ignored before publication. The remaining local copy has also been moved outside the artifact repository. It is not part of the submitted tree.
- Tracked files were checked for internal conversation, task-prompt and generated-authorship text. No internal review request or dialogue is part of the formal artifact. Technical research plans, fault-injection evidence and original source/license attribution are retained.
- Outdated "not pushed" wording was corrected. The report is submitted separately; the repository is the code/data artifact.
- Original absolute paths in raw logs, source snapshots and older phase instructions are retained as provenance. They are not required paths for the new public commands. The root README distinguishes the final reproduction guide from the historical baseline tutorial.
- No architecture source, Vortex patch, RTL model, recorded CSV/JSON/log/netlist/report, or necessary disclosure/attribution was removed or rewritten during cleanup.

## Actual fresh-directory checks

The checks below were executed using the proposed cleanup entry points, not inferred from the existence of old result files:

| Check | Result |
|---|---|
| Public upstream checkout at `da55a516a48b49013724f697d3c12a48932b449f` and recursive submodules | Passed |
| Complete final patch check/application in the fresh source tree | Passed |
| Fresh configure, SoftFloat, Ramulator, kernel and runtime build | Passed |
| Native MixFU original / registered-in-order / registered-expanded | Output checks passed; cycles `1200480 / 506294 / 509820` |
| Native Conv3 original / registered-in-order / registered-expanded | Output checks passed; cycles `50896 / 30467 / 28553` |
| Portable mixed-lane verification wrapper using checked-in fixtures | Twelve cases / 2,304 outputs passed in the fresh source tree |
| Twelve frontend synthesis/reference/timing points in a new output directory | Re-executed; areas/slacks match recorded values |
| Six window synthesis/reference/timing points in a new output directory | Re-executed; areas/slacks match recorded values |
| Four FCSR synthesis/timing points in a new output directory | Re-executed; areas/slacks match recorded values |
| Repeat window invocation with an already populated output folder | Explicitly rejected; no CSV-skip/resume reuse |
| Public Nangate45 download | SHA-256 matches the recorded library |

Installed RV32 v3.0.2 and recorded RTL tools were reused; this was a fresh **source/build/output** check, not a fresh OS or toolchain-installation test. Exact mapping figures require the recorded tools/library; alternate package versions may change them. See [REPRODUCE.md](REPRODUCE.md) for reader-selected configuration and commands.

The source patch SHA-256 remains `e00dc02f3a6d3762a19780195825353a1798cb58f48be3b7b3f2eeee93503381`. Recorded performance/area boundaries are unchanged: no whole-core area/power measurement, full-GPU RTL integration, physical clock closure or new whole-GPU formal proof is claimed.

## Follow-up: independently executed reproduction checks

The follow-up used a newly downloaded, checksum-verified installation of Yosys 0.57+157, Verilator 5.028, OpenSTA 2.0.17, Tcl and Nangate45. The earlier fresh upstream source/build and matching RV32 v3.0.2 compiler installation were retained; this remains a fresh source/output and RTL-tool-installation check, not a clean OS installation test.

| Executed check | Result |
|---|---|
| Pinned installer downloads, SHA-256 checks and executable version checks | Passed; no original RTL-tool directory required |
| Six native smoke runs | Passed with recorded cycles and kernel hashes |
| 128 primary plus 16 boundary-attribution performance runs | Passed; all 72 repeated pairs matched |
| 60 FCSR cases, 12 frontend/memory regressions and packet helper | Passed |
| Final frontend/window/FCSR costs, 12 + 6 + 4 points | All synthesis/reference checks where applicable and STA rerun; costs matched |
| Earlier Direct/Bounded/Cached costs, 8 + 4 points | All synthesis, directed reference checks and STA rerun; costs matched |
| Earlier five-entry Direct-vs-Cached limited induction proof | Re-executed successfully with unchanged proof files |
| `verify_fresh.py --suite all` | Passed against newly generated manifests, logs, netlists and tables |
| Archive substitution, missing smoke case, and copied-output cycle corruption | Each rejected by the verifier |
| Documented `python3-matplotlib` Ubuntu dependency | Installed; import and PNG rendering passed |

Every fresh runner records a unique identity and execution-source fingerprints. The verifier independently parses raw logs and checks mapped-cell area against the pinned Liberty library; archive CSVs serve only as expected references. The 34 synthesis points above were executed, not resumed from old CSVs. The original final Vortex patch hash and all published measurements remain unchanged.

The reproduction guide distinguishes earlier default-ABC metadata-window costs (report Table II), final timing-aware component costs (Table III), and final SimX performance. Combining these scopes does not establish measured whole-GPU performance/area. See the guide for partial-suite commands and the limited proof's scope.

## Verifier coverage follow-up

The verifier now enforces unique frontend/memory configuration coverage, reparses FCSR output counts, performance and FCSR counters from raw logs, and checks final frontend/window reference counters against both fresh and archived check tables. This includes the exact 12,000/18,000 reference-cycle counts.

The strengthened `--suite all` passed against the previously regenerated complete output (144 performance runs, 34 cost points and the existing validation/proof evidence). No simulations or synthesis runs were repeated for this verifier-only change. `scripts/test_fresh_verifier.py` then checked unmodified temporary copies, rejected each of the three reported corruptions, and passed again after restoring the copies. Original evidence and measurements were not edited.
