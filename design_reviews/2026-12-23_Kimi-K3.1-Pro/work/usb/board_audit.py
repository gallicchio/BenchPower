#!/usr/bin/env python3
"""Small read-only measurements from the reviewed KiCad PCB."""
import collections
import math
import os
import re

ROOT = os.path.join(os.path.dirname(__file__), "project")
TEXT = open(os.path.join(ROOT, "hardware/BenchPower.kicad_pcb"), encoding="utf-8").read()
NET = {int(n): name for n, name in re.findall(r'^\s*\(net (\d+) "([^"]*)"\)', TEXT, re.M)}
AT = {}
for chunk in TEXT.split("\n\t(footprint ")[1:]:
    head = chunk[:1500]
    kind = re.match(r'"([^"]+)"', chunk)
    at = re.search(r'\(at ([^)]+)\)', head)
    ref = re.search(r'\(property "Reference" "([^"]+)"', head)
    if kind and at and ref:
        AT[ref.group(1)] = (kind.group(1), at.group(1))
LENGTH = collections.defaultdict(float)
SEGS = collections.defaultdict(int)
for chunk in TEXT.split("(segment")[1:]:
    m = re.search(r'\(start ([\d.-]+) ([\d.-]+)\)\s+\(end ([\d.-]+) ([\d.-]+)\)', chunk[:1000])
    n = re.search(r'\(net "([^"]+)"\)', chunk[:1000])
    if not m or not n:
        continue
    x1, y1, x2, y2 = map(float, m.groups())
    name = n.group(1)
    LENGTH[name] += math.hypot(x2-x1, y2-y1)
    SEGS[name] += 1


def main():
    print("PLACEMENT (KiCad page coordinates; board coordinates subtract 50,30 mm)")
    for ref in ("U100", "U120", "U140", "U160", "U180", "U300", "U350", "U400", "L300", "L350", "L400", "J100", "J1500", "J1600", "J1700", "J1800", "D530", "D531"):
        print(ref, AT.get(ref))
    print("\nTRACK LENGTHS (sum of segments, not arcs/vias; longer leg of pair)")
    links = {"PC": "PC", "H0_UP": "H0_UP", "HS_UP": "HS_UP", "HA_UP": "HA_UP", "HC_UP": "HC_UP", "MCU": "MCU", "PRB1": "PRB1", "PRB2": "PRB2"}
    links.update({f"HD{n}": f"HD{n}" for n in range(1, 9)})
    links.update({f"J{n}": f"J{n}" for n in range(1, 9)})
    for name, base in links.items():
        p, m = LENGTH[base+"_DP"], LENGTH[base+"_DM"]
        print(f"{name:6} DP {p:8.3f} mm ({SEGS[base+'_DP']:3} seg), DM {m:8.3f} mm ({SEGS[base+'_DM']:3} seg), longer {max(p,m):8.3f}")
    print("\nHUB-TO-JACK TOTAL (HDn + Jn longer legs)")
    for n in range(1, 9):
        a = max(LENGTH[f"HD{n}_DP"], LENGTH[f"HD{n}_DM"])
        b = max(LENGTH[f"J{n}_DP"], LENGTH[f"J{n}_DM"])
        print(f"USB{n}: {a+b:.3f} mm = {a:.3f} + {b:.3f}")


if __name__ == "__main__":
    main()
