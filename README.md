# SKDL: Secure Key & Debug Lock controller

A small, fully verified hardware security block for teaching SoC/ASIC security. It decides two things:

- **when the device key may be released** to the AES engine (after a verified boot, a good OTP read, a production lifecycle state and an anti-rollback check), and
- **when debug may open** (only after authentication, and only after the key has been zeroized).

Any glitch alert, illegal scan entry, corrupted multi-bit input or illegal FSM state sends it to a terminal `LOCKOUT` with the key cleared in the same clock cycle.

This is the case-study code for the article **"Trust Starts in Silicon: A 30-Year Veteran's Field Guide to Hardware Security in SoC/ASIC Design"**.

![SKDL architecture](docs/figures/11_skdl_architecture.jpg)

## What's in here

| Path | Contents |
|---|---|
| `rtl/skdl.sv` | The controller (SystemVerilog) with SVA assertions under `SKDL_ASSERT` |
| `tb/tb_skdl.sv` | Self-checking testbench: directed tests, 5,000 random scenarios, reference model, per-cycle invariant checks, state-register fault injection, FSM arc coverage |
| `tb/skdl_stim.sv` | Constrained-random stimulus class (as shown in the article) |
| `scripts/run_sim.sh` | Runs everything on Verilator and Icarus Verilog, plus the mutation check |
| `scripts/mutate.py` | Makes three deliberately broken copies of the RTL to prove the assertions catch bugs |
| `results/` | Logs and the showcase waveform (`skdl_showcase.vcd`) from the reference run |
| `syn/` | Handoff kit: SDC (functional + test), lint waivers, DFT exclusions, synthesis/GLS/equivalence flow, STA script, reference sky130 netlist and reports |
| `docs/HANDOFF.md` | RTL-to-GDS handoff report: results, findings, what's still to do |
| `docs/figures/` | All article figures (JPEG) and the Python code that generates them |

## Run it

```bash
sudo apt install verilator iverilog     # Verilator 5.x, Icarus 12.x
bash scripts/run_sim.sh
```

Output goes to `build/`. Open `build/skdl_showcase.vcd` in GTKWave to see the debug-unlock, glitch and rollback scenarios.

## Results (reference run)

| Check | Verilator 5.020 | Icarus Verilog 12.0 |
|---|---|---|
| Scenarios (directed + fault injection + random) | 5,206 | 5,206 |
| Scoreboard / invariant failures | 0 | 0 |
| SVA assertion failures | 0 | n/a (no concurrent SVA) |
| State-register 1- and 2-bit flips → LOCKOUT | 147 / 147 | 147 / 147 |
| Legal FSM arcs covered | 12 / 12 | 12 / 12 |

Mutation check: each broken RTL copy is caught by the intended assertion.

| Mutant | Caught by |
|---|---|
| Rollback off by one | `a_rollback_locks` |
| Key still valid while debug is open | `a_key_dbg_mutex` |
| Glitch doesn't kill the key in the same cycle | `a_glitch_kills_key` |

![Verification results](docs/figures/15_verification_results.jpg)

## Synthesis and handoff checks

```bash
bash syn/run_handoff_checks.sh     # needs yosys 0.33+, verilator, iverilog; downloads sky130 HD liberty
```

Lint, elaboration, synthesis to `sky130_fd_sc_hd` (100 MHz), gate-level simulation of the netlist with fault injection, RTL-vs-netlist equivalence, and netlist/SDC checks. Reference results: [`docs/HANDOFF.md`](docs/HANDOFF.md).

| Check | Result |
|---|---|
| Lint (Verilator `-Wall`) | Clean, 2 documented waivers |
| sky130 HD mapping | 1,465 cells, 12,272 µm², 264 flops, all with async reset |
| Gate-level sim of the sky130 netlist | 5,206 scenarios pass, 147/147 state faults lock out |
| Equivalence RTL vs netlist | 537/537 points proven |
| Static timing | Script provided (`syn/sta/run_sta.tcl`), run with OpenSTA |

**Important:** default synthesis re-encodes the sparse state machine as one-hot. The netlist still passes functional tests, but single-bit faults no longer lock out (0/7, and one leaves the key visible with debug open). The flow disables FSM re-encoding for `state_q`; see Finding 1 in `docs/HANDOFF.md`.

## Design notes

- **Multi-bit booleans:** TRUE = `4'b0110`, FALSE = `4'b1001`. Anything else is treated as a fault.
- **Sparse FSM:** 7 states in 6 bits, minimum Hamming distance 3, all-zero code unused. Tell synthesis to keep the encoding and the `default` recovery branch (safe-FSM option), or it may optimize them away.
- **No bus port:** nothing in the block is software-writable.
- **Tool portability:** assertions spell out their clock and reset in each property (Verilator 5.020 lacks `default disable iff` and `##` in properties). Icarus has no concurrent assertions, so the testbench repeats the key invariants as per-cycle checks.

## Regenerating the figures

```bash
cd docs/figures/src
npm install                      # fonts (Inter, JetBrains Mono, Space Grotesk)
pip install -r requirements.txt && playwright install chromium
python3 figs_a.py && python3 figs_b.py && python3 figs_c.py
```

The waveform figures read `results/skdl_showcase.vcd`. The side-channel figure (Fig 9) uses simulated power traces, not silicon measurements.

## Scope

This is teaching code. Simulation shows correct behavior for the cases that were run. Before using anything like it in a product, prove the assertions with a formal tool, add redundant comparators and a sparse-FSM flop primitive, and repeat the fault injection on the post-DFT gate-level netlist.

## License

MIT. See [LICENSE](LICENSE).
