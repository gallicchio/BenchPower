#!/usr/bin/env python3
"""tree.py : walk the USB tree in KiCad's netlist with pin maps typed here from the data sheets' pictures
(ADuM3165 fig. 4, USB2514B fig. 3-3, TS5USBC402 section 5, RP2350 table 1678, HRO TYPE-C-31-M-12 table, USB-A by position 1 VBUS 2 D- 3 D+ 4 GND)
and say for every link whether D+ meets D+ and D- meets D-.  Reads only."""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import netdump as nd
parts, nets = nd.load()
net = lambda ref, pin: parts[ref]["pins"][pin][1]
ADUM = dict(UP=("8", "9"), DN=("12", "13"))                      # (D+, D-)
HUB = dict(UP=("31", "30"), DN={1: ("2", "1"), 2: ("4", "3"), 3: ("7", "6"), 4: ("9", "8")})
SW = dict(CON=("A2", "A3"), D1=("C3", "C4"), D2=("C1", "C2"))
RP = ("52", "51")
USBC = (("A6", "B6"), ("A7", "B7"))
USBA = ("3", "2")
bad = 0
def link(what, a, b, swapped=False):
    global bad
    ok = (a == b) if not swapped else (a == b[::-1])
    bad += not ok
    print("%-46s D+ %-9s D- %-9s | far end D+ %-9s D- %-9s  %s" % (what, a[0], a[1], b[0], b[1], "ok" if ok else "*** WRONG ***"))
def through_r(n):            # the far net of the one series resistor on net n
    rs = [(r, p) for r, p, _ in nets[n] if r[0] == "R" and parts[r]["value"] == "27R"]
    assert len(rs) == 1, (n, rs)
    r, p = rs[0]
    return net(r, "2" if p == "1" else "1")
jp = tuple(net("J100", p) for p in USBC[0]); jm = tuple(net("J100", p) for p in USBC[1])
assert jp[0] == jp[1] and jm[0] == jm[1]
link("J100 A6=B6 / A7=B7 -> U100 UD+/UD-", (jp[0], jm[0]), tuple(net("U100", p) for p in ADUM["UP"]))
for d in ("D100",):
    print("   D100 USBLC6-2: I/O1 pins 1,6 on %s %s; I/O2 pins 3,4 on %s %s; VBUS pin 5 %s; GND pin 2 %s" % tuple(net(d, p) for p in ("1", "6", "3", "4", "5", "2")))
link("U100 DD+/DD- -> U120 (hub 0) upstream", tuple(net("U100", p) for p in ADUM["DN"]), tuple(net("U120", p) for p in HUB["UP"]))
HUBS = {"U120": "hub 0", "U140": "hub S", "U160": "hub A", "U180": "hub C"}
def port_of(n):              # what else is on a hub's downstream net
    return sorted({r for r, p, _ in nets[n]} )
for h, name in HUBS.items():
    for k in (1, 2, 3, 4):
        a = tuple(net(h, p) for p in HUB["DN"][k])
        others = sorted({r for n in a for r, p, _ in nets[n] if r != h})
        tag = "%s (%s) port %d" % (h, name, k)
        hubs = [o for o in others if o in HUBS]
        sws = [o for o in others if parts[o]["value"] == "TS5USBC402"]
        if hubs:
            link(tag + " -> %s upstream" % hubs[0], a, tuple(net(hubs[0], p) for p in HUB["UP"]))
        elif sws:
            s = sws[0]
            link(tag + " -> %s D1 (SEL low: straight)" % s, a, tuple(net(s, p) for p in SW["D1"]))
            link(tag + " -> %s D2 (SEL high: exchanged)" % s, a, tuple(net(s, p) for p in SW["D2"]), swapped=True)
            c = tuple(net(s, p) for p in SW["CON"])
            js = sorted({r for n in c for r, p, _ in nets[n] if r[0] == "J"})[0]
            if parts[js]["value"] == "USB-A":
                link("   %s D+/D- -> %s pins 3/2" % (s, js), c, tuple(net(js, p) for p in USBA))
            else:
                jp = tuple(net(js, p) for p in USBC[0]); jm = tuple(net(js, p) for p in USBC[1])
                assert jp[0] == jp[1] and jm[0] == jm[1]
                link("   %s D+/D- -> %s A6=B6 / A7=B7" % (s, js), c, (jp[0], jm[0]))
            print("      %s: OE %s, SEL1 %s, SEL2 %s, FLT %s, VCC %s, GND %s" % (s, net(s, "B4"), net(s, "A1"), net(s, "B2"), net(s, "A4"), net(s, "B1"), net(s, "B3")))
        elif all(any(r[0] == "R" and parts[r]["value"] == "27R" for r, p, _ in nets[n]) for n in a):
            b = tuple(through_r(n) for n in a)
            u = sorted({r for n in b for r, p, _ in nets[n] if r[0] == "U"})[0]
            link(tag + " -> 27R -> %s (%s) USB_DP/USB_DM" % (u, parts[u]["value"]), b, tuple(net(u, p) for p in RP))
        else:
            print("%-46s D+ %-9s D- %-9s | %s" % (tag + " not used", a[0], a[1], " ".join("%s.%s(%s)->%s" % (r, p, parts[r]["value"], net(r, "1" if p == "2" else "2")) for n in a for r, p, _ in nets[n] if r != h)))
print("wrong links:", bad)
