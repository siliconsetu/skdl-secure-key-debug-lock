# skdl_ctrl: RTL-to-GDS handoff package

Pre-layout checks on `rtl/skdl.sv` with open-source tools, targeting the SkyWater
130 nm `sky130_fd_sc_hd` library (typical corner, tt_025C_1v80) at 100 MHz.
Rerun everything with:

```bash
bash syn/run_handoff_checks.sh          # downloads the sky130 HD liberty if LIB is unset
```

## Deliverables

| Item | Path |
|---|---|
| RTL (frozen) | `rtl/skdl.sv` |
| Functional SDC (mission mode) | `syn/constraints/skdl_func.sdc` |
| Test-mode SDC (template, pre-DFT) | `syn/constraints/skdl_test.sdc` |
| DFT scan exclusions | `syn/dft_exclusions.txt` |
| Lint waivers, with reasons | `syn/lint/skdl_waivers.vlt` |
| Reference netlist, sky130 HD tt | `syn/netlist/skdl_sky130_tt.v` |
| STA script (OpenSTA / OpenROAD) | `syn/sta/run_sta.tcl` |
| All reports from the reference run | `syn/reports/` |

## Results (reference run)

| Check | Tool | Result |
|---|---|---|
| Lint, all warnings on | Verilator 5.020 `-Wall` | Clean, 2 documented style waivers |
| Elaboration and structural check (undriven, multi-driven, loops) | Yosys 0.33 `hierarchy -check`, `check -assert` | Clean |
| Synthesis to sky130 HD | Yosys + ABC | 1,465 cells, 12,272 µm² cell area, 264 flops |
| Flops | | 264 = 256 key + 6 state + 2 counter; all with async reset/set; no latches |
| Logic-depth estimate | ABC `stime`, no wires, no IO delays | 2.55 ns worst path (`otp_min_ver_i` → rollback compare → key-load enable) |
| Gate-level sim, sky130 netlist | Icarus 12.0 + cell models built from the liberty | 5,206 scenarios pass; 147/147 state faults lock out; 12/12 FSM arcs |
| Single-bit faults while the key is live | `syn/gls/tb_netlist_faults.sv` | 6/6 lock out, key cleared |
| Equivalence, RTL vs sky130 netlist | Yosys `equiv_simple/equiv_induct` | 537/537 points proven |
| Netlist and SDC checks | `syn/scripts/netlist_checks.py` | All pass (ports, IO delays, no false paths on threat inputs, no dont_use cells, drivers/loads) |
| Static timing with the SDC | OpenSTA | **Not run here**, see "Still to do" |

## Finding 1, must act: synthesis can silently remove the FSM protection

With default settings, Yosys recognizes `state_q` as a state machine and
re-encodes it as one-hot (7 flops). The netlist still passes every functional
test, because the reachable behavior is identical, but the protection is gone:

| Netlist | Single-bit flips of the state register while the key is live |
|---|---|
| Default synthesis (one-hot) | **0/7 lock out, 6/7 leave the key visible, 1/7 leaves the key visible and debug open** |
| Protected synthesis (sparse, as written) | 6/6 lock out, key cleared |

Reports: `syn/reports/05_faults_default.log`, `05_faults_protected.log`.

**Required in every synthesis run:** turn off FSM extraction and re-encoding for
`state_q`. In Yosys: `setattr -set fsm_encoding "none" w:state_q` (as in
`run_handoff_checks.sh`), or the RTL attribute `(* fsm_encoding = "none" *)`.
In a commercial tool, use its equivalent FSM-extraction control. Then prove it
on the final netlist: the state register must still be 6 bits, and
`tb_netlist_faults.sv` must report 6/6.

Regular functional regression and even equivalence checking with automatic
FSM mapping will not catch this. Only a fault-injection run on the netlist, or
an explicit check of the state-register width and encoding, does.

## Finding 2, timing: keep the threat paths timed

`glitch_alert_i` and `scan_mode_i` reach `key_o`, `key_valid_o` and `dbg_en_o`
through combinational gates. That is how requirement R7 (key killed in the
same cycle) is met. The functional SDC therefore:

* gives both ports input delays like any other input,
* has no `set_false_path` and no `set_case_analysis` on `scan_mode_i`.

`netlist_checks.py` fails the build if either appears. `run_sta.tcl` writes
these paths to `sta_threat_kill_paths.rpt` so they are reviewed explicitly.

## Finding 3, DFT: key register out of scan

`key_q[255:0]` must not be stitched into any scan chain
(`syn/dft_exclusions.txt`). DFT has not been inserted yet. After insertion,
check the scan-chain report and the netlist (no scan mux in front of any
`key_q` flop), and rerun the netlist fault test.

## Finding 4, library: dont_use cells

Without restrictions, ABC used nine `sky130_fd_sc_hd__lpflow_isobufsrc_1`
power-domain isolation cells as ordinary logic. The flow marks
`lpflow_*` and `probe*` cells `dont_use` (`syn/scripts/mark_dont_use.py`).
Pass the same list to placement and resizing.

## Recommendations for the next RTL revision (not blocking)

1. **Independent multi-bit outputs.** All four bits of `key_valid_o` (and of
   `dbg_en_o`) are generated from one internal net (`key_live` / `dbg_live`)
   and its inverse. A fault on that single net flips all four consistently, so
   the 4-bit encoding only protects the wires downstream of the block. If
   that matters for your threat model, derive the bits from duplicated
   decode logic marked keep / don't-touch.
2. **Redundant rollback compare.** The worst path is the 8-bit version compare.
   A second, physically separate comparator (with keep attributes) would both
   harden it against faults and allow a timing review of both copies.
3. **High fanout.** `key_live` gates 256 key bits plus outputs. ABC buffered it;
   placement will rebuild that buffer tree. Check slew on it after CTS.

## Still to do before tapeout

* **Static timing with the SDC.** OpenSTA could not be built in the session that
  produced these reports. Run `sta -exit syn/sta/run_sta.tcl` (or the same
  script in `openroad`) after `run_handoff_checks.sh`. Review
  `sta_check_setup.rpt` first: no unconstrained endpoints and no missing IO
  delays.
* **Corners.** Only the typical corner was used. Add ss (setup) and ff (hold)
  libraries, and post-route parasitics.
* **DFT insertion** and post-DFT checks (Finding 3), with `skdl_test.sdc`
  extended for the scan ports.
* **Formal proof** of the SVA properties (`SKDL_ASSERT`) with a model checker.
  Simulation exercises them; it does not prove them.
* **Power, CDC/RDC** are trivial for this single-clock block but should be signed
  off at the security-subsystem level, where the synchronizers live.

## Tool notes

* Yosys 0.33 can't read a package import in a module header, so
  `syn/scripts/prep_rtl_for_yosys.py` writes a copy with package names
  qualified. The handoff RTL is untouched, and the equivalence check compares
  the netlist against that copy.
* Gate-level cell models are generated from the liberty functions
  (`syn/scripts/lib_subset.py` + Yosys `read_liberty`). They are functional,
  zero-delay models. Use the PDK's own Verilog models for timing-annotated
  simulation.
