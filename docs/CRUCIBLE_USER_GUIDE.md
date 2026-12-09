# SKDL User Guide: Crucible Install, Repo Setup and Flow

Last updated: 2026-12-09

## Overview

This guide takes a fresh WSL Ubuntu machine with Crucible to a full SKDL verification and timing run in about 30 minutes. SKDL (Secure Key & Debug Lock) is a small security controller: it releases the device key only after a verified boot and opens debug only after authentication. The flow has three parts:

1. **Simulation** (`scripts/run_sim.sh`): Verilator regression with SVA assertions, the same testbench on Icarus Verilog, and a mutation check.
2. **Handoff checks** (`syn/run_handoff_checks.sh`): lint, Yosys synthesis, gate-level simulation with fault injection, sky130 mapping, formal equivalence, netlist and SDC checks.
3. **Static timing** (`syn/sta/run_sta.tcl`): OpenSTA setup, hold and the security-critical glitch/scan to `key_o` paths at 100 MHz.

All tools come from a Crucible environment named `skdl`:

| Tool | Crucible name | Version | Binaries |
| --- | --- | --- | --- |
| Verilator | `verilator` | 5.052 | `verilator` |
| Icarus Verilog | `iverilog` | 14.0.0 | `iverilog`, `vvp` |
| Yosys | `yosys` | 0.63.0 | `yosys` (no `yosys-config`) |
| OpenSTA | `opensta` | 3.1.0.0 | `opensta` (not `sta`) |

## Prerequisites

You need Windows 11 with WSL2 Ubuntu, the Ignytion/Crucible installer already run once, and internet access. Everything below runs in the WSL Ubuntu shell, not in PowerShell.

| Item | Requirement | Check with |
| --- | --- | --- |
| WSL2 + Ubuntu | Installed, default distro | `wsl -l -v` (PowerShell) |
| Crucible | Installed by the Ignytion installer: `~/Crucible/` and `~/.ignytion/` exist | `ls ~/Crucible ~/.ignytion` |
| Base packages | `git`, `python3`, `curl` | `git --version; python3 --version; curl --version` |
| Network | GitHub, the Ignytion artifact server, raw.githubusercontent.com (sky130 library download) | |
| Disk | About 3 GB free for tools and build outputs | `df -h ~` |

If the base packages are missing:

```bash
sudo apt update && sudo apt install -y git python3 curl
```

Do not install Verilator, Icarus or Yosys with `apt` for this flow. Crucible supplies them, and a system copy can silently stand in for a missing Crucible tool (see Troubleshooting).

## Step 1: Set up the igny CLI

Use the igny that ships inside Crucible's own Python 3.12, and load the Ignytion download endpoints. Two `source` lines do both; run them in every new shell (or add them to `~/.bashrc`).

1. Activate the Crucible sandbox. This puts Crucible's Python 3.12 and its `igny` first on `PATH`:

   ```bash
   source ~/Crucible/.sandbox/activate
   ```

2. Load the artifact endpoints. Without this, every `igny tool install` fails with `IGNYTION_ARTIFACT_BASE_URL is not configured`:

   ```bash
   source ~/.ignytion/ayudha-endpoints.sh
   ```

3. Confirm the right igny is in use:

   ```bash
   command -v igny     # expect ~/Crucible/packages/igny_foundation_pkg_ubuntu_3.12.10.0/Python/bin/igny
   igny --help
   igny tool --help
   ```

4. Optional, to make it permanent:

   ```bash
   cat >> ~/.bashrc <<'EOF'
   source ~/Crucible/.sandbox/activate
   source ~/.ignytion/ayudha-endpoints.sh
   EOF
   ```

Do not use `/usr/local/bin/igny`. Its first line is `#!/bin/python3`, which is Python 3.14 on current Ubuntu, while Crucible is compiled for 3.12 only. It fails with `ImportError: bad magic number in 'crucible'`.

Useful igny commands:

| Command | What it does |
| --- | --- |
| `igny status` | Workspace, bound environment, tool count |
| `igny catalog` | Every tool Crucible can install |
| `igny tool show <tool>` | Versions on the machine, bindings, binaries provided |
| `igny tool install <tool> --version <v> --env <env>` | Download (if needed) and bind a tool |
| `igny tool list` | Tools installed on this machine |
| `igny env list` / `igny env show <env>` | Environments and their tools |
| `igny run --env <env> <binary> [args]` | Run one binary inside an environment |
| `igny run script <file>` | Run a script with the environment's tools on `PATH` |

## Step 2: Fetch the repository from GitHub

The code lives at [github.com/siliconsetu/skdl-secure-key-debug-lock](https://github.com/siliconsetu/skdl-secure-key-debug-lock), branch `main`. Clone it inside the WSL file system (under `~`, not `/mnt/c`), where builds run several times faster.

1. Clone:

   ```bash
   mkdir -p ~/work && cd ~/work
   git clone https://github.com/siliconsetu/skdl-secure-key-debug-lock.git
   cd skdl-secure-key-debug-lock
   ```

2. Already cloned? Update instead:

   ```bash
   cd ~/work/skdl-secure-key-debug-lock
   git checkout main && git pull --ff-only
   ```

3. Make it a Crucible workspace bound to `skdl` (skip if `crucible.toml` already exists):

   ```bash
   igny env list                  # is skdl already there?
   igny env create skdl           # only if it is not
   igny init --env skdl           # writes crucible.toml bound to skdl
   igny status                    # expect: Workspace skdl-secure-key-debug-lock, Bound env skdl
   ```

`crucible.toml` is local to your machine; leave it out of commits unless your team agrees to track it.

| Path | Contents |
| --- | --- |
| `rtl/skdl.sv` | The controller, with SVA assertions under `SKDL_ASSERT` |
| `tb/tb_skdl.sv` | Self-checking testbench: directed, 5,000 random scenarios, fault injection, coverage |
| `scripts/run_sim.sh` | Simulation flow (Verilator, Icarus, mutation check) |
| `syn/run_handoff_checks.sh` | Handoff flow, steps 1 to 10 |
| `syn/sta/run_sta.tcl` | OpenSTA script |
| `syn/constraints/skdl_func.sdc` | Functional constraints, 100 MHz |
| `syn/reports/` | Committed reference reports, including `00_summary.rpt` |
| `build/` | All outputs of your runs (git-ignored) |

## Step 3: Install the tools into the skdl environment

Install four tools with pinned versions; each install downloads if needed and binds the tool to `skdl`. Pin the version: without `--version`, igny tries to fetch the latest build even when a copy is already on the machine.

1. Install:

   ```bash
   cd ~/work/skdl-secure-key-debug-lock
   igny tool install verilator --version 5.052   --env skdl
   igny tool install iverilog  --version 14.0.0  --env skdl
   igny tool install yosys     --version 0.63.0  --env skdl
   igny tool install opensta                     --env skdl   # installs 3.1.0.0
   ```

   Each prints `✓ Installed <tool>@<version>`, `Bound to env: skdl`.

2. Check the environment:

   ```bash
   igny env show skdl
   ```

   Expect `Tools: 4 tools` listing verilator 5.052, iverilog 14.0.0, yosys 0.63.0, opensta 3.1.0.0.

3. Check that each binary resolves to Crucible, not to the system:

   ```bash
   cat > /tmp/which_tools.sh <<'EOF'
   #!/bin/bash
   for b in verilator iverilog vvp yosys opensta; do printf '%-10s %s\n' $b "$(command -v $b || echo MISSING)"; done
   EOF
   igny run script /tmp/which_tools.sh
   ```

   Every line must point into `~/Crucible/tools/...`. A path under `/usr/bin` means a system copy is being used.

OpenROAD is also in the catalog (`igny tool install openroad`) and can run the same STA script with `openroad -exit`, but OpenSTA alone is enough for this flow.

If an install says the tool is in the inventory but its folder under `~/Crucible/tools/` is empty or missing, rerun it with `--repair`.

## Step 4: Run the flow

Run everything from the repo root, in a shell where Step 1's two `source` lines are active. `igny run script` puts the `skdl` tools on `PATH` and keeps a run log under `~/.ignytion/.crucible/workspaces/`.

```bash
cd ~/work/skdl-secure-key-debug-lock
export CRUCIBLE_ENV=skdl
```

### 4a. Simulation

```bash
igny run script scripts/run_sim.sh 2>&1 | tee build_sim.log
```

Expected output, in order:

1. `=== Verilator: full regression with SVA assertions ===` ending in `RESULT: ALL TESTS PASSED`, `FAULT INJECTION: 147 / 147`, `FSM arc coverage : 12 / 12`.
2. `=== Verilator: showcase scenarios` with three `PASS showcase` lines; waveform at `build/skdl_showcase.vcd`.
3. `=== Icarus Verilog` — **with Icarus 14 this stage stops** at `tb/tb_skdl.sv:245: error: This assignment requires an explicit cast.` The script exits 1 and the mutation check does not run. See Troubleshooting for the fix.
4. `=== Mutation check` (once the Icarus issue is fixed): three mutants, each caught by `a_rollback_locks`, `a_key_dbg_mutex` and `a_glitch_kills_key`. The `MULTIDRIVEN` warnings there come from the testbench's force/release and are expected.

### 4b. Handoff checks

```bash
igny run script syn/run_handoff_checks.sh 2>&1 | tee build_handoff.log
```

It takes a few minutes and downloads the sky130 HD liberty on its first run. Reports go to `build/syn/reports/`, and the closing `HANDOFF SUMMARY` is saved as `build/syn/reports/00_summary.rpt`.

With Crucible's tools two summary lines need follow-up:

- `GLS protected:  |` and `GLS default:  |` are empty. Crucible's yosys has no `yosys-config`, so step 5 looks for `simcells.v` in `/usr/share/yosys` and finds nothing. Rerun step 5 with 4c.
- `STA: skipped` — the script looks for `sta`, and Crucible's binary is `opensta`. Run 4d.

### 4c. Rerun handoff step 5 (generic gate-level sim)

```bash
cat > /tmp/skdl_step5.sh <<'EOF'
#!/bin/bash
# Handoff step 5 with the simcells.v shipped in Crucible's yosys
ROOT=$PWD; cd build/syn; R=reports
TB=$ROOT/tb/tb_skdl.sv; TBF=$ROOT/syn/gls/tb_netlist_faults.sv
SIMCELLS=$HOME/Crucible/tools/yosys/0.63.0/yosys/share/yosys/simcells.v
W_DEF=$(grep -oE "reg \[([0-9]+):0\] state_q" net_default.v | grep -oE "[0-9]+" | head -1); W_DEF=$((W_DEF + 1))
for n in protected default; do
  iverilog -g2012 -DGLS -o gls_$n skdl_pkg.sv net_$n.v "$SIMCELLS" "$TB"
  vvp -n gls_$n > "$R/05_gls_$n.log" 2>&1
  w=6; [ $n = default ] && w=$W_DEF
  iverilog -g2012 -DSTATE_W=$w -o flt_$n skdl_pkg.sv net_$n.v "$SIMCELLS" "$TBF"
  vvp -n flt_$n > "$R/05_faults_$n.log" 2>&1
  echo "GLS $n: $(grep -h RESULT $R/05_gls_$n.log) | $(grep -h SUMMARY $R/05_faults_$n.log | sed 's/SUMMARY //')"
done
EOF
igny run script /tmp/skdl_step5.sh
```

Expected: `GLS protected: RESULT: ALL TESTS PASSED ... 6/6 locked out` and `GLS default: RESULT: FAILURES DETECTED ... 0/7 locked out, 6 left key visible, 1 opened debug`. The default failure is the intended demonstration: default synthesis re-encodes the state register and loses its fault protection. One `vvp.tgt sorry: procedural continuous assignments` warning is harmless.

### 4d. Static timing

```bash
igny run opensta -exit syn/sta/run_sta.tcl 2>&1 | tee build/syn/reports/10_sta.log
```

It ends with `worst slack max`, `worst slack min` and `tns max` lines, and writes these reports to `build/syn/reports/`:

| Report | Contents |
| --- | --- |
| `sta_summary.rpt` | Worst setup and hold slack, TNS, WNS |
| `sta_check_setup.rpt` | Constraint sanity: unclocked flops, unconstrained endpoints, loops (empty = clean) |
| `sta_setup.rpt` / `sta_hold.rpt` | Five worst max / min paths per group |
| `sta_threat_kill_paths.rpt` | `glitch_alert_i` and `scan_mode_i` to `key_o`, `key_valid_o`, `dbg_en_o` |
| `sta_rollback_compare.rpt` | Anti-rollback compare into the key-load enable |
| `sta_drv.rpt` | Max slew, capacitance and fanout violators |

## Step 5: Check the results

A good run meets timing with positive slack everywhere and matches the committed reference in `syn/reports/00_summary.rpt` on every functional check. Area and the synthesis delay estimate differ because the reference was made with Yosys 0.33.

```bash
diff syn/reports/00_summary.rpt build/syn/reports/00_summary.rpt
cat build/syn/reports/sta_summary.rpt
```

### Handoff summary: your run vs the reference

Run with Crucible tools on 2026-12-09, step 5 rerun as in 4c.

| Check | Reference (Yosys 0.33) | Crucible run (Yosys 0.63) |
| --- | --- | --- |
| Lint (Verilator -Wall, 2 waivers) | clean | clean |
| Elaboration + `check -assert` | clean | clean |
| Default synthesis | re-encodes `state_q` to one-hot | same |
| Protected synthesis | `state_q` kept 6-bit sparse | same |
| GLS protected | PASS, 6/6 flips locked out | same |
| GLS default | FAIL, 0/7 locked out, 6 key visible, 1 debug open | same |
| sky130 cell area | 12271.8 µm² | 12555.8 µm² (+2.3%) |
| ABC delay estimate | 2550.0 ps | 1827.7 ps |
| GLS sky130 | PASS, 6/6 locked out | same |
| LEC | 537 proven, 0 unproven | same |
| Netlist + SDC checks | all passed | all passed |
| STA | skipped | run, see below |

### Static timing at 100 MHz (10 ns, before layout)

| Check | Worst slack | Path |
| --- | --- | --- |
| Setup | +1.474 ns | `lc_state_i[5]` to `key_o[246]` |
| Hold | +0.366 ns | flop to itself (`_2506_`) |
| Reset recovery / removal | +3.705 / +3.475 ns | `rst_ni` to flop reset pins |
| `glitch_alert_i` to `key_o` | +3.282 ns | 6 cells, arrival 3.468 ns, required 6.750 ns |
| `scan_mode_i` to `key_o` | +3.283 ns | same 6-cell path |
| Anti-rollback compare | +4.826 ns | `fw_ver_i[0]` to flop `_2410_` |
| TNS / WNS | 0.00 | |

What to look for:

- `sta_check_setup.rpt` should be empty: no unclocked flops, unconstrained endpoints or loops.
- The glitch and scan paths must appear and be timed. The SDC forbids false paths on them, because the key must clear in the same cycle a threat is seen.
- `sta_drv.rpt` shows about 265 max-slew violations (4.58 ns against 1.5 ns), plus one max-cap and one max-fanout, all on the unbuffered `rst_ni` net driving about 264 flops. That is expected before layout; a reset buffer tree fixes it.

## Troubleshooting

Most failures come from using the wrong igny, an unloaded endpoints file, or a tool name the scripts don't expect.

| Symptom | Cause | Fix |
| --- | --- | --- |
| `ImportError: bad magic number in 'crucible'` | `/usr/local/bin/igny` runs under system Python 3.14; Crucible is compiled for 3.12 | `source ~/Crucible/.sandbox/activate`, then check `command -v igny` (Step 1) |
| `IGNYTION_ARTIFACT_BASE_URL is not configured` | Endpoints file not loaded in this shell | `source ~/.ignytion/ayudha-endpoints.sh` |
| `'<tool>@<v>' is not in the machine inventory` on `igny tool bind` | Inventory lists a version whose files were removed | `igny tool install <tool> --version <v> --env skdl` (add `--repair` if it still fails) |
| `Binary '<x>' is not provided by any tool bound to env 'skdl'` | Tool not bound, or wrong env | `igny env show skdl`; install the missing tool; set `CRUCIBLE_ENV=skdl` or pass `--env skdl` |
| `run_sim.sh` stops at `tb_skdl.sv:245: This assignment requires an explicit cast` | Icarus 14 is stricter than 12 about `force dut.state_q = flipped;` (a 6-bit vector onto the `state_e` enum) | Testbench fix: cast `flipped` to the state type for RTL simulation, keeping the plain assignment under `GLS`. Until then, Verilator results stand on their own |
| Handoff summary shows `GLS protected:  \|` with nothing after it | No `yosys-config` in Crucible's yosys, so `simcells.v` is not found | Run 4c; long term, let the script take `SIMCELLS` from the yosys install path |
| `STA: skipped, OpenSTA/OpenROAD not installed` | Script looks for `sta`; Crucible names it `opensta` | Run 4d; long term, add an `opensta` branch to step 10 |
| Icarus or Verilator results differ from the tables | A system copy (`/usr/bin/iverilog`) ran instead of Crucible's | Check with the `which_tools.sh` script in Step 3; every path must be under `~/Crucible/tools/` |
| Step 6 fails to download the liberty | No access to raw.githubusercontent.com | Download `sky130_fd_sc_hd__tt_025C_1v80.lib` elsewhere and run with `LIB=/path/to/file.lib` |

To start over cleanly, delete the outputs and rerun Step 4: `rm -rf build/`. This touches only git-ignored files.
