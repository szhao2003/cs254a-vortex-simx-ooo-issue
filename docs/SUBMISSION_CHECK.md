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
