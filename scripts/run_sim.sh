#!/usr/bin/env bash
# Run the full SKDL regression with open-source tools.
#   Needs: verilator (5.x) and iverilog (12.x), plus python3 for the mutation check.
#   Ubuntu / Debian:  sudo apt install verilator iverilog
# Usage (from anywhere):  bash scripts/run_sim.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BUILD="$ROOT/build"
mkdir -p "$BUILD"
cd "$BUILD"

RTL="$ROOT/rtl/skdl.sv"
TB="$ROOT/tb/tb_skdl.sv"
VFLAGS=(--binary --timing --assert -DSKDL_ASSERT --timescale 1ns/1ps
        -Wno-fatal -Wno-lint -Wno-style -Wno-ENUMVALUE --top-module tb_skdl)

echo "=== Verilator: full regression with SVA assertions ==="
verilator "${VFLAGS[@]}" --trace --Mdir obj_main "$RTL" "$TB" -o vsim >/dev/null
./obj_main/vsim | tee verilator_run.log | grep -v '^PASS'

echo "=== Verilator: showcase scenarios -> build/skdl_showcase.vcd (open in GTKWave) ==="
./obj_main/vsim +showcase | tee showcase.log

echo "=== Icarus Verilog: same testbench (Icarus has no concurrent SVA) ==="
iverilog -g2012 -o isim "$RTL" "$TB"
vvp -n isim | tee icarus_run.log | grep -v '^PASS'

echo "=== Mutation check: each deliberately broken RTL copy should trip an assertion ==="
for m in $(python3 "$ROOT/scripts/mutate.py" "$RTL" "$BUILD/mut"); do
  verilator "${VFLAGS[@]}" --Mdir "mut/obj_$m" "mut/$m.sv" "$TB" -o vsim >/dev/null
  echo "--- $m"
  # vsim aborts on the first failed assertion; that abort is the expected result here
  ( ./"mut/obj_$m"/vsim 2>&1 || true ) 2>/dev/null | grep -m1 -E "Assertion failed|RESULT" || true
done
