# Reproduce the submitted artifact

Use the **final-evaluation** branch. The experiment/source snapshot originally published as `8e98ae7` is retained; the subsequent submission cleanup changes entry-point portability and documentation, not the Vortex patch, RTL designs, measurements or validation records.

Run commands in Ubuntu 22.04 Bash (native Linux or WSL2). Paths below belong to the reader. Keep Vortex source/build directories on the Linux filesystem. The archived `results/` folders are evidence, not a cache or a prerequisite for running synthesis.

## 1. Prerequisites and artifact

```bash
sudo apt-get update
sudo apt-get install -y git python3 build-essential cmake ccache pkg-config \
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
```

This builds/runs the unchanged upstream MixFU and Conv3 native applications, verifies output, and checks the recorded one-warp original/registered-in-order/registered-expanded cycle counts. Expected cycles are MixFU `1200480 / 506294 / 509820`, Conv3 `50896 / 30467 / 28553`. It is a focused artifact check, not the entire evaluation. Different compiler/configuration versions can change binaries/cycles even when functional output passes.

Full targeted experiments and validation:

```bash
python3 "$STUDY/run_performance.py"
python3 "$STUDY/run_boundary_controls.py"
python3 "$STUDY/run_validation.py"
python3 "$STUDY/check_mixed_flags.py"
```

These create separate subdirectories below `VORTEX_OUTPUT`. The full experiment contains 128 primary runs and 16 boundary-attribution runs, with repeated output/cycle checks. Validation uses the checked-in directed fixtures and packet helper; it no longer regenerates or edits repository source files before running. To repeat a command, select a new `VORTEX_OUTPUT`; do not reuse or clear the archived evidence.

## 4. Install/select RTL tools and the public library

RTL cost checks are standalone; they do not require a Vortex build. A basic Ubuntu setup is:

```bash
sudo apt-get install -y yosys verilator opensta
export YOSYS="$(command -v yosys)"
export VERILATOR="$(command -v verilator)"
export STA="$(command -v sta)"
mkdir -p "$HOME/cs254a-libraries"
curl -fL https://raw.githubusercontent.com/The-OpenROAD-Project/OpenROAD-flow-scripts/master/flow/platforms/nangate45/lib/NangateOpenCellLibrary_typical.lib \
    -o "$HOME/cs254a-libraries/NangateOpenCellLibrary_typical.lib"
export LIBERTY="$HOME/cs254a-libraries/NangateOpenCellLibrary_typical.lib"
printf '%s  %s\n' 8d540a4d4cf6d09d27c87ad067857a9c0c2eeb023ab7a56e058cd3113db4e9b1 "$LIBERTY" | sha256sum --check
```

The public file was checked against the measured library's SHA-256. If its upstream URL changes content, the checksum must fail rather than silently accepting a different library. Preserve the library's upstream license/attribution.

For matching the recorded mapping results, use the recorded tool versions: **Yosys 0.57+157, git b9dc57841; Verilator 5.028; OpenSTA 2.0.17**. Ubuntu package versions may differ. The `YOSYS`, `VERILATOR` and `STA` variables can select any installed executable, including pinned builds following the tools' upstream build instructions. Functional checks and the process are portable; bit-identical mapping/area is only claimed for the recorded versions/library/settings. Report tool differences instead of treating another version's area as the original measurement.

Normal system installations need no author-specific runtime paths. If using a relocatable tool distribution with bundled Tcl/shared libraries, set its optional `RTL_RUNTIME_PREFIX` (a directory containing `lib/x86_64-linux-gnu` and `share/tcltk/tcl8.6`), or supply the normal `LD_LIBRARY_PATH`/`TCL_LIBRARY` yourself. No such prefix is built into the runners.

## 5. Actually regenerate RTL validation, netlists and timing

```bash
python3 "$STUDY/run_frontend_rtl.py"
python3 "$STUDY/run_window_rtl.py"
python3 "$STUDY/run_fcsr_cost.py"
```

These independently build Verilator models where applicable, run reference checks, execute Yosys/ABC, generate mapped netlists, run OpenSTA, and recompute area sums in **new** output directories. All 12 frontend, six window and four FCSR synthesis points execute; the old window CSV-skip/resume behavior has been removed. A second run against the same output folder fails clearly instead of reusing cached cost rows. The unchanged FCSR RTL reuses its documented prior *functional validation*, not prior synthesis/netlists/area results.

All comparisons use Nangate45 typical, 2 ns, 0.1 ns I/O delay, 5 fF output load, and matched drive/load-aware ABC settings. Verilator's host C++ optimization setting does not change the RTL synthesis settings. Historical raw/default-ABC failures remain distinct from accepted buffered mapping results.

## Evidence versus fresh output

Published measurements remain under `experiments/post_presentation/closure_v4/results/`; fresh checks are under your `VORTEX_OUTPUT`. `RESULTS.md`, `AUDIT_NOTES.md`, and `AUDIT.json` describe the measurement scope. Historical preparation/export scripts and absolute paths in old logs document the original campaign; they are not the current reproduction entry points. The earlier rounds remain available for provenance.

Nothing here claims full GPU RTL integration, whole-core area/power, physical clock closure, or a fresh OS/toolchain installation test. The final report is submitted separately; this repository is its code/data artifact.
