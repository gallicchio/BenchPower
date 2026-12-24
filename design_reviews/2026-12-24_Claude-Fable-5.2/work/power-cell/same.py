#!/usr/bin/env python3
"""same.py - are all the blocks of one kind the same? A block is every part whose reference lies in one hundred (R1100..R1199).
Each part becomes (reference less the block's base, value, footprint, order code, its pins' nets); a net's name has the block's
own number replaced by '#'. Blocks of a kind are compared with the first; every difference is printed.
    python3 -B same.py
"""
import os, sys, re, collections
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import netdump
parts, nets = netdump.load()
KINDS = {"USB-A": ([1100, 1200, 1300, 1400], "1234"), "USB-C": ([1500, 1600, 1700, 1800], "5678"),
         "12 V": ([2100, 2200, 2300, 2400, 2500, 2600, 2700, 2800], "12345678"), "supply": ([3100, 3200, 3300, 3400], "1234")}

def block(base, n, kind):
    out = {}
    for r, p in parts.items():
        m = re.match(r"([A-Z]+)(\d+)$", r)
        if not m or not base <= int(m.group(2)) < base + 100: continue
        pins = {}
        for q, (fn, net) in p["pins"].items():
            x = net
            x = re.sub(r"unconnected-\(\w+?%d(\d\d)-(.*)\)" % (base // 100), r"nc-\1-\2", x)
            if kind == "USB-C":
                sup = str("5678".index(n) + 1)
                x = re.sub(r"^SUP%s$" % sup, "SUP#", x)
            x = re.sub(r"(?<![0-9])%s(?![0-9])" % n, "#", x) if not x.startswith(("I2C", "3V3", "5V", "12V", "LED_")) else x
            x = re.sub(r"^LED_\d+$", "LED_n", x)
            x = re.sub(r"^I2C[AB]_", "I2Cx_", x)
            pins[q] = x
        out["%s+%d" % (m.group(1), int(m.group(2)) - base)] = (p["value"], p["footprint"], p["lcsc"], tuple(sorted(pins.items())))
    return out

for kind, (bases, ns) in KINDS.items():
    first = block(bases[0], ns[0], kind)
    print("%s: %d parts in block %d" % (kind, len(first), bases[0]))
    for b, n in zip(bases[1:], ns[1:]):
        this = block(b, n, kind)
        for k in sorted(set(first) | set(this)):
            if first.get(k) != this.get(k):
                a, c = first.get(k), this.get(k)
                if a and c and a[:3] == c[:3]:
                    d = [(q, x, dict(c[3]).get(q)) for q, x in a[3] if dict(c[3]).get(q) != x]
                    print("   block %d %s: pins differ %s" % (b, k, d))
                else:
                    print("   block %d %s: %s  ->  %s" % (b, k, a and a[:3], c and c[:3]))
