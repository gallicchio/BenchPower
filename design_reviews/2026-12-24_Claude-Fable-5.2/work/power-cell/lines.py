#!/usr/bin/env python3
"""lines.py - the firmware's expander lines (firmware/src/board_tables.h, enum L_*) against the netlist:
line n is expander U500+n//16, pin P(n%16//8)(n%8); the net on that pin must carry the line's name.
    python3 -B lines.py
"""
import os, sys, re
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import netdump
parts, nets = netdump.load()
h = open(os.path.join(HERE, "..", "..", "..", "..", "firmware", "src", "board_tables.h")).read()
bad = n = 0
for name, v in re.findall(r"\bL_(\w+) = (\d+),", h):
    v = int(v); u = "U%d" % (500 + v // 16); pin = "P%d%d" % (v % 16 // 8, v % 8)
    net = [nt for q, (fn, nt) in parts[u]["pins"].items() if fn.split("_")[0] == pin]
    n += 1
    if net != [name]:
        bad += 1; print("line %d %s: %s %s carries %s" % (v, name, u, pin, net))
print(n, "lines,", bad, "differ")
