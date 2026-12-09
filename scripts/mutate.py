"""Make deliberately broken copies of the SKDL RTL, to prove the assertions catch real bugs.

Usage: python3 mutate.py <path/to/skdl.sv> <output_dir>
Prints the mutant names, one per line; each is written as <output_dir>/<name>.sv
"""
import sys
from pathlib import Path

MUTANTS = {
    # Lets an image one version below the OTP floor boot: should trip a_rollback_locks
    "A_rollback_off_by_one": (
        "if (fw_ver_i < otp_min_ver_i) begin",
        "if (fw_ver_i + 8'd1 < otp_min_ver_i) begin"),
    # Leaves key_valid TRUE while debug is open: should trip a_key_dbg_mutex
    "B_key_valid_in_debug": (
        "assign key_live      = (state_q == ST_KEY_LIVE) && !threat;",
        "assign key_live      = (state_q == ST_KEY_LIVE || state_q == ST_DBG_OPEN) && !threat;"),
    # Removes the same-cycle kill on a glitch: should trip a_glitch_kills_key
    "C_no_same_cycle_kill": (
        "assign key_live      = (state_q == ST_KEY_LIVE) && !threat;",
        "assign key_live      = (state_q == ST_KEY_LIVE);"),
}

src = Path(sys.argv[1]).read_text()
out = Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
for name, (old, new) in MUTANTS.items():
    assert src.count(old) == 1, f"{name}: pattern not found exactly once"
    (out / f"{name}.sv").write_text(src.replace(old, new))
    print(name)
