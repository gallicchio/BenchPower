#!/usr/bin/env python3
"""same.py - are supplies 2 to 4 (and USB-C ports 6 to 8) wired as supply 1 (port 5)?  Reads KiCad's netlist through ../netdump.py only.
Every part 31xx is compared with 3n xx pin by pin after the nets' names are mapped (S1_ -> Sn_, SUP1 -> SUPn, ...). Prints what differs."""
import os, re, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import netdump
parts, nets = netdump.load()

def norm(net, n, port):
    net = re.sub(r"^S%d_" % n, "S#_", net)
    net = re.sub(r"^(SUP|ENA_S|EN_SUP|LED_)%d$" % n, r"\1#", net) if not net.startswith("LED_") else "LED_#"
    for pat in (r"^(VBUS|VBSW|UNLOCK|TRIP|EN_USB|EN_PSV|ENA_U|ENA_V|OV_U|OV_V|DVDT_U|DVDT_V|ILM_U|ILM_V|ITIM_U|ITIM_V|J|HD|CC|SWAP|DATA_OFF|DP|DM)%d(.*)$" % port,):
        net = re.sub(pat, r"\1@\2", net)
    net = re.sub(r"^I2C[AB]_", "I2C?_", net)
    net = re.sub(r"unconnected-\((\w)\d(\d)(\d\d)-", r"unconnected-(\1#\3-", net)
    return net

def block(base, n, port):
    out = {}
    for ref, p in parts.items():
        m = re.match(r"([A-Z]+)(\d+)$", ref)
        if m and base <= int(m.group(2)) < base + 100:
            key = "%s%02d" % (m.group(1), int(m.group(2)) - base)
            out[key] = (p["value"], p["footprint"], p["lcsc"], {pin: (fn, norm(net, n, port)) for pin, (fn, net) in p["pins"].items()}, ref)
    return out

for kind, bases in (("supply", [(3100, 1, 5), (3200, 2, 6), (3300, 3, 7), (3400, 4, 8)]), ("USB-C port", [(1500, 1, 5), (1600, 2, 6), (1700, 3, 7), (1800, 4, 8)])):
    first = block(*bases[0])
    print("%s: %d parts in the first" % (kind, len(first)))
    for b in bases[1:]:
        other = block(*b)
        diffs = []
        for key in sorted(set(first) | set(other)):
            if key not in first or key not in other:
                diffs.append("  %s only in one" % key); continue
            a, o = first[key], other[key]
            if a[:3] != o[:3]: diffs.append("  %s %s: %s  <>  %s %s" % (a[4], a[0], a[1].split(":")[-1], o[4], o[0]))
            for pin in sorted(set(a[3]) | set(o[3])):
                if a[3].get(pin) != o[3].get(pin): diffs.append("  %s.%s %s  <>  %s.%s %s" % (a[4], pin, a[3].get(pin), o[4], pin, o[3].get(pin)))
        print(" %d against %d: %d parts, %s" % (bases[0][0], b[0], len(other), "the same" if not diffs else "%d differences" % len(diffs)))
        print("\n".join(diffs))
# the buses and the addresses
print("I2C: converter, its MODE resistor, the bus its pass transistors go to; the monitors' address pins")
for n in (1, 2, 3, 4):
    u = parts["U3%d00" % n]; r = parts["R3%d01" % n]
    q = [parts["Q3%d0%d" % (n, k)]["pins"]["3"][1] for k in (2, 3)]
    m = parts["U3%d01" % n]["pins"]; m2 = parts["U1%d02" % (n + 4)]["pins"]
    print("  U3%d00 MODE net %s, R3%d01 = %s to %s; bus %s; monitor U3%d01 A1=%s A0=%s on %s; port monitor U1%d02 A1=%s A0=%s on %s" % (
        n, u["pins"]["15"][1], n, r["value"], [x[1] for x in r["pins"].values()], q, n, m["1"][1], m["2"][1], m["4"][1], n + 4, m2["1"][1], m2["2"][1], m2["4"][1]))
