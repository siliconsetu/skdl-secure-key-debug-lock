#!/usr/bin/env bash
# =============================================================================
# RTL-to-GDS handoff checks for skdl_ctrl, open-source tools only.
#
#   bash syn/run_handoff_checks.sh
#
# Needs: verilator 5.x, iverilog 12.x, yosys 0.33+, python3, curl.
# Optional: OpenSTA (`sta`) or OpenROAD (`openroad`) for static timing.
# Library: sky130_fd_sc_hd tt_025C_1v80 (downloaded if LIB is not set).
#
# Steps
#   1  Lint (Verilator -Wall with documented waivers)
#   2  Elaboration + structural check (Yosys)
#   3  Synthesis, default settings  -> shows the FSM re-encoding risk
#   4  Synthesis, protected         -> sparse FSM kept
#   5  Gate-level sim of both generic netlists (regression + fault injection)
#   6  Mapping to sky130 HD (dont_use cells excluded) + area + ABC timing estimate
#   7  Gate-level sim of the sky130 netlist
#   8  Formal equivalence RTL vs sky130 netlist (Yosys equiv_*)
#   9  Netlist + SDC handoff checks
#  10  Static timing with the functional SDC (if sta/openroad is installed)
# =============================================================================
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
B="$ROOT/build/syn"; R="$B/reports"
mkdir -p "$B/pdk" "$R"
cd "$B"

RTL="$ROOT/rtl/skdl.sv"
TB="$ROOT/tb/tb_skdl.sv"
TBF="$ROOT/syn/gls/tb_netlist_faults.sv"
SDC="$ROOT/syn/constraints/skdl_func.sdc"
S="$ROOT/syn/scripts"
CLK_PS=10000                                  # 100 MHz, matches skdl_func.sdc
LIB_URL="https://raw.githubusercontent.com/The-OpenROAD-Project/OpenROAD-flow-scripts/master/flow/platforms/sky130hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
SIMCELLS="$( (yosys-config --datdir 2>/dev/null || echo /usr/share/yosys) | tr -d '\n')/simcells.v"

declare -a SUMMARY
step() { echo; echo "=== $1"; }
note() { SUMMARY+=("$1"); echo "$1"; }

# ----------------------------------------------------------------------------- 1
step "1  Lint"
if verilator --lint-only -Wall --top-module skdl_ctrl "$ROOT/syn/lint/skdl_waivers.vlt" "$RTL" > "$R/01_lint.rpt" 2>&1
then note "Lint (Verilator -Wall, 2 documented waivers): clean"
else note "Lint: ISSUES, see 01_lint.rpt"; fi

# ----------------------------------------------------------------------------- 2
step "2  Elaboration"
python3 "$S/prep_rtl_for_yosys.py" "$RTL" skdl_yosys.sv
awk '/^package skdl_pkg/,/^endpackage/' "$RTL" > skdl_pkg.sv
if yosys -p "read_verilog -sv skdl_yosys.sv; hierarchy -check -top skdl_ctrl; proc; check -assert; stat" \
     > "$R/02_elab.log" 2>&1
then note "Elaboration + check -assert (undriven, multi-driven, loops): clean"
else note "Elaboration: FAILED, see 02_elab.log"; fi

# ----------------------------------------------------------------------------- 3/4
step "3/4  Generic synthesis: default vs protected FSM"
yosys -p "read_verilog -sv skdl_yosys.sv; synth -top skdl_ctrl; stat; write_verilog -noattr net_default.v" \
  > "$R/03_synth_default.log" 2>&1
yosys -p "read_verilog -sv skdl_yosys.sv; hierarchy -check -top skdl_ctrl; \
          setattr -set fsm_encoding \"none\" w:state_q; \
          synth -top skdl_ctrl; stat; write_verilog -noattr net_protected.v" \
  > "$R/04_synth_protected.log" 2>&1
if grep -q "mapping auto encoding to .one-hot" "$R/03_synth_default.log"
then note "Default synthesis RE-ENCODED state_q to one-hot (sparse encoding lost)"; fi
grep -q "Found FSM state register" "$R/04_synth_protected.log" \
  && note "Protected synthesis: FSM still extracted (CHECK)" \
  || note "Protected synthesis: state_q left as written (6-bit sparse)"

# ----------------------------------------------------------------------------- 5
step "5  Gate-level simulation of generic netlists"
W_DEF=$(grep -oE "reg \[([0-9]+):0\] state_q" net_default.v | grep -oE "[0-9]+" | head -1); W_DEF=$((W_DEF + 1))
for n in protected default; do
  iverilog -g2012 -DGLS -o gls_$n skdl_pkg.sv net_$n.v "$SIMCELLS" "$TB" 2>/dev/null
  vvp -n gls_$n > "$R/05_gls_$n.log" 2>&1
  w=6; [ $n = default ] && w=$W_DEF
  iverilog -g2012 -DSTATE_W=$w -o flt_$n skdl_pkg.sv net_$n.v "$SIMCELLS" "$TBF" 2>/dev/null
  vvp -n flt_$n > "$R/05_faults_$n.log" 2>&1
  note "GLS $n: $(grep -h 'RESULT' "$R/05_gls_$n.log") | $(grep -h 'SUMMARY' "$R/05_faults_$n.log" | sed 's/SUMMARY //')"
done

# ----------------------------------------------------------------------------- 6
step "6  Mapping to sky130_fd_sc_hd"
LIB="${LIB:-$B/pdk/sky130_fd_sc_hd__tt_025C_1v80.lib}"
[ -f "$LIB" ] || curl -sSfL -o "$LIB" "$LIB_URL"
python3 "$S/mark_dont_use.py" "$LIB" "$B/pdk/hd_tt_dont_use.lib" | cut -c1-80
DLIB="$B/pdk/hd_tt_dont_use.lib"
ABC_SCRIPT='+strash;ifraig;scorr;dc2;dretime;strash;&get,-n;&dch,-f;&nf,{D};&put;buffer,-p;upsize,{D};dnsize,{D};stime,-p'
yosys -p "read_liberty -lib $DLIB; read_verilog -sv skdl_yosys.sv; hierarchy -check -top skdl_ctrl; \
          setattr -set fsm_encoding \"none\" w:state_q; synth -top skdl_ctrl -flatten; \
          dfflibmap -liberty $DLIB; abc -liberty $DLIB -D $CLK_PS -script $ABC_SCRIPT; opt_clean -purge; \
          hilomap -hicell sky130_fd_sc_hd__conb_1 HI -locell sky130_fd_sc_hd__conb_1 LO; setundef -zero; \
          check -assert; tee -o $R/06_area.rpt stat -liberty $DLIB; write_verilog -noattr -noexpr skdl_sky130.v" \
  > "$R/06_synth_sky130.log" 2>&1 && note "sky130 mapping: clean ($(grep -m1 'Chip area' "$R/06_area.rpt" | sed 's/.*: //') um^2 cell area)" \
  || note "sky130 mapping: FAILED, see 06_synth_sky130.log"
grep -E "ABC: (Path|Start-point)" "$R/06_synth_sky130.log" > "$R/06_abc_critical_path.rpt"
note "ABC delay estimate (no wires, no IO delays): $(grep -oE 'Df *= *[0-9.]+' "$R/06_abc_critical_path.rpt" | tail -1 | grep -oE '[0-9.]+') ps"

# ----------------------------------------------------------------------------- 7
step "7  Gate-level simulation of the sky130 netlist"
python3 "$S/lib_subset.py" "$DLIB" skdl_sky130.v used_cells.lib
yosys -q -p "read_liberty used_cells.lib; write_verilog -noattr sky130_cell_models.v"
iverilog -g2012 -DGLS -o gls_sky skdl_pkg.sv skdl_sky130.v sky130_cell_models.v "$TB" 2>/dev/null
vvp -n gls_sky > "$R/07_gls_sky130.log" 2>&1
iverilog -g2012 -DSTATE_W=6 -o flt_sky skdl_pkg.sv skdl_sky130.v sky130_cell_models.v "$TBF" 2>/dev/null
vvp -n flt_sky > "$R/07_faults_sky130.log" 2>&1
note "GLS sky130: $(grep -h 'RESULT' "$R/07_gls_sky130.log") | $(grep -h 'SUMMARY' "$R/07_faults_sky130.log" | sed 's/SUMMARY //')"

# ----------------------------------------------------------------------------- 8
step "8  Equivalence RTL vs sky130 netlist"
cat > lec.ys <<EOF
read_verilog -sv skdl_yosys.sv
hierarchy -top skdl_ctrl
proc; opt_clean
rename skdl_ctrl gold
design -stash gold
read_verilog sky130_cell_models.v
read_verilog skdl_sky130.v
hierarchy -top skdl_ctrl
proc; flatten; opt_clean
rename skdl_ctrl gate
design -stash gate
design -copy-from gold -as gold gold
design -copy-from gate -as gate gate
equiv_make gold gate equiv
hierarchy -top equiv
async2sync
equiv_simple -seq 5
equiv_induct -seq 5
tee -o $R/08_lec_status.rpt equiv_status -assert
EOF
yosys lec.ys > "$R/08_lec.log" 2>&1 \
  && note "LEC: $(grep -E 'are proven' "$R/08_lec_status.rpt" | sed 's/^ *//')" \
  || note "LEC: NOT PROVEN, see 08_lec.log"

# ----------------------------------------------------------------------------- 9
step "9  Netlist and SDC checks"
python3 "$S/netlist_checks.py" skdl_sky130.v "$SDC" > "$R/09_handoff_checks.rpt" 2>&1
note "Handoff checks: $(grep RESULT "$R/09_handoff_checks.rpt" | sed 's/RESULT: //')"

# ----------------------------------------------------------------------------- 10
step "10 Static timing"
if command -v sta >/dev/null;           then sta -exit "$ROOT/syn/sta/run_sta.tcl" > "$R/10_sta.log" 2>&1; note "STA: see 10_sta.log and sta_*.rpt"
elif command -v openroad >/dev/null;    then openroad -exit "$ROOT/syn/sta/run_sta.tcl" > "$R/10_sta.log" 2>&1; note "STA (openroad): see 10_sta.log and sta_*.rpt"
else note "STA: skipped, OpenSTA/OpenROAD not installed (run: sta -exit syn/sta/run_sta.tcl)"; fi

# ----------------------------------------------------------------------------- summary
echo; echo "================ HANDOFF SUMMARY ================"
printf '%s\n' "${SUMMARY[@]}" | tee "$R/00_summary.rpt"
echo "Reports: $R"
