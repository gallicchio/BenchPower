#!/usr/bin/env python3
"""off.py - "off with no firmware", walked through the netlist: from each part's enable pin back to its expander pin.
For every enable it prints the pull (resistor and the rail it ends on), the series resistor, the expander pin, and everything
else on the two nets; then it checks the pattern and prints every deviation.
    python3 -B off.py
"""
import os, sys, re
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import netdump
parts, nets = netdump.load()
KEY = netdump.KEY
RAILS = ("GND", "3V3", "5V", "12V")
EXP = ("TCA6416A", "TCA9539")

def pin_net(ref, name):
    return [n for q, (f, n) in parts[ref]["pins"].items() if f.split("_")[0] == name][0]

def other(ref, net):
    o = [n for q, (f, n) in parts[ref]["pins"].items() if n != net]
    return o[0] if o else net

def walk(net):
    """what is on an enable's net: pulls to rails, series resistors to other nets, expander pins, the rest"""
    pulls, series, exp, rest = [], [], [], []
    for r, q, f in sorted(nets[net], key=lambda x: KEY(x[0])):
        v = parts[r]["value"]
        if r[0] == "R":
            o = other(r, net)
            (pulls if o in RAILS else series).append((r, v, o))
        elif v in EXP:
            exp.append("%s.%s" % (r, f.split("_")[0]))
        else:
            rest.append("%s.%s(%s)" % (r, f.split("_")[0] or q, v))
    return pulls, series, exp, rest

def line(what, ref, pinname, want_pull):
    net = pin_net(ref, pinname)
    pulls, series, exp, rest = walk(net)
    rest = [x for x in rest if not x.startswith(ref + ".")]
    far = []
    for r, v, o in series:
        p2, s2, e2, r2 = walk(o)
        far.append("%s %s -> %s: %s%s" % (r, v, o, " ".join(e2) or "NO EXPANDER", (" also " + " ".join(r2 + ["%s %s to %s" % x for x in p2])) if (r2 or p2) else ""))
    pull = " ".join("%s %s to %s" % x for x in pulls) or "NO PULL"
    ok = len(pulls) == 1 and pulls[0][2] == want_pull and (len(exp) + len(series) == 1)
    print("%-3s %-22s %-6s %-10s %-22s %-10s %-44s %s" % ("" if ok else "!!", what, ref, net, pull, " ".join(exp), "; ".join(far), " ".join(rest)))

print("fuses: EN/UVLO, pin 1")
for r in sorted([r for r in parts if parts[r]["value"] == "TPS259474L"], key=KEY): line("fuse " + pin_net(r, "IN") + "->" + pin_net(r, "OUT"), r, "EN", "GND")
print("converters: EN/UVLO, pin 4")
for r in sorted([r for r in parts if parts[r]["value"] == "TPS55288"], key=KEY): line("converter", r, "EN", "GND")
print("unlock transistors: gate")
for r in sorted([r for r in parts if parts[r]["value"] == "2N7002" and pin_net(r, "G").startswith("UNLOCK")], key=KEY): line("unlock, drain " + pin_net(r, "D"), r, "G", "GND")
print("Qwiic switches: EN, pin 3 (high is on)")
for r in sorted([r for r in parts if parts[r]["value"] == "TPS2553"], key=KEY): line("Qwiic", r, "EN", "GND")
print("USB data switches: OE, ball B4 (low is on)")
for r in sorted([r for r in parts if parts[r]["value"] == "TS5USBC402"], key=KEY): line("data switch", r, "OE", "3V3")
print("contacts: the photo-relay's LED, anode pin 1 (cathode on %s)" % pin_net("U700", "K"))
for r in sorted([r for r in parts if parts[r]["value"] == "GAQY212GS"], key=KEY):
    net = pin_net(r, "A"); pulls, series, exp, rest = walk(net)
    far = ["%s %s -> %s: %s" % (x, v, o, " ".join(walk(o)[2]) + (" also " + str(walk(o)[0] + walk(o)[3]) if walk(o)[0] or [y for y in walk(o)[3]] else "")) for x, v, o in series]
    print("    %-22s %-6s %-10s %-22s %s  cathode %s" % ("contact", r, net, " ".join("%s %s to %s" % x for x in pulls) or "no pull (LED)", "; ".join(far), pin_net(r, "K")))
print("ALLOFF_N:", " ".join("%s.%s%s" % (r, q, "(%s)" % parts[r]["value"] if r[0] in "RC" else "") for r, q, f in sorted(nets["ALLOFF_N"], key=lambda x: KEY(x[0]))), "| R313 other end:", other("R313", "ALLOFF_N"), "| C318 other end:", other("C318", "ALLOFF_N"))
