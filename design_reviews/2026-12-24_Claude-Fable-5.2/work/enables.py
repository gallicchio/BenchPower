#!/usr/bin/env python3
"""Every expander line: what holds it while the expander's pin is an input (after power-up, after RESET), followed through one series resistor."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import netdump
parts, nets = netdump.load()
RAIL = ("GND", "3V3", "5V", "12V")
def pulls(net, seen):
    out = []
    for r, pin, fn in nets[net]:
        if (r, pin) in seen: continue
        p = parts[r]
        if r[0] == "R":
            other = [n for q, (f, n) in p["pins"].items() if q != pin][0]
            if other in RAIL: out.append("%s %s to %s" % (r, p["value"], other))
            else:
                seen2 = seen | {(r, pin)} | {(r, q) for q in p["pins"]}
                sub = pulls(other, seen2)
                out.append("%s %s -> %s [%s]" % (r, p["value"], other, "; ".join(sub)))
        else:
            out.append("%s.%s %s%s" % (r, pin, p["value"], "(" + fn + ")" if fn else ""))
    return out
for u in ("U500", "U501", "U502", "U503", "U504"):
    p = parts[u]
    print("==", u, p["value"])
    for pin in sorted(p["pins"], key=netdump.PK):
        fn, net = p["pins"][pin]
        if not re.match(r"P[01]\d|P\d\d|IO", fn or ""): 
            if net not in RAIL: print("   %-3s %-10s %-12s %s" % (pin, fn, net, " ".join("%s.%s" % (r, q) for r, q, _ in nets[net] if r != u)[:120]))
            else: print("   %-3s %-10s %s" % (pin, fn, net))
            continue
        print("   %-3s %-10s %-12s %s" % (pin, fn, net, " | ".join(pulls(net, {(u, pin)}))[:230]))
