# =============================================================================
# skdl_ctrl : functional-mode timing constraints (mission mode)
#   Library assumed for units: sky130_fd_sc_hd (time = ns, capacitance = pF)
#   Target: 100 MHz security-subsystem clock
#
# Security notes for whoever owns timing closure:
#   1. glitch_alert_i and scan_mode_i reach key_o, key_valid_o and dbg_en_o
#      through COMBINATIONAL logic. That is deliberate: requirement R7 says the
#      key must be killed in the same cycle a threat is seen. These paths must
#      stay timed. Never put set_false_path on them, and never use
#      set_case_analysis on scan_mode_i in this mode (that would hide the
#      scan-entry protection from STA and from synthesis).
#   2. Do not relax any path into the state register (state_q). The sparse
#      encoding and its illegal-state recovery only work if every state bit
#      settles in one cycle.
#   3. lc_state_i, otp_min_ver_i and otp_key_i are quasi-static after
#      otp_ready_i rises. A multicycle path would be legal, but we keep them
#      single-cycle: it costs nothing at this frequency and leaves no room for
#      an SDC mistake on key-carrying nets.
# =============================================================================

set CLK_PERIOD   10.0
set IN_DLY_REG   [expr {0.30 * $CLK_PERIOD}]   ;# launched by a flop in another block
set IN_DLY_SYNC  [expr {0.20 * $CLK_PERIOD}]   ;# launched by a local synchronizer flop
set OUT_DLY      [expr {0.30 * $CLK_PERIOD}]   ;# captured by a flop in another block

# ---------------------------------------------------------------- clock
create_clock -name clk -period $CLK_PERIOD [get_ports clk_i]
set_clock_uncertainty -setup 0.25 [get_clocks clk]
set_clock_uncertainty -hold  0.10 [get_clocks clk]
set_clock_transition 0.15 [get_clocks clk]

# ---------------------------------------------------------------- reset
# rst_ni comes from the subsystem reset synchronizer (async assert, sync
# deassert). Deassertion is timed as recovery/removal against clk_i.
set_input_delay $IN_DLY_SYNC -clock clk [get_ports rst_ni]

# ---------------------------------------------------------------- inputs
# OTP controller shadow registers
set_input_delay $IN_DLY_REG -clock clk [get_ports {otp_ready_i otp_integrity_ok_i}]
set_input_delay $IN_DLY_REG -clock clk [get_ports {lc_state_i[*] otp_min_ver_i[*] otp_key_i[*]}]

# Boot ROM verifier write-once registers
set_input_delay $IN_DLY_REG -clock clk [get_ports {boot_done_i boot_pass_i[*] fw_ver_i[*]}]

# Debug authentication engine
set_input_delay $IN_DLY_REG -clock clk [get_ports {dbg_auth_done_i dbg_auth_ok_i[*]}]

# Threat inputs: both arrive from a synchronizer / test-controller flop.
# Keep these TIMED (see note 1).
set_input_delay $IN_DLY_SYNC -clock clk [get_ports {glitch_alert_i scan_mode_i}]

# ---------------------------------------------------------------- outputs
# key_o goes to the AES sideload register; the rest to flops in the DAP
# enable logic and the alert handler.
set_output_delay $OUT_DLY -clock clk [get_ports {key_o[*] key_valid_o[*] dbg_en_o[*] fatal_alert_o}]

# ---------------------------------------------------------------- environment
set_driving_cell -lib_cell sky130_fd_sc_hd__buf_2 -pin X [get_ports {
  rst_ni otp_ready_i otp_integrity_ok_i lc_state_i[*] otp_min_ver_i[*] otp_key_i[*]
  boot_done_i boot_pass_i[*] fw_ver_i[*] dbg_auth_done_i dbg_auth_ok_i[*]
  glitch_alert_i scan_mode_i}]
set_load 0.01 [all_outputs]

set_max_transition 1.5 [current_design]
set_max_fanout 20 [current_design]
