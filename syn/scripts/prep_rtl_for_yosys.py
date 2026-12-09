"""Make a Yosys-0.3x-readable copy of rtl/skdl.sv. The handoff RTL is not modified.

Yosys 0.33's built-in SystemVerilog reader does not accept a package import in
the module header (`module m import pkg::*; #(...)`) or at file scope. This
script writes a copy that drops the import and qualifies each package name
(`skdl_pkg::mubi4_t`, ...). The meaning is identical; the equivalence check
in run_handoff_checks.sh proves the gate netlist against the original RTL
semantics anyway.

If your Yosys has the slang frontend (yosys-slang), or you use sv2v or a
commercial tool, skip this step and read rtl/skdl.sv directly.

Usage: python3 prep_rtl_for_yosys.py <rtl/skdl.sv> <out.sv>
"""
import re
import sys

src = open(sys.argv[1]).read()
pkg_end = src.index("endpackage") + len("endpackage")
pkg, body = src[:pkg_end], src[pkg_end:]

header = "module skdl_ctrl\n  import skdl_pkg::*;\n#("
if body.count(header) != 1:
    sys.exit("module header not found exactly once; update prep_rtl_for_yosys.py")
body = body.replace(header, "module skdl_ctrl\n#(")

names = re.findall(r"^\s*(?:typedef\s+logic\s*\[[^\]]+\]\s*|localparam\s+\w+\s+)(\w+)", pkg, re.M)
for n in names:
    body = re.sub(r"(?<![\w:])" + n + r"\b", "skdl_pkg::" + n, body)

open(sys.argv[2], "w").write(pkg + body)
print(f"qualified {len(names)} package names: {', '.join(names)}")
