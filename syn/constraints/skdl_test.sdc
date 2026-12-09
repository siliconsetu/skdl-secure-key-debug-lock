# =============================================================================
# skdl_ctrl : test-mode (scan shift / capture) constraints, TEMPLATE
#
# Use only for the scan mode of a TEST_UNLOCKED part on the tester. The DFT
# tool will add scan_en / scan_in / scan_out ports when it stitches chains;
# extend this file with them after DFT insertion.
#
# In this mode scan_mode_i is tied high, so case analysis is correct here,
# unlike in skdl_func.sdc where it must never be used.
# =============================================================================

set SCAN_PERIOD 50.0                     ;# 20 MHz tester shift clock

create_clock -name scan_clk -period $SCAN_PERIOD [get_ports clk_i]
set_clock_uncertainty -setup 0.5 [get_clocks scan_clk]
set_clock_uncertainty -hold  0.1 [get_clocks scan_clk]

set_case_analysis 1 [get_ports scan_mode_i]

set_input_delay  [expr {0.2 * $SCAN_PERIOD}] -clock scan_clk [get_ports rst_ni]
set_output_delay [expr {0.2 * $SCAN_PERIOD}] -clock scan_clk [all_outputs]

# DFT reminder: key_q[255:0] must NOT be stitched into any chain
# (see syn/dft_exclusions.txt). Check the post-DFT netlist, not just this file.
