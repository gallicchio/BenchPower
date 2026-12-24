#!/usr/bin/env python3
"""Every expander line: what is at the other end, and which resistor holds its level while the pin is an input (after power-on, after ALLOFF_N).
Follows one series resistor to the node behind it. Uses netdump.py only.   python3 -B expander_lines.py"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import netdump
parts, nets = netdump.load()
RAILS = {"GND", "3V3", "5V", "12V"}
def other(r, n):
    a, b = parts[r]["pins"]["1"][1], parts[r]["pins"]["2"][1]
    return b if a == n else a
def describe(n, seen=()):
    out, pulls = [], []
    for r, q, fn in sorted(nets[n], key=lambda x: netdump.KEY(x[0])):
        if r in seen: continue
        if r[0] == "R" and parts[r]["value"] not in ("10k NTC",):
            o = other(r, n)
            if o in RAILS or o.startswith("QW") and o.endswith("3V3"): pulls.append("%s %s to %s" % (r, parts[r]["value"], o))
            else:
                sub, p2 = describe(o, seen + (r,))
                out.append("%s %s -> %s [%s]" % (r, parts[r]["value"], o, "; ".join(sub)))
                pulls += ["(behind %s) %s" % (r, x) for x in p2]
        else:
            out.append("%s.%s %s%s" % (r, q, fn.split("_")[0], "(%s)" % parts[r]["value"] if r[0] in "CDQ" else ""))
    return out, pulls
for u in ("U500", "U501", "U502", "U503", "U504"):
    p = parts[u]
    print("==", u, p["value"])
    for pin in sorted(p["pins"], key=netdump.PK):
        fn, n = p["pins"][pin]
        if not fn.startswith("P") or n in RAILS: continue
        o, pulls = describe(n, (u,))
        print("  %-3s %-4s %-11s pulls: %-55s | %s" % (pin, fn.split("_")[0], n, ", ".join(pulls) or "NONE", "; ".join(o)[:230]))
