#!/usr/bin/env python3
"""Every chip on the two I2C buses, its address worked out from the strap pins in KiCad's netlist and the data sheets'
tables, compared with the firmware's generated tables (firmware/src/board_tables.c). Uses no project code but netdump.py.
    python3 -B i2c_addresses.py
"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import netdump
parts, nets = netdump.load()
ROOT = os.path.join(HERE, "..", "..", "..", "..")
fw = open(os.path.join(ROOT, "firmware", "src", "board_tables.c")).read()

def net(ref, pin): return parts[ref]["pins"][pin][1]
def bus_of(n):
    m = re.match(r"I2C([AB])_(SDA|SCL)$", n); return m.group(1) if m else None

found = {}          # (bus, addr) -> ref
rows = []
for ref, p in sorted(parts.items(), key=lambda kv: netdump.KEY(kv[0])):
    v = p["value"]
    if v == "INA226":                       # SBOS547 table 6-2; DGS: 1 A1, 2 A0, 4 SDA, 5 SCL
        sda, scl = net(ref, "4"), net(ref, "5")
        bus = bus_of(sda); assert bus and bus_of(scl) == bus and sda.endswith("SDA") and scl.endswith("SCL"), ref
        idx = {"GND": 0, "3V3": 1, sda: 2, scl: 3}
        a1, a0 = net(ref, "1"), net(ref, "2")
        addr = 0x40 + 4 * idx[a1] + idx[a0]
        rows.append((ref, v, bus, addr, "A1=%s A0=%s VS=%s ALERT=%s" % (a1, a0, net(ref, "6"), net(ref, "3"))))
    elif v == "TCA6416A":                   # SCPS194F table 8-3; RTW: 18 ADDR, 19 SCL, 20 SDA
        sda, scl = net(ref, "20"), net(ref, "19"); bus = bus_of(sda); assert bus_of(scl) == bus and sda.endswith("SDA")
        addr = 0x20 + {"GND": 0, "3V3": 1}[net(ref, "18")]
        rows.append((ref, v, bus, addr, "ADDR=%s VCCI=%s VCCP=%s RESET=%s" % (net(ref, "18"), net(ref, "23"), net(ref, "21"), net(ref, "24"))))
    elif v == "TCA9539":                    # SCPS202C table 2; PW: 2 A1, 21 A0, 22 SCL, 23 SDA
        sda, scl = net(ref, "23"), net(ref, "22"); bus = bus_of(sda); assert bus_of(scl) == bus and sda.endswith("SDA")
        hl = {"GND": 0, "3V3": 1}
        addr = 0x74 + 2 * hl[net(ref, "2")] + hl[net(ref, "21")]
        rows.append((ref, v, bus, addr, "A1=%s A0=%s RESET=%s" % (net(ref, "2"), net(ref, "21"), net(ref, "3"))))
    elif v == "TPS55288":                   # SLVSF01 table 7-2: MODE resistor; pins 5 SCL, 6 SDA, 15 MODE; through two 2N7002
        md = net(ref, "15")
        rs = [(r, parts[r]["value"]) for r, q, _ in nets[md] if r[0] == "R"]
        assert len(rs) == 1 and [x for x in nets[md] if x[0] == rs[0][0]] and "GND" in [parts[rs[0][0]]["pins"][q][1] for q in "12"], ref
        addr = {"6k19": 0x74, "24k9": 0x75}[rs[0][1]]              # both: internal VCC, PFM
        def through(n):
            q = [r for r, pin, _ in nets[n] if r[0] == "Q"]
            assert len(q) == 1 and parts[q[0]]["pins"]["2"][1] == n, (ref, n)
            return q[0], parts[q[0]]["pins"]["3"][1], parts[q[0]]["pins"]["1"][1]
        qc, scl, gc = through(net(ref, "5")); qd, sda, gd = through(net(ref, "6"))
        bus = bus_of(sda); assert bus_of(scl) == bus and sda.endswith("SDA") and scl.endswith("SCL") and gc == gd == net(ref, "19"), ref
        rows.append((ref, v, bus, addr, "MODE=%s %s to GND; SCL via %s, SDA via %s (gate %s = pin 19 VCC)" % (rs[0][0], rs[0][1], qc, qd, gc)))
    else:
        continue
bad = 0
for ref, v, bus, addr, why in rows:
    dup = found.get((bus, addr))
    if dup: bad += 1
    found[(bus, addr)] = ref
    print("%-6s %-9s bus %s 0x%02X  %s%s" % (ref, v, bus, addr, why, "   <<< SAME AS %s" % dup if dup else ""))
# every pin on the buses belongs to a chip listed, the controller, a pull-up or a pass transistor
for b in "AB":
    for s in ("SDA", "SCL"):
        for r, q, _ in nets["I2C%s_%s" % (b, s)]:
            ok = r in [x[0] for x in rows] or r == "U300" or r[0] in "RQ"
            if not ok: bad += 1; print("unexpected on I2C%s_%s: %s.%s" % (b, s, r, q))
        print("I2C%s_%s: %d pins; pull-ups %s; controller pin U300.%s" % (b, s, len(nets["I2C%s_%s" % (b, s)]),
              ["%s %s to %s" % (r, parts[r]["value"], [parts[r]["pins"][x][1] for x in "12" if parts[r]["pins"][x][1] != "I2C%s_%s" % (b, s)][0]) for r, q, _ in nets["I2C%s_%s" % (b, s)] if r[0] == "R"],
              [q for r, q, _ in nets["I2C%s_%s" % (b, s)] if r == "U300"][0]))
# the firmware's tables
hw = {(("AB".index(bus)), addr) for _, _, bus, addr, _ in rows}
fwset = set()
for name in ("expanders", "supplies"):
    body = re.search(r"%s\[[^\]]*\] = \{(.*?)\};" % name, fw, re.S).group(1)
    fwset |= {(int(a), int(b, 16)) for a, b in re.findall(r"\{(\d), (0x[0-9a-fA-F]+)\}", body)}
body = re.search(r"monitors\[[^\]]*\] = \{(.*?)\};", fw, re.S).group(1)
fwset |= {(int(a), int(b, 16)) for a, b in re.findall(r"\{(\d), (0x[0-9a-fA-F]+), \d+\}", body)}
print("hardware has %d chips, firmware's tables name %d; only in hardware %s; only in firmware %s" % (len(hw), len(fwset), sorted(hw - fwset), sorted(fwset - hw)))
# each monitor by name: which outlet's shunt does the chip at that address sit on?
names = re.findall(r"\{(\d), (0x[0-9a-fA-F]+), (\d+)\},\s*/\* (\w+) \*/", fw)
by = {("AB".index(bus), addr): ref for ref, v, bus, addr, _ in rows}
for b, a, sh, nm in names:
    ref = by.get((int(b), int(a, 16)))
    if not ref: print("firmware's %s: no chip" % nm); bad += 1; continue
    inp, inm = net(ref, "10"), net(ref, "9")
    shunt = [r for r, q, _ in nets[inp] if r[0] == "R" and r in [x[0] for x in nets[inm]]]
    print("  %-5s fw bus %s %s shunt %5.1f mohm | %s IN+ %-9s IN- %-9s VBUS %-9s shunt %s" % (nm, "AB"[int(b)], a, int(sh) / 100.0, ref, inp, inm, net(ref, "8"), ["%s %s" % (r, parts[r]["value"]) for r in shunt]))
print("FAULTS:", bad)
