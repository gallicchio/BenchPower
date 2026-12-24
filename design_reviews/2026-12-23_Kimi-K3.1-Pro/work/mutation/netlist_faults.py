#!/usr/bin/env python3
import os
import sys
from pathlib import Path

P = Path(__file__).resolve().parent / "project"
os.chdir(P)
sys.path.insert(0, str(P / "firmware" / "emu"))
import netlist as NL
import walk

good = walk.answers()
print("baseline answers:", len(good), "records")
faults = [
    ("enable_swap", NL.Netlist().swap("U3100.4", "U3200.4")),
    ("diode_reverse", NL.Netlist().swap("D1500.1", "D1500.3")),
    ("shunt_halved", NL.Netlist().change("R1105", "10m")),
]
failed = False
for name, netlist in faults:
    diff = walk.differ(good, walk.answers(netlist))
    print(name + ":", diff or "NOT DETECTED")
    if diff is None:
        failed = True
raise SystemExit(1 if failed else 0)
