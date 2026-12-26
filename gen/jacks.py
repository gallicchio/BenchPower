#!/usr/bin/env python3
"""bringup/jacks.json: what each jack of the unit gives and the most it stands, in the words of the bench's route layer (the format
"bench-jacks 1": bench/bench_jacks.py in github.com/gallicchio/lab-instrument-control). The figures are gen/design.py's, the jacks are the circuit's.

    python3 gen/jacks.py                      writes it; fails if a document that it quotes no longer says so, or the circuit has other jacks
    python3 gen/jacks.py --check              writes nothing; fails if the file is not what the design says now
    python3 gen/jacks.py --with BENCH_JACKS   and loads the result with the route layer's own bench_jacks.py, given by its path

Every figure is a design figure, computed or from a data sheet: no board exists yet. A source is written beside each. null means that nobody has said.
"""
import importlib.util, json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import blocks, board_info as BI, design, lib, model                                                             # noqa: E402

OUT = os.path.join(BI.ROOT, "bringup", "jacks.json")
FIELDS = ("direction", "coupling", "impedance_ohm", "dc_v", "max_in_dbm", "max_in_v", "max_out_dbm", "max_out_v", "open_ok")
UP = lambda v, digits: math.ceil(round(v * 10 ** digits, 6)) / 10 ** digits                                     # a limit on what comes out is rounded up
STANDS = 20                             # V from outside on a USB port's 5 V or a 12 V output: PLAN.md section 4
VIN_MOST = 60                           # V on a voltage input: gen/design.py checks it, and no variable there holds it

# what is quoted: (file, the words that must be in it)
SAID = [
    ("PLAN.md", "| Puts %d V on VBUS | both fuses block" % STANDS),
    ("PLAN.md", "| Feeds current back | the fuse blocks it"),
    ("bringup/BRINGUP.md", "| **%d V on every pin a board could put it on** |" % STANDS),
    ("bringup/BRINGUP.md", "onto USB1's 5 V, USB5's CC wires and OUT1"),
    ("README.md", "survive \N{MINUS SIGN}%d to +%d V" % (design.V["V_IN_NEG"], VIN_MOST)),
    ("README.md", "0.8 to 20 V; 5 A from 1.1 V up"),
    ("docs/COMMANDS.md", "A port gives its 5 V when it is told to, whether a board is attached or not"),
    ("docs/COMMANDS.md", "**Not onto a live wire:**"),
    ("docs/COMMANDS.md", "5 from 1, 6 from 2, 7 from 3, 8 from 4"),
    ("docs/DESIGN_NUMBERS.md", "the LEDs stand the 5 V rail: %.2f V at most" % UP(design.v5_most, 2)),
    ("docs/DESIGN_NUMBERS.md", "highest cut-off %.2f V" % UP(design.out12_most, 2)),
    ("docs/DESIGN_NUMBERS.md", "19.7 to %.1f V" % design.sup_most),
]


def said(read=lambda p: open(os.path.join(BI.ROOT, p), encoding="utf-8").read()):
    return ["%s no longer says %r" % (p, words) for p, words in SAID if words not in read(p)]


def circuit(c):
    """What is wrong with the jacks of the circuit as this file describes them, and {jack: its connectors' references}."""
    bad, refs = [], {}
    at = lambda net: [(r, c.parts[r], c.pin(r, num).name) for r, num in c.nets.get(net, [])]
    jacks = {lib.BARREL: "TIP", lib.TERM: "P", lib.USBA_J: "VBUS", lib.USBC_J: "VBUS"}
    want = [("USB%d" % n, "VBUS%d" % n, [lib.USBC_J if n > 4 else lib.USBA_J]) for n in range(1, 9)]
    want += [("OUT%d" % n, "OUT%d" % n, [lib.BARREL]) for n in range(1, 9)] + [("SUP%d" % n, "SUP%d" % n, [lib.BARREL, lib.TERM]) for n in range(1, 5)]
    for name, net, types in want:
        here = {(r, i.type) for r, i, pin in at(net) if jacks.get(i.type) == pin}
        refs[name] = " and ".join(sorted(r for r, _ in here))
        if sorted(t.value for _, t in here) != sorted(t.value for t in types):
            bad.append("%s: on the net %s there is %s" % (name, net, refs[name] or "no jack"))
        if not any(i.type is lib.TVS20 for _, i, _ in at(net)):
            bad.append("%s: the diode against a plug's sparks is gone" % name)
    known = {r for v in refs.values() for r in v.split(" and ")}
    bad += ["%s (%s) is a jack that no line here describes" % (r, i.value) for r, i in c.parts.items()
            if i.type in jacks and r not in known and "PC_VBUS" not in i.net.values()]
    for n in range(1, 17):
        net, name = "VIN%d" % n, "IN%d" % n
        ends = [(r, i) for r, i, _ in at(net)]
        pins = ["%s pin %s" % (r, num) for r, num in c.nets.get(net, []) if c.parts[r].type is lib.HDR16]
        top = [i for _, i in ends if i.type.prefix == "R"]
        refs[name] = " and ".join(pins)
        if len(ends) != 2 or len(pins) != 1 or len(top) != 1 or model.ohms(top[0].value) != 1e6 or "AIN%d" % n not in top[0].net.values():
            bad.append("%s: %s is not a header's pin and 1M to the ADC's divider" % (name, net))
    return bad, refs


def table(refs):
    nothing = "it puts out no RF"
    port = lambda n: {
        "direction": "out", "coupling": "DC", "impedance_ohm": None, "dc_v": [0, UP(design.v5_most, 2)], "max_in_dbm": None, "max_in_v": [0, STANDS],
        "max_out_dbm": "none", "max_out_v": [0, UP(design.v5_most, 2)], "open_ok": True,
        "sources": {
            "direction": "gen/blocks.py, port(): an outlet", "coupling": "gen/blocks.py, port(): no capacitor in series",
            "dc_v": "gen/design.py: the 5 V rail at the most, computed (docs/DESIGN_NUMBERS.md)",
            "max_in_v": "PLAN.md section 4: with %d V on VBUS both fuses block, the unit on or off; from data sheets" % STANDS,
            "max_out_dbm": nothing,
            "max_out_v": "gen/design.py: the 5 V rail at the most, computed (docs/DESIGN_NUMBERS.md). " + ("From the rail only: see the note" if n > 4 else "It has no other source"),
            "open_ok": "docs/COMMANDS.md: a port gives its 5 V whether a board is attached or not",
        },
        "note": "VBUS of %s, the shell and pin 4 on ground." % refs["USB%d" % n] if n < 5 else
                "VBUS of %s. **max_out_v holds while :PORT:SOURce? %d says RAIL.** Fed by SUP%d (:PORT:SOURce %d,SUPPly) it gives what that supply gives: up to %.1f V while "
                "locked, up to %.1f V once unlocked (:PORT:UNLock). The format has one range for a jack, so a program must ask the unit before it switches this port on."
                % (refs["USB%d" % n], n, n - 4, n, UP(design.OV_HIGH, 1), UP(design.sup_most, 1)),
    }
    out = lambda n: {
        "direction": "out", "coupling": "DC", "impedance_ohm": None, "dc_v": [0, UP(design.out12_most, 2)], "max_in_dbm": None, "max_in_v": [0, STANDS],
        "max_out_dbm": "none", "max_out_v": [0, UP(design.out12_most, 2)], "open_ok": True,
        "sources": {
            "direction": "gen/blocks.py, output12(): an outlet", "coupling": "gen/blocks.py, output12(): no capacitor in series",
            "dc_v": "gen/design.py: the highest voltage at which the input cuts off, computed (docs/DESIGN_NUMBERS.md)",
            "max_in_v": "bringup/BRINGUP.md puts %d V on OUT1; the same fuse as a USB port's, PLAN.md section 4; from data sheets" % STANDS,
            "max_out_dbm": nothing,
            "max_out_v": "gen/design.py: the highest voltage at which the input cuts off, computed (docs/DESIGN_NUMBERS.md)",
            "open_ok": "gen/blocks.py, output12(): a fuse's output with a resistor to ground; nothing needs a load",
        },
        "note": "The middle pin of %s; the sleeve is ground. It passes on the 12 V supply that feeds the unit, up to the voltage at which the unit cuts off: a jack has to stand that, "
                "and not 12 V." % refs["OUT%d" % n],
    }
    sup = lambda n: {
        "direction": "out", "coupling": "DC", "impedance_ohm": None, "dc_v": [0, UP(design.sup_most, 1)], "max_in_dbm": None, "max_in_v": None,
        "max_out_dbm": "none", "max_out_v": [0, UP(design.sup_most, 1)], "open_ok": True,
        "sources": {
            "direction": "gen/blocks.py, supply(): an outlet", "coupling": "gen/blocks.py, supply(): no capacitor in series",
            "dc_v": "README.md: 0.8 to 20 V; the converter told 20 V gives up to that (its data sheet, SLVSF01B 6.5)",
            "max_out_dbm": nothing,
            "max_out_v": "README.md: 0.8 to 20 V; the converter told 20 V gives up to that (its data sheet, SLVSF01B 6.5)",
            "open_ok": "gen/blocks.py, supply(): the converter holds its voltage into its own bleeder; nothing needs a load",
        },
        "note": "The middle pin of the barrel jack and + of the screw terminal, %s: one output. It gives what it is told, and is told no more than its ceiling (:SUPPly:CEILing, 5.3 V after "
                "*RST); at its current limit the voltage falls below that, to 0. max_in_v is not said: off, it stands %d V; on, nobody has worked out what a higher voltage from outside does to the converter "
                "(the unit does not switch on into one: docs/COMMANDS.md, \"Not onto a live wire\")." % (refs["SUP%d" % n], STANDS),
    }
    low = [1e6, model.ohms(design.fmt_r(design.V["R_VIN_BOT"])), design.V["Z_ADC"]]
    volts = lambda n: {
        "direction": "in", "coupling": "DC", "impedance_ohm": round(low[0] + low[1] * low[2] / (low[1] + low[2]), -4), "dc_v": [0, 0], "max_in_dbm": None,
        "max_in_v": [-math.floor(design.V["V_IN_NEG"]), VIN_MOST], "max_out_dbm": "none", "max_out_v": "none", "open_ok": True,
        "sources": {
            "direction": "gen/blocks.py, inputs(): a divider before an ADC", "coupling": "gen/blocks.py, inputs(): no capacitor in series",
            "impedance_ohm": "gen/design.py: 1M over the divider's lower resistor and the ADC's own; computed",
            "dc_v": "gen/blocks.py, inputs(): nothing but the divider to ground is on the pin",
            "max_in_v": "README.md: what they survive; computed in gen/design.py. It reads only -35 to +35 V",
            "max_out_dbm": "it is an input", "max_out_v": "it is an input",
            "open_ok": "gen/blocks.py, inputs(): the divider holds it at ground",
        },
        "note": "%s, a pin of a 2.54 mm header with ground beside it: \"voltage input %d\", :MEASure:INput? %d." % (refs["IN%d" % n], n, n),
    }
    jacks = {}
    for name, make, count in (("SUP", sup, 4), ("USB", port, 8), ("OUT", out, 8), ("IN", volts, 16)):
        for n in range(1, count + 1):
            jacks["%s%d" % (name, n)] = make(n)
    return {
        "format": "bench-jacks 1",
        "board": BI.NAME,
        "made_from": "gen/jacks.py of %s, revision %s: from gen/design.py, gen/blocks.py and the documents each source names. Design figures, computed or from data sheets: "
                     "no board exists yet" % (BI.URL, BI.REV),
        "note": "Voltages are against the bench's ground, which all of these jacks share. It is not the PC's ground: the unit isolates the two, for 60 V until that is tested. IN1 to IN16 are the "
                "voltage inputs; the 12 V that feeds the unit is INPUT in the commands, and is not here. Not here either: the eight contacts (a floating pair each, 60 V and 0.8 A between "
                "the two: no voltage against ground describes them), the data and CC wires of the USB ports, the 3.3 V sockets (SWD, UART, Qwiic).",
        "jacks": jacks,
    }


def problems(t):
    """The format's own rules, as bench_jacks.py has them: every field written down, and a source for every one that is not null."""
    out = []
    for name, j in t["jacks"].items():
        out += ["%s: %s is missing" % (name, f) for f in FIELDS if f not in j]
        out += ["%s: %s has no source" % (name, f) for f in FIELDS if j.get(f) is not None and not j["sources"].get(f)]
        out += ["%s: a source for %s, which is null" % (name, f) for f in j["sources"] if j.get(f) is None]
        out += ["%s: %s is %s" % (name, f, j[f]) for f in ("dc_v", "max_in_v", "max_out_v") if isinstance(j.get(f), list) and not j[f][0] <= j[f][1]]
    return out


def planted():
    """What the checks above say to a document that says something else, a barrel jack on another output's net, an input without its 1M, a jack too many and a source left out."""
    build = lambda: blocks.build(model.Circuit("planted"))
    found = [len(said(lambda p: "nothing of the kind")) == len(SAID)]

    def move(c, ref, num, net):
        old = c.parts[ref].net[num]
        c.nets[old].remove((ref, num)); c.nets[net].append((ref, num)); c.parts[ref].net[num] = net
    c = build(); move(c, next(r for r, i in c.parts.items() if i.type is lib.BARREL and "OUT3" in i.net.values()), "1", "OUT4"); found.append(len(circuit(c)[0]) == 2)
    c = build(); next(i for i in c.parts.values() if i.type.prefix == "R" and "VIN7" in i.net.values()).value = "100k"; found.append(len(circuit(c)[0]) == 1)
    c = build(); c.add("J9999", lib.BARREL, TIP="5V", SLEEVE="GND"); found.append(len(circuit(c)[0]) == 1)
    t = table(circuit(build())[1]); del t["jacks"]["OUT5"]["sources"]["max_out_v"]; found.append(len(problems(t)) == 1)
    return found


def main(argv):
    found = planted()
    if not all(found):
        sys.exit("a planted fault was not found: %s" % found)
    bad, refs = circuit(blocks.build(model.Circuit(BI.NAME)))
    bad += said()
    t = table(refs)
    bad += problems(t)
    text = json.dumps(t, indent=1, ensure_ascii=False) + "\n"
    if "--check" in argv:
        if not os.path.exists(OUT) or open(OUT, encoding="utf-8").read() != text:
            bad.append("bringup/jacks.json is not what the design says now: python3 gen/jacks.py")
    elif not bad:
        open(OUT, "w", encoding="utf-8").write(text)
    if "--with" in argv and not bad:
        spec = importlib.util.spec_from_file_location("bench_jacks", os.path.expanduser(argv[argv.index("--with") + 1]))
        theirs = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(theirs)
        got = theirs.Table(json.loads(text, object_pairs_hook=theirs.no_twins), "bringup/jacks.json")
        print("the route layer reads it: %d jacks" % len(got.names()))
    print("\n".join(bad) or "%d jacks; five planted faults found" % len(t["jacks"]))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
