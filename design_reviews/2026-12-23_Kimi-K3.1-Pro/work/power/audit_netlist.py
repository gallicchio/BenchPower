#!/usr/bin/env python3
"""Independent checks of the generated KiCad netlist; never writes the project."""
from pathlib import Path
from collections import defaultdict
import sys

D = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(D / "project" / "tools"))
import sexp

root = sexp.parse((D / "project/hardware/checks/netlist.net").read_text())[0]
parts = {}
for c in sexp.kids(sexp.kid(root, "components"), "comp"):
    ref = sexp.val(sexp.kid(c, "ref"))
    parts[ref] = sexp.val(sexp.kid(c, "value"))
pin_net = defaultdict(dict)
net_nodes = defaultdict(list)
for n in sexp.kids(sexp.kid(root, "nets"), "net"):
    name = sexp.val(sexp.kid(n, "name"))
    for node in sexp.kids(n, "node"):
        ref, pin = sexp.val(sexp.kid(node, "ref")), sexp.val(sexp.kid(node, "pin"))
        pin_net[ref][pin] = name
        net_nodes[name].append((ref, pin))

def net(ref, pin):
    return pin_net[ref].get(pin, "<missing>")

def resistor_between(a, b):
    ans = []
    for ref, value in parts.items():
        if not ref.startswith("R") or len(pin_net[ref]) != 2:
            continue
        if {a, b} == set(pin_net[ref].values()):
            ans.append((ref, value))
    return ans

def strap_code(n, sda, scl):
    return {"GND": 0, "3V3": 1}.get(n, 2 if n == sda else 3 if n == scl else None)

rows = []
addresses = defaultdict(list)
errors = []
for ref in sorted((r for r, v in parts.items() if v == "INA226"), key=lambda r: int(r[1:])):
    plus, minus, bus_v = net(ref, "10"), net(ref, "9"), net(ref, "8")
    sda, scl = net(ref, "4"), net(ref, "5")
    a0, a1 = strap_code(net(ref, "2"), sda, scl), strap_code(net(ref, "1"), sda, scl)
    addr = 0x40 + 4 * a1 + a0 if a0 is not None and a1 is not None else None
    bus = "A" if sda == "I2CA_SDA" and scl == "I2CA_SCL" else "B" if sda == "I2CB_SDA" and scl == "I2CB_SCL" else "?"
    shunt = resistor_between(plus, minus)
    if len(shunt) != 1 or net(ref, "6") != "3V3" or addr is None or bus == "?":
        errors.append(f"bad monitor {ref}")
    if addr is not None:
        addresses[(bus, addr)].append(ref)
    rows.append((bus_v, ref, bus, addr, shunt, plus, minus, net(ref, "3"), net(ref, "1"), net(ref, "2")))

print("MONITORS FROM GENERATED NETLIST")
print("measurement | INA | bus/address | shunt | IN+ | IN- | ALERT | A1/A0 straps")
for bus_v, ref, bus, addr, shunt, plus, minus, alert, a1, a0 in sorted(rows):
    print(f"{bus_v:7s} | {ref:5s} | {bus}/0x{addr:02X} | {shunt} | {plus:8s} | {minus:8s} | {alert:10s} | {a1}/{a0}")

print("\nEXPANDERS")
for ref in sorted(r for r, v in parts.items() if v in ("TCA6416A", "TCA9539")):
    value = parts[ref]
    sda, scl = net(ref, "20") if value == "TCA6416A" else net(ref, "23"), net(ref, "19") if value == "TCA6416A" else net(ref, "22")
    bus = "A" if sda == "I2CA_SDA" else "B"
    if value == "TCA6416A":
        addr = 0x20 + (net(ref, "18") == "3V3")
    else:
        addr = 0x74 + (net(ref, "21") == "3V3") + 2 * (net(ref, "2") == "3V3")
    addresses[(bus, addr)].append(ref)
    print(f"{ref:4s} {value:8s} bus {bus} addr 0x{addr:02X}, RESET={net(ref, '24') if value == 'TCA6416A' else net(ref, '3')}, SDA={sda}, SCL={scl}")

print("\nTPS55288 MODE STRAPS AND I2C ISOLATION")
for ref in sorted(r for r, v in parts.items() if v == "TPS55288"):
    mode_net = net(ref, "15")
    rmode = resistor_between(mode_net, "GND")
    addr = None
    # Parse values without relying on part ordering.
    if len(rmode) == 1:
        val = rmode[0][1]
        if "k" in val:
            whole, frac = val.split("k")
            ohms = float(whole) * 1000 + (float(frac) * 10 ** (3 - len(frac)) if frac else 0)
        else:
            ohms = float(val.rstrip("R"))
        addr = 0x74 if abs(ohms - 6190) < 1 else 0x75 if abs(ohms - 24900) < 1 else None
    sda, scl = net(ref, "6"), net(ref, "5")
    bus = "A" if ref in ("U3300", "U3400") else "B"
    addresses[(bus, addr)].append(ref)
    print(f"{ref}: MODE={rmode}, address=0x{addr:02X}, local SDA/SCL={sda}/{scl}, VCC={net(ref, '19')}")
    for local, label in ((sda, "SDA"), (scl, "SCL")):
        candidates = []
        for q, value in parts.items():
            if value == "2N7002" and net(q, "2") == local:
                candidates.append((q, net(q, "1"), net(q, "3")))
        print(f"  {label} isolation candidates (Q,gate,drain): {candidates}")

print("\nEFUSE ENABLE PULL-DOWNS")
for ref in sorted(r for r, v in parts.items() if v == "TPS259474L"):
    en = net(ref, "1")
    down = resistor_between(en, "GND")
    sources = [(r, p) for r, p in net_nodes[en] if r.startswith("R")]
    print(f"{ref:5s} IN={net(ref, '5'):8s} OUT={net(ref, '6'):8s} EN={en:10s} toGND={down} resistor nodes={sources} OVLO={net(ref, '2')}")
    if not any(v == "100k" for _, v in down):
        errors.append(f"no 100k enable pull-down at {ref}")

print("\nBUS ADDRESS DUPLICATES")
for key, refs in sorted(addresses.items(), key=lambda x: (x[0][0], x[0][1])):
    print(key, refs)
    if len(refs) != 1:
        errors.append(f"duplicate address {key}: {refs}")

print("\nERRORS", errors)
if len(rows) != 22:
    errors.append(f"expected 22 monitors, found {len(rows)}")
if errors:
    raise SystemExit(1)
