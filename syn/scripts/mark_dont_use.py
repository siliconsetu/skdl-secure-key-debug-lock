"""Write a copy of a Liberty file with `dont_use : true;` added to matching cells.

Synthesis (ABC) and most P&R tools skip cells marked dont_use. We use it to keep
special-purpose cells out of ordinary logic:
  * sky130_fd_sc_hd__lpflow_*  power-domain cells (isolation, keep-alive, bleeders)
  * sky130_fd_sc_hd__probe*     probe cells

Usage: python3 mark_dont_use.py <in.lib> <out.lib> [glob ...]
"""
import fnmatch
import re
import sys

DEFAULT_PATTERNS = ["sky130_fd_sc_hd__lpflow_*", "sky130_fd_sc_hd__probe*"]

src, dst = sys.argv[1], sys.argv[2]
patterns = sys.argv[3:] or DEFAULT_PATTERNS
cell_re = re.compile(r'^(\s*)cell\s*\(\s*"?([A-Za-z0-9_]+)"?\s*\)\s*\{\s*$')

marked = []
with open(src) as fin, open(dst, "w") as fout:
    for line in fin:
        fout.write(line)
        m = cell_re.match(line)
        if m and any(fnmatch.fnmatch(m.group(2), p) for p in patterns):
            fout.write(f"{m.group(1)}    dont_use : true;\n")
            marked.append(m.group(2))

print(f"marked {len(marked)} cells dont_use: {', '.join(sorted(marked))}")
