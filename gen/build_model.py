#!/usr/bin/env python3
"""Assemble the circuit, check it in every state of the board, and write what comes from it.

    python3 gen/build_model.py

Writes build/model.json, build/model.net and docs/MODEL_CHECKS.md. Exits 1 on any error. On top of model.py's rules:
nothing but the isolator touches both the PC's side and the bench's, no two parts share a bus address, and every
output's enable rests low.
"""
import collections, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import blocks, design, lib, model, pins                                                                                 # noqa: E402

CUT = design.out12_most                                  # V: the most that the input lets through before it cuts off
STATES = [dict(name="12 V and the PC both on"),
          dict(name="the PC away", off=("PC_5V",)),
          dict(name="the PC on, no 12 V", off=("12V_IN", "12V", "5V", "3V3")),
          dict(name="the input at its cut-off", set={"12V_IN": (CUT, CUT), "12V": (CUT - 0.1, CUT)}),
          dict(name="3.3 V up before 5 V", off=("5V",))]
ISOLATOR = {"U100"}


def isolation(c):
    """Every part's nets belong to the PC's side (PC_*) or the bench's; only the isolator may have both."""
    for ref, inst in c.parts.items():
        nets = {n for n in inst.net.values() if n}
        pc = {n for n in nets if n.startswith("PC_") and n != "HOST_PRESENT"}
        if pc and nets - pc and ref not in ISOLATOR:
            c.say("error", "isolation", "%s (%s) joins the PC's side (%s) to the bench (%s)" % (ref, inst.value, sorted(pc), sorted(nets - pc)))


# the case a resistor hangs in, W at 70 C (JLCPCB's descriptions of the chosen parts), and the most a net can reach, V
WATT = {"0402": 0.0625, "0603": 0.1, "0805": 0.125, "1206": 0.25}
# (a supply that is told 20 V may give 20.3: 88 mW in its 4.7 k, 70.2 % of the 125)
REACH = {"OUT": CUT, "VBUS": 20.0, "SUP": 20.0, "12V": CUT, "12V_IN": 24.0, "5V": 5.4, "3V3": 3.45}


def bleeders(c):
    """Every resistor from a power net straight to ground: at most 70 % of its case's rating at the net's highest voltage."""
    for ref, i in c.parts.items():
        if i.type.prefix != "R" or "GND" not in i.net.values():
            continue
        net = [n for n in i.net.values() if n != "GND"]
        v = REACH.get(net[0]) or REACH.get(net[0].rstrip("0123456789")) if net else None
        if v and v * v / model.ohms(i.value) > 0.7 * WATT[i.type.footprint]:
            c.say("error", "resistor's power", "%s (%s %s) on %s at %.1f V: %.0f mW" % (ref, i.value, i.type.footprint, net[0], v, 1e3 * v * v / model.ohms(i.value)))


def released(c):
    """A TPS55288 that is off has no VCC and may see 0.3 V on SCL and SDA: no part but a transistor whose gate is that VCC may join them to a bus."""
    for ref, i in c.parts.items():
        if i.value == "TPS55288":
            net = {p.name: i.net[p.num] for p in i.type.pins}
            for w in ("SCL", "SDA"):
                on = [(r, q) for r, q in c.parts.items() if r != ref and net[w] in q.net.values()]
                if len(on) != 1 or on[0][1].value != "2N7002" or on[0][1].net["1"] != net["VCC"] or on[0][1].net["2"] != net[w]:
                    c.say("error", "bus of a supply that is off", "%s %s is on %s with %s" % (ref, w, net[w], [r for r, _ in on]))


CLAMPS = {"SRV05-4": "VCC", "USBLC6-2SC6": "VBUS"}
DIODES = {"RP2354A": ("GPIO26", "GPIO27", "GPIO28", "GPIO29")}      # its pins that are not fault tolerant (RP2350 data sheet, 14.8.2.1 and 14.9.1: IOVDD + 0.5 V): a diode to IOVDD. It gives no current for it; 1 mA is ours
SOCKETS = {"SH 1x3": 5.0, "Qwiic": 5.0, "2x8": 50.0, "USB-A": 20.0, "USB-C": 20.0}      # the most a board may put on a signal pin of each, V


def visitors(c):
    """A live board on a unit that is off: from no signal pin of a socket may a clamp's diode lead more than 10 mA into one of the unit's rails."""
    for ref, i in c.parts.items():
        if i.value not in SOCKETS or ref == "J100":                                     # J100, the PC's: its clamp stands on the cable's own 5 V
            continue
        for p in i.type.pins:
            start = i.net.get(p.num)
            if p.kind in (model.GND, model.NC) or not start or start == "GND" or start in c.rails:
                continue
            far, todo = {start: 0.0}, [start]
            while todo:
                n = todo.pop(0)
                for r, num in c.nets.get(n, []):
                    q = c.parts[r]
                    if q.type.prefix == "R":
                        to = [v for k, v in q.net.items() if k != num][0]
                        w = far[n] + (model.ohms(q.value) or 0)
                        if to and to != "GND" and to not in c.rails and w < far.get(to, 1e12):
                            far[to] = w
                            todo.append(to)
                    elif q.value in CLAMPS and q.net[q.type.by_name[CLAMPS[q.value]][0].num] and q.type.by_name[CLAMPS[q.value]][0].num != num:
                        amps = (SOCKETS[i.value] - 0.7) / far[n] if far[n] else 1e9
                        if amps > 0.010:
                            c.say("error", "a live board on a dead unit", "%s pin %s (%s) reaches %s through %s and %.0f ohm"
                                  % (ref, p.num, start, q.net[q.type.by_name[CLAMPS[q.value]][0].num], r, far[n]))
                    elif q.value in DIODES and c.pin(r, num).name in DIODES[q.value] and SOCKETS[i.value] - 0.7 > 0.001 * far[n]:
                        c.say("error", "a live board on a dead unit", "%s pin %s (%s) reaches %s %s through %.0f ohm" % (ref, p.num, start, r, c.pin(r, num).name, far[n]))


def coils(c):
    """The RP2354As' core regulators: the coil's dot (its pad 1) at the 1.1 V end, as Raspberry Pi draws it; the wrong way round its field disturbs the
    regulator (RP2350 data sheet 6.3.8). All three were turned until a reviewer looked, 2026-12-23."""
    for ref, i in c.parts.items():
        if i.type is lib.L_RP and not (i.net["1"].startswith("1V1_") and i.net["2"].startswith("LX_")):
            c.say("error", "the coil's direction", "%s has its dot on %s" % (ref, i.net["1"]))


def addresses(c):
    seen = {}
    rows = ([("X", n, b, a) for n, (b, a, _, _) in pins.EXPANDER.items()] + [("monitor", n, b, a) for n, (b, a, _) in pins.MONITOR.items()]
            + [("supply", "S%d" % n, b, a) for n, (b, a) in pins.SUPPLY.items()])
    for kind, name, bus, addr in rows:
        if (bus, addr) in seen:
            c.say("error", "bus address", "%s and %s are both 0x%02x on bus %s" % (name, seen[bus, addr], addr, bus))
        seen[bus, addr] = name


def planted():
    """What the two checks above say to one coil turned, to one socket's clamp tied to 3.3 V again, and to 100 ohm before a pin with a diode."""
    c = blocks.build(model.Circuit("planted")); c.findings = []
    i = next(i for i in c.parts.values() if i.type is lib.L_RP)
    i.net["1"], i.net["2"] = i.net["2"], i.net["1"]
    coils(c)
    turned, c.findings = len(c.findings) == 1, []
    next(i for i in c.parts.values() if i.value == "SRV05-4" and not i.net["5"]).net["5"] = "3V3"
    visitors(c)
    clamp, c.findings = len(c.findings) == 4, []
    c = blocks.build(model.Circuit("planted")); c.findings = []
    next(i for i in c.parts.values() if i.type.prefix == "R" and {"DBG_RX", "DBG_RXJ"} <= set(i.net.values())).value = "100R"
    visitors(c)
    return turned and clamp and len(c.findings) == 1


def main():
    if not planted():
        raise SystemExit("a planted fault was not found: a turned coil, a socket's clamp on 3V3, or 5 V on a pin that has a diode")
    c = blocks.build(model.Circuit("BenchPower"))
    c.check(STATES)
    isolation(c)
    bleeders(c)
    coils(c)
    visitors(c)
    addresses(c)
    released(c)
    tree = c.tree({"5V": [("21 LEDs, full white", 21 * 30)], "3V3": [("two Qwiic sockets", 500), ("eight photo-relays", 40)]})
    os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
    c.dump(os.path.join(ROOT, "build", "model.json"))
    c.netlist_kicad(os.path.join(ROOT, "build", "model.net"))
    err = [f for f in c.findings if f[0] == "error"]
    oth = [f for f in c.findings if f[0] != "error"]
    kinds = collections.Counter(i.type.value for i in c.parts.values())
    L = ["# The model's checks", "", "Written by `gen/build_model.py`; do not edit.", "",
         "%d parts of %d types, %d nets." % (len(c.parts), len(kinds), len([n for n in c.nets if c.nets[n]])), "",
         "Checked with: " + "; ".join(s["name"] for s in STATES) + ".", "", "## Errors", ""]
    L += ["| rule | what |", "|---|---|"] + ["| %s | %s |" % f[1:] for f in err] if err else ["None."]
    L += ["", "## Notes", ""] + (["* %s: %s" % f[1:] for f in oth] or ["None."])
    L += ["", "## The unit's own supply currents", "", "What the board itself draws, without the outputs' loads.", "", "| rail | mA |", "|---|---|"]
    L += ["| %s | %.0f |" % (r, t["total"]) for r, t in tree.items() if t["total"]] + [""]
    open(os.path.join(ROOT, "docs", "MODEL_CHECKS.md"), "w").write("\n".join(L))
    print("%d parts of %d types, %d nets; %d errors, %d notes" % (len(c.parts), len(kinds), len(c.nets), len(err), len(oth)))
    for _, r, t in (err + oth)[:60]:
        print("  %-24s %s" % (r, t))
    return 1 if err else 0


if __name__ == "__main__":
    sys.exit(main())
