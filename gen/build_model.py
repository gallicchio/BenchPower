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
import blocks, model, pins                                                                                 # noqa: E402

STATES = [dict(name="12 V and the PC both on"),
          dict(name="the PC away", off=("PC_5V",)),
          dict(name="the PC on, no 12 V", off=("12V_IN", "12V", "5V", "3V3")),
          dict(name="the input at its cut-off", set={"12V_IN": (15.9, 15.9), "12V": (15.8, 15.9)}),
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
REACH = {"OUT": 15.9, "VBUS": 20.0, "SUP": 20.0, "12V": 15.9, "12V_IN": 24.0, "5V": 5.4, "3V3": 3.45}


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


def addresses(c):
    seen = {}
    rows = ([("X", n, b, a) for n, (b, a, _, _) in pins.EXPANDER.items()] + [("monitor", n, b, a) for n, (b, a, _) in pins.MONITOR.items()]
            + [("supply", "S%d" % n, b, a) for n, (b, a) in pins.SUPPLY.items()])
    for kind, name, bus, addr in rows:
        if (bus, addr) in seen:
            c.say("error", "bus address", "%s and %s are both 0x%02x on bus %s" % (name, seen[bus, addr], addr, bus))
        seen[bus, addr] = name


def main():
    c = blocks.build(model.Circuit("BenchPower"))
    c.check(STATES)
    isolation(c)
    bleeders(c)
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
