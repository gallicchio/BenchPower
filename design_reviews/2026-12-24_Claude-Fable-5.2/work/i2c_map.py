#!/usr/bin/env python3
"""Every chip on each I2C bus with its address from its strap pins as wired (INA226 SBOS547 table 7-2: A1, A0 in GND, VS, SDA, SCL order;
TCA6416A: 0x20 + ADDR; TCA9539: 0x74 + A1 A0; TPS55288: 0x74 or 0x75 by the MODE resistor, SLVSF01 table 7-2), against the firmware's tables."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import netdump
parts, nets = netdump.load()
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")
def bus_of(ref):
    for fn, net in parts[ref]["pins"].values():
        m = re.match(r"I2C([AB])_SDA", net)
        if m and "SDA" in fn.upper(): return m.group(1)
    # through a pass transistor
    for fn, net in parts[ref]["pins"].values():
        if "SDA" in fn.upper():
            for r, q, _ in nets[net]:
                if r[0] == "Q":
                    for f2, n2 in parts[r]["pins"].values():
                        m = re.match(r"I2C([AB])_SDA", n2)
                        if m: return m.group(1) + " (through %s)" % r
    return "?"
INA = {"GND": 0, "3V3": 1, "SDA": 2, "SCL": 3}
found = []
for ref, p in sorted(parts.items(), key=lambda kv: netdump.KEY(kv[0])):
    pin = {fn.split("_")[0]: net for fn, net in p["pins"].values()}
    if p["value"] == "INA226":
        code = lambda n: INA["SDA" if n.endswith("_SDA") else "SCL" if n.endswith("_SCL") else n]
        found.append((bus_of(ref), 0x40 + 4 * code(pin["A1"]) + code(pin["A0"]), ref, "INA226 A1=%s A0=%s" % (pin["A1"], pin["A0"])))
    elif p["value"] == "TCA6416A":
        found.append((bus_of(ref), 0x20 + (pin["ADDR"] == "3V3"), ref, "TCA6416A ADDR=%s" % pin["ADDR"]))
    elif p["value"] == "TCA9539":
        found.append((bus_of(ref), 0x74 + 2 * (pin["A1"] == "3V3") + (pin["A0"] == "3V3"), ref, "TCA9539 A1=%s A0=%s" % (pin["A1"], pin["A0"])))
    elif p["value"] == "TPS55288":
        r = [parts[x]["value"] for x, q, _ in nets[pin["MODE"]] if x[0] == "R"]
        found.append((bus_of(ref), None, ref, "TPS55288 MODE resistor %s" % r))
for b, a, ref, why in sorted(found, key=lambda f: (f[0][0], f[1] or 0)):
    print("bus %-16s %-5s %-6s %s" % (b, "0x%02x" % a if a else "?", ref, why))
seen = {}
for b, a, ref, why in found:
    if a and (b[0], a) in seen: print("TWICE:", b, hex(a), ref, seen[(b[0], a)])
    seen[(b[0], a)] = ref
