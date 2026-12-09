"""Write a Liberty file containing only the cells a netlist uses.

Used to build functional Verilog models for gate-level simulation with Yosys
(`read_liberty` + `write_verilog`), which stops at cells it can't model
(clock gaters, scan flops). Restricting to the used cells avoids that.

Usage: python3 lib_subset.py <in.lib> <netlist.v> <out.lib>
"""
import re
import sys

lib_path, net_path, out_path = sys.argv[1:4]
used = set(re.findall(r"\b(sky130_fd_sc_hd__\w+)\s+\S+\s*\(", open(net_path).read()))
text = open(lib_path).read()

cell_re = re.compile(r'^[ \t]*cell\s*\(\s*"?(\w+)"?\s*\)\s*\{', re.M)
matches = list(cell_re.finditer(text))
header = text[:matches[0].start()]


def block_end(start):
    """Index just after the closing brace of the group opened at `start`."""
    depth = 0
    i = text.index("{", start)
    while True:
        c = text[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1


blocks, found = [], set()
for m in matches:
    if m.group(1) in used:
        blocks.append(text[m.start():block_end(m.start())])
        found.add(m.group(1))

missing = used - found
if missing:
    sys.exit(f"cells not in library: {sorted(missing)}")
with open(out_path, "w") as f:
    f.write(header + "\n".join(blocks) + "\n}\n")
print(f"kept {len(found)} of {len(matches)} cells")
