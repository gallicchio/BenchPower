#!/usr/bin/env python3
"""cells.py - the twenty power cells and the 22 INA226 from KiCad's netlist, with no project code.
    python3 -B cells.py fuses     every fuse: what is on each pin (values), to compare all of one kind
    python3 -B cells.py ina       every INA226: straps, address, bus, shunt, what ALERT goes to
    python3 -B cells.py bus       every chip on each I2C bus net with its address straps
"""
import os, sys, re, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.dont_write_bytecode = True
import netdump
parts, nets = netdump.load()
KEY = netdump.KEY
POWER = {"GND", "3V3", "5V", "12V"}

def on(net, but=()):
    if net in POWER: return net
    return net + "{" + " ".join("%s.%s%s" % (r, q, "(%s)" % parts[r]["value"] if r[0] in "RCLDFQ" else "") for r, q, _ in sorted(nets[net], key=lambda x: KEY(x[0])) if r not in but) + "}"

def other(ref, net):
    """the net on the other pin of a two-pin part"""
    p = parts[ref]["pins"]
    o = [n for q, (f, n) in p.items() if n != net]
    return o[0] if o else net

# INA226 address table, data sheet SBOS547B table 7-2 (A1, A0) -> address; checked against the page picture
STRAP = ["GND", "VS", "SDA", "SCL"]
def ina_addr(a1, a0):
    return 0x40 + 4 * STRAP.index(a1) + STRAP.index(a0)

def strap(net):
    if net == "GND": return "GND"
    if net == "3V3": return "VS"
    if net.endswith("_SDA"): return "SDA"
    if net.endswith("_SCL"): return "SCL"
    return "?" + net

if sys.argv[1] == "fuses":
    for r in sorted([r for r in parts if parts[r]["value"] == "TPS259474L"], key=KEY):
        p = parts[r]["pins"]
        print(r, parts[r]["lcsc"])
        for pin in sorted(p, key=netdump.PK):
            fn, net = p[pin]
            print("   %-3s %-10s %s" % (pin, fn, on(net, (r,))))
elif sys.argv[1] == "ina":
    for r in sorted([r for r in parts if parts[r]["value"] == "INA226"], key=KEY):
        p = {fn.split("_")[0]: net for q, (fn, net) in parts[r]["pins"].items()}
        a1, a0 = strap(p["A1"]), strap(p["A0"])
        bus = p["SDA"].replace("_SDA", "")
        assert p["SCL"] == bus + "_SCL", (r, p)
        sh = [x for x, q, _ in nets[p["IN+"]] if x[0] == "R" and other(x, p["IN+"]) == p["IN-"]]
        print("%-6s bus %-5s A1=%-3s A0=%-3s addr 0x%02X  VS=%s GND=%s  IN+=%s IN-=%s VBUS=%s shunt=%s  ALERT=%s" % (
            r, bus, a1, a0, ina_addr(a1, a0), p["VS"], p["GND"], p["IN+"], p["IN-"], p["VBUS"],
            ",".join("%s(%s)" % (s, parts[s]["value"]) for s in sh), on(p["ALERT"], (r,))))
elif sys.argv[1] == "bus":
    for n in sorted(nets):
        if n.endswith("_SDA") and "I2C" in n:
            print(n)
            for r, q, fn in sorted(nets[n], key=lambda x: KEY(x[0])):
                print("    %-7s %-4s %-8s %s" % (r, q, fn, parts[r]["value"]))
