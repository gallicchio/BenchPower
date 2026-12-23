#!/usr/bin/env python3
"""Which line of an expander, and which channel of a multiplexer, each net should take:  python3 tools/assign_pins.py [--write]

The lines of a chip are all alike, and the firmware's tables are generated, so the layout may choose. The choice whose straight
wires have the smallest total length has no two of them crossing (if two crossed, exchanging their ends would be shorter), and that is
an assignment problem. --write puts it in gen/pins.py; then the model, the schematic, the firmware's tables and the chips' tiles
have to follow (build.py does all of it). Needs scipy; a build does not.
"""
import json, math, os, re, sys
from scipy.optimize import linear_sum_assignment
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, "gen", "place"), os.path.join(ROOT, "gen"), HERE]
import floorplan, pins, sch, solve, tiles                                                                  # noqa: E402

c, F = solve.circuit(), solve.footprints()
where = floorplan.positions(tiles.tiles(c), floorplan.answers())


def spots(ref):
    x, y, rot = where[ref]
    a = math.radians(rot)
    return {num: (x + px * math.cos(a) + py * math.sin(a), y - px * math.sin(a) + py * math.cos(a)) for num, px, py, *_ in F[sch.foot(c.parts[ref].type)]["pads"]}


def chip(kind, net):
    return next(r for r, i in c.parts.items() if i.value.startswith(kind) and net in i.net.values())


pads = {}
for r in where:
    s = spots(r)
    for num, n in c.parts[r].net.items():
        if n and num in s:
            pads.setdefault(n, []).append((r, *s[num]))
order, before, after = {}, 0, 0
jobs = [(x, chip(k[:6], nets[0]), nets, "P%d%d") for x, (_, _, k, nets) in pins.EXPANDER.items()] + [("MUX%d" % (i + 1), chip("74HC4067", "MUX%d_OUT" % (i + 1)), m, "Y%d") for i, m in enumerate((pins.MUX1, pins.MUX2))]
for x, ref, nets, form in jobs:
    s, by = spots(ref), {p.name: p.num for p in c.parts[ref].type.pins}
    at = [s[by[form % ((i // 8, i % 8) if form.count("%") == 2 else i)]] for i in range(16)]
    cost = [[(0.0 if i > 13 else 1000.0) if n is None else min(math.hypot(p[0] - q[1], p[1] - q[2]) for q in pads[n] if q[0] != ref) for i, p in enumerate(at)] for n in nets]   # the spare channels last, as they are drawn
    rows, cols = linear_sum_assignment(cost)
    before += sum(cost[i][i] for i in range(16)); after += sum(cost[i][j] for i, j in zip(rows, cols))
    order[x] = [None] * 16
    for i, j in zip(rows, cols):
        order[x][j] = nets[i]
print("%.0f mm of straight wire before, %.0f after" % (before, after))
if "--write" in sys.argv:
    p = os.path.join(ROOT, "gen", "pins.py")
    t = open(p).read()
    new = "ORDER = {\n" + "".join('    "%s": %s,\n' % (x, json.dumps(o).replace("null", "None")) for x, o in order.items()) + "}\n"
    t = re.sub(r"ORDER = \{.*?\}\n(?=# ---- end)", lambda m: new, t, flags=re.S)
    open(p, "w").write(t)
