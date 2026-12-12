# Reproduce the submitted artifact

Use the **final-evaluation** branch. The experiment/source snapshot originally published as `8e98ae7` is retained; the subsequent submission cleanup changes entry-point portability and documentation, not the Vortex patch, RTL designs, measurements or validation records.

Run commands in Ubuntu 22.04 Bash (native Linux or WSL2). Paths below belong to the reader. Keep Vortex source/build directories on the Linux filesystem. The archived `results/` folders are evidence, not a cache or a prerequisite for running synthesis.

## 1. Prerequisites and artifact

```bash
sudo apt-get update
sudo apt-get install -y git python3 python3-matplotlib build-essential cmake ccache pkg-config \
    zlib1g-dev libtinfo-dev libncurses-dev uuid-dev libboost-serialization-dev \
    libpng-dev libhwloc-dev ca-certificates wget curl bzip2 xz-utils unzip
git clone --branch final-evaluation https://github.com/szhao2003/cs254a-vortex-simx-ooo-issue.git
cd cs254a-vortex-simx-ooo-issue
export ARTIFACT="$PWD"
export VORTEX_ROOT="$HOME/cs254a-vortex-final"
export VORTEX_TOOLS="$HOME/vortex-tools-v3.0.2"
export STUDY="$ARTIFACT/experiments/post_presentation/closure_v4"
```

Use a new `VORTEX_ROOT`; do not apply this patch to an already patched checkout. Never stack older patches with the final one.

## 2. Fetch and build the actual final source

```bash
git init "$VORTEX_ROOT"
git -C "$VORTEX_ROOT" fetch --depth=1 https://github.com/vortexgpgpu/vortex.git \
    da55a516a48b49013724f697d3c12a48932b449f
git -C "$VORTEX_ROOT" checkout --detach FETCH_HEAD
git -C "$VORTEX_ROOT" submodule update --init --recursive --depth 1
git -C "$VORTEX_ROOT" apply --check "$ARTIFACT/patches/simx_closure_v4_da55a516.patch"
git -C "$VORTEX_ROOT" apply "$ARTIFACT/patches/simx_closure_v4_da55a516.patch"
mkdir -p "$VORTEX_ROOT/build"
cd "$VORTEX_ROOT/build"
../configure --xlen=32 --tooldir="$VORTEX_TOOLS"
./ci/toolchain_install.sh --riscv32 --llvm --libc32 --libcrt32
make -C ../third_party softfloat
make -C ../third_party ramulator
make -C sw/kernel -j4
make -C sw/runtime/stub -j4
```

The toolchain installer obtains the pinned v3.0.2 tool packages selected by this upstream revision; an already installed matching toolchain can be supplied through `VORTEX_TOOLS`, skipping only the installation command. Network access is needed for source/submodules/tool packages and Ramulator's build dependencies. Configure must point `VORTEX_HOME` at **this** checkout. If a configured directory was copied from elsewhere, rerun configure first. `run_smoke.py` checks that the configured source path matches `VORTEX_ROOT`.

The complete patch SHA-256 is `e00dc02f3a6d3762a19780195825353a1798cb58f48be3b7b3f2eeee93503381`. `results/SOURCE_SNAPSHOT.json` describes the pinned source changes; original author paths in that JSON and raw logs record historical provenance, not required installation locations.

## 3. Validate SimX progress and repeat experiments

Choose an unused output directory. All current entry points reject nonempty per-run directories; none skip synthesis because a committed CSV already exists. Run SimX jobs sequentially because they share the configured Vortex build.

```bash
export VORTEX_OUTPUT="$HOME/cs254a-reproduce-first"
python3 "$STUDY/run_smoke.py"
python3 "$STUDY/verify_fresh.py" --output "$VORTEX_OUTPUT" --suite smoke
```

This builds/runs the unchanged upstream MixFU and Conv3 native applications, verifies output, and checks the recorded one-warp original/registered-in-order/registered-expanded cycle counts. Expected cycles are MixFU `1200480 / 506294 / 509820`, Conv3 `50896 / 30467 / 28553`. It is a focused artifact check, not the entire evaluation. Different compiler/configuration versions can change binaries/cycles even when functional output passes.

Full targeted experiments and validation:

```bash
python3 "$STUDY/run_performance.py"
python3 "$STUDY/run_boundary_controls.py"
python3 "$STUDY/run_validation.py"
python3 "$STUDY/check_mixed_flags.py"
python3 "$STUDY/verify_fresh.py" --output "$VORTEX_OUTPUT" --suite performance
python3 "$STUDY/verify_fresh.py" --output "$VORTEX_OUTPUT" --suite validation
```

These create separate subdirectories below `VORTEX_OUTPUT`. The full experiment contains 128 primary runs and 16 boundary-attribution runs, with repeated output/cycle checks. Validation uses the checked-in directed fixtures and packet helper; it no longer regenerates or edits repository source files before running. To repeat a command, select a new `VORTEX_OUTPUT`; do not reuse or clear the archived evidence.

## 4. Install/select RTL tools and the public library

RTL cost checks are standalone; they do not require a Vortex build. On Ubuntu 22.04 x86_64, install the exact recorded tools into a new, reader-selected prefix:

```bash
python3 "$ARTIFACT/scripts/install_rtl_tools.py" --prefix "$HOME/cs254a-rtl-pinned"
source "$HOME/cs254a-rtl-pinned/env.sh"
"$YOSYS" -V
"$VERILATOR" --version
"$STA" -version
```

This downloads official prebuilt packages for **Yosys 0.57+157 (b9dc57841), Verilator 5.028 and OpenSTA 2.0.17**, the required Tcl runtime, and Nangate45 typical. Each download has a fixed SHA-256; versions are checked before `env.sh` is written. Package URLs/checksums and detected versions are recorded in `INSTALL.json`; original licenses remain in the prefix. No sudo or replacement of system tools is required. The prefix must be unused. Network access and `dpkg-deb` (provided by Ubuntu's dpkg) are required.

Ubuntu 22.04's default Yosys/Verilator packages differ from the measured versions; use the pinned installer for matching area/timing results. Release labels alone do not identify the exact prebuilt binary version. If the library URL changes content, installation fails its checksum rather than accepting a different library.

The generated environment selects `YOSYS`, `VERILATOR`, `STA`, `LIBERTY` and the bundled Tcl runtime. Source it in each new shell. Readers using other tools can set these variables themselves, but should report version differences and should not label changed mapping results as the original measurements.

## 5. Actually regenerate RTL validation, netlists and timing

```bash
python3 "$STUDY/run_frontend_rtl.py"
python3 "$STUDY/run_window_rtl.py"
python3 "$STUDY/run_fcsr_cost.py"
python3 "$STUDY/verify_fresh.py" --output "$VORTEX_OUTPUT" --suite rtl
```

These independently build Verilator models where applicable, run reference checks, execute Yosys/ABC, generate mapped netlists, run OpenSTA, and recompute area sums in **new** output directories. All 12 frontend, six window and four FCSR synthesis points execute; the old window CSV-skip/resume behavior has been removed. A second run against the same output folder fails clearly instead of reusing cached cost rows. The unchanged FCSR RTL reuses its documented prior *functional validation*, not prior synthesis/netlists/area results.

All comparisons use Nangate45 typical, 2 ns, 0.1 ns I/O delay, 5 fF output load, and matched drive/load-aware ABC settings. Verilator's host C++ optimization setting does not change the RTL synthesis settings. Historical raw/default-ABC failures remain distinct from accepted buffered mapping results.

## 6. Earlier window costs and limited equivalence proof

The earlier Direct/Bounded/Cached dependency-window comparison (report Table II) uses its original 30-bit metadata model and default ABC flow. Reproduce those eight Direct/Bounded and four Cached points separately:

```bash
python3 "$ARTIFACT/experiments/post_presentation/run_capacity_rtl.py"
python3 "$ARTIFACT/experiments/post_presentation/run_cached_rtl.py"
python3 "$STUDY/verify_fresh.py" --output "$VORTEX_OUTPUT" --suite legacy
```

These write `legacy_capacity` and `legacy_cached`; they do not reuse archived netlists or costs. Keep this historical flow distinct from the final timing-aware frontend/window/FCSR costs (report Table III, section 5 above). Final SimX performance comes from section 3, not either standalone RTL flow. RTL entry count, SimX storage and staged head, and scan depth remain different quantities.

Optional replay of the existing five-entry Direct-vs-Cached induction proof:

```bash
python3 "$STUDY/run_legacy_formal.py"
python3 "$STUDY/verify_fresh.py" --output "$VORTEX_OUTPUT" --suite formal
```

This copies the unchanged proof contract into a fresh folder. Its reset/reachable-state assumptions and five-entry window scope are retained; it does not prove the complete GPU or the final frontend.

## 7. Independently check fresh output

`verify_fresh.py` uses Python's standard library. It checks unique run manifests and execution-source hashes, coverage, fresh simulation logs and counters, repeated results, kernel hashes, RTL reference logs, mapped-cell area sums, synthesis/STA logs, and the limited proof. Published values are expected references; they never substitute for execution evidence. The verifier rejects archived-result directories and incomplete output. Successful checks write `verification-<suite>.json` below the selected output directory. Frontend/memory cases must cover each expected configuration exactly once. FCSR output counts and counters, and RTL reference counts/counters, are checked against their raw logs and expected tables.

After executing **all** commands above, including the optional proof, run:

```bash
python3 "$STUDY/verify_fresh.py" --output "$VORTEX_OUTPUT" --suite all
```

For partial reproduction, select the corresponding suite instead. `analyze.py` is separate historical archive analysis; it regenerates committed tables/figures in place and requires matplotlib (installed in section 1). It does not validate a reader's fresh runs. Avoid running it in a checkout whose archived files you intend to leave untouched.

## Evidence versus fresh output

Published measurements remain under `experiments/post_presentation/closure_v4/results/`; fresh checks are under your `VORTEX_OUTPUT`. `RESULTS.md`, `AUDIT_NOTES.md`, and `AUDIT.json` describe the measurement scope. Historical preparation/export scripts and absolute paths in old logs document the original campaign; they are not the current reproduction entry points. The earlier rounds remain available for provenance.

Nothing here claims full GPU RTL integration, whole-core area/power, physical clock closure, or a fresh OS installation test. The final report is submitted separately; this repository is its code/data artifact.

To exercise the verifier against deliberately corrupted **temporary copies** of a completed output, with the pinned RTL environment sourced:

```bash
python3 "$ARTIFACT/scripts/test_fresh_verifier.py" --output "$VORTEX_OUTPUT"
```

This checks rejection of duplicate frontend cases, altered FCSR output counts, and altered RTL reference check counts. It also checks the unmodified copies before and after corruption; original output is left untouched. It is a verifier regression check, not another performance campaign.
