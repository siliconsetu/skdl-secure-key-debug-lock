# =============================================================================
# Static timing for skdl_ctrl with OpenSTA (also runs inside `openroad`).
#
#   sta -exit syn/sta/run_sta.tcl
#
# Expects (paths relative to the repo root, as written by run_handoff_checks.sh):
#   build/syn/pdk/hd_tt_dont_use.lib     sky130_fd_sc_hd tt_025C_1v80 + dont_use marks
#   build/syn/skdl_sky130.v              mapped netlist
#   syn/constraints/skdl_func.sdc        functional constraints
# Reports go to build/syn/reports/.
# =============================================================================

set ROOT    [file normalize [file join [file dirname [info script]] .. ..]]
set B       $ROOT/build/syn
set REP     $B/reports
file mkdir $REP

read_liberty $B/pdk/hd_tt_dont_use.lib
read_verilog $B/skdl_sky130.v
link_design  skdl_ctrl
read_sdc     $ROOT/syn/constraints/skdl_func.sdc

# ---- sanity of the constraints: unclocked flops, unconstrained endpoints,
#      missing input/output delays, combinational loops
check_setup -verbose                                  > $REP/sta_check_setup.rpt

# ---- setup / hold, worst paths per group
report_checks -path_delay max -group_path_count 5 -fields {slew cap input_pins} -digits 3 > $REP/sta_setup.rpt
report_checks -path_delay min -group_path_count 5 -fields {slew cap input_pins} -digits 3 > $REP/sta_hold.rpt

# ---- the security-critical same-cycle kill paths (requirement R7) must be timed
report_checks -from [get_ports glitch_alert_i] -to [get_ports {key_o[*] key_valid_o[*] dbg_en_o[*]}] \
              -path_delay max -digits 3                > $REP/sta_threat_kill_paths.rpt
report_checks -from [get_ports scan_mode_i]    -to [get_ports {key_o[*] key_valid_o[*] dbg_en_o[*]}] \
              -path_delay max -digits 3               >> $REP/sta_threat_kill_paths.rpt

# ---- anti-rollback compare into the key-load enable (critical path in synthesis)
report_checks -from [get_ports {otp_min_ver_i[*] fw_ver_i[*]}] -path_delay max -digits 3 \
                                                        > $REP/sta_rollback_compare.rpt

# ---- design-rule checks (no wire parasitics yet: pre-layout numbers)
report_check_types -max_slew -max_capacitance -max_fanout -violators > $REP/sta_drv.rpt

# ---- summary
report_worst_slack -max  > $REP/sta_summary.rpt
report_worst_slack -min >> $REP/sta_summary.rpt
report_tns              >> $REP/sta_summary.rpt
report_wns              >> $REP/sta_summary.rpt
report_worst_slack -max
report_worst_slack -min
report_tns
