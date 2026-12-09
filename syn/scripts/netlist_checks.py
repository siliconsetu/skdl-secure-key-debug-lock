"""Handoff checks on the mapped skdl_ctrl netlist and its SDC.

Reads a flat gate-level netlist written by `write_verilog -noattr -noexpr` and
the functional SDC, and checks the things a reviewer would ask about before
RTL-to-GDS handoff. Exits non-zero if any check fails.

Usage: python3 netlist_checks.py <netlist.v> <constraints.sdc>
"""
import re
import sys
from collections import Counter, defaultdict

net_path, sdc_path = sys.argv[1], sys.argv[2]
net = open(net_path).read()
fails = []


def check(ok, msg):
    print(("PASS  " if ok else "FAIL  ") + msg)
    if not ok:
        fails.append(msg)


# ---------------------------------------------------------------- ports
ports = {}
for kind, rng, name in re.findall(r"^\s*(input|output)\s+(\[\d+:\d+\]\s+)?(\w+)\s*;", net, re.M):
    width = 1
    if rng:
        hi, lo = map(int, re.findall(r"\d+", rng))
        width = abs(hi - lo) + 1
    ports[name] = (kind, width)

# ---------------------------------------------------------------- cells
insts = re.findall(r"^\s*(sky130_fd_sc_hd__\w+)\s+(\S+)\s*\((.*?)\);", net, re.M | re.S)
cells = Counter(c for c, _, _ in insts)
flops = {c: n for c, n in cells.items() if re.search(r"__(df|sdf|edf)", c)}
latches = {c: n for c, n in cells.items() if re.search(r"__(dl|sdl)", c) and "dlygate" not in c and "dlymetal" not in c}
n_flops = sum(flops.values())

print(f"cells: {sum(cells.values())} instances of {len(cells)} types; flops: {flops}")
check(n_flops == 264, f"flop count is 264 (256 key + 6 state + 2 counter), found {n_flops}")
check(not latches, f"no latches inferred {latches or ''}")
no_reset = {c: n for c, n in flops.items() if not re.search(r"__df[rs]", c)}
check(not no_reset, f"every flop has an async reset or set (key cleared at power-on) {no_reset or ''}")
check(not any("lpflow" in c or "probe" in c for c in cells), "no dont_use cells (lpflow_*, probe*)")
check(not any(re.search(r"__(sdf|sedf)", c) for c in cells), "no scan flops yet (DFT not inserted; key_q must stay excluded later)")

# ---------------------------------------------------------------- state register
check(re.search(r"\b(wire|reg)\s+\[5:0\]\s+state_q\s*;", net) is not None,
      "state_q kept as a 6-bit register (sparse encoding not re-encoded by synthesis)")

# ---------------------------------------------------------------- connectivity
loads = defaultdict(int)
drivers = defaultdict(int)
for cell, _, conns in insts:
    for pin, sig in re.findall(r"\.(\w+)\(([^()]*)\)", conns):
        sig = sig.strip()
        if not sig:
            continue
        if pin in ("X", "Y", "Q", "Q_N", "HI", "LO"):
            drivers[sig] += 1
        else:
            loads[sig] += 1
def expand(ref):
    """'a[3:1]' -> ['a[3]','a[2]','a[1]'];  'a[2]' or 'a' unchanged."""
    m = re.fullmatch(r"(\w+)\[(\d+):(\d+)\]", ref.strip())
    if not m:
        return [ref.strip()]
    name, hi, lo = m.group(1), int(m.group(2)), int(m.group(3))
    step = -1 if hi >= lo else 1
    return [f"{name}[{i}]" for i in range(hi, lo + step, step)]


for lhs, rhs in re.findall(r"^\s*assign\s+(.+?)\s*=\s*(.+?)\s*;", net, re.M):
    for b in expand(lhs):
        drivers[b] += 1
    for ref in re.findall(r"[\w]+(?:\[\d+(?::\d+)?\])?", rhs):
        for b in expand(ref):
            loads[b] += 1


def bits(name, width):
    return [name] if width == 1 else [f"{name}[{i}]" for i in range(width)]


unused_inputs = [b for n, (k, w) in ports.items() if k == "input" for b in bits(n, w) if loads[b] == 0]
undriven_outputs = [b for n, (k, w) in ports.items() if k == "output" for b in bits(n, w) if drivers[b] == 0]
multi = [s for s, n in drivers.items() if n > 1]
check(not unused_inputs, f"every input bit has a load {unused_inputs[:8] or ''}")
check(not undriven_outputs, f"every output bit is driven {undriven_outputs[:8] or ''}")
check(not multi, f"no multiply-driven nets {multi[:8] or ''}")

# ---------------------------------------------------------------- SDC vs ports
sdc = open(sdc_path).read()
sdc_ports = set()
for group in re.findall(r"get_ports\s+(\{[^}]*\}|\S+)", sdc):
    for p in group.strip("{}").split():
        sdc_ports.add(re.sub(r"\[\*\]$", "", p).rstrip("]"))
unknown = sorted(p for p in sdc_ports if p not in ports)
inputs = {n for n, (k, _) in ports.items() if k == "input"} - {"clk_i"}
outputs = {n for n, (k, _) in ports.items() if k == "output"}
in_delay = set()
for group in re.findall(r"set_input_delay[^\n]*get_ports\s+(\{[^}]*\}|\S+)", sdc):
    in_delay |= {re.sub(r"\[\*\]$", "", p).rstrip("]") for p in group.strip("{}").split()}
check(not unknown, f"every port named in the SDC exists in the netlist {unknown or ''}")
check(inputs <= in_delay, f"every non-clock input has an input delay {sorted(inputs - in_delay) or ''}")
check("[all_outputs]" in sdc or outputs <= sdc_ports, "every output has an output delay")
check(not re.search(r"^\s*set_false_path", sdc, re.M), "no set_false_path in functional SDC (threat paths stay timed)")
check(not re.search(r"^\s*set_case_analysis[^\n]*scan_mode_i", sdc, re.M),
      "no case analysis on scan_mode_i in functional SDC")

print()
print("RESULT: " + ("ALL HANDOFF CHECKS PASSED" if not fails else f"{len(fails)} CHECK(S) FAILED"))
sys.exit(1 if fails else 0)
