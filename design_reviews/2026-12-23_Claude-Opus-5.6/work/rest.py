"""Where every line that an expander drives rests while the expander's pins are inputs (after reset, with ALL OFF pressed, with a blank controller):  python3 rest.py NETLIST"""
import re, sys
from net import load
P, N = load(sys.argv[1])
def ohms(v):
    m = re.match(r"(\d+)([kRM])(\d*)$", v); return float(m.group(1) + "." + (m.group(3) or "0")) * {"R": 1, "k": 1e3, "M": 1e6}[m.group(2)]
FIX = {"GND": 0.0, "3V3": 3.33, "5V": 5.1}
def star(net, seen=()):
    """The Thevenin voltage and resistance of a net through its resistors (trees only)."""
    G = I = 0.0
    for r, p in N[net]:
        if r[0] == "R" and r not in seen and len(P[r]["pins"]) == 2:
            o = [q for k, (q, _) in P[r]["pins"].items() if k != p][0]; v = ohms(P[r]["value"]) if re.match(r"\d+[kRM]\d*$", P[r]["value"]) else None
            if v is None: continue
            if o in FIX: G += 1 / v; I += FIX[o] / v
            elif len(N[o]) < 40:
                V, R = star(o, seen + (r,))
                if R is not None: G += 1 / (v + R); I += V / (v + R)
    return (I / G, 1 / G) if G else (None, None)
LEAK = 1e-6                                      # TCA6416A, TCA9539: +-1 uA at a pin that is an input (their data sheets, electrical characteristics)
kinds = {}
for u in ("U500", "U501", "U502", "U503", "U504"):
    for p, (net, f) in P[u]["pins"].items():
        if re.match(r"P[01]\d_", f):
            v, r = star(net); k = re.sub(r"\d(?=[AB]?_|$)", "#", re.sub(r"_\d$", "_#", net), count=1); k = re.sub(r"\d", "#", net)
            ends = sorted({"%s.%s" % (P[x]["value"], P[x]["pins"][q][1].rsplit("_", 1)[0]) for x, q in N[net] if x[0] in "UQ" and x != u} |
                          {"%s.%s" % (P[y]["value"], P[y]["pins"][z][1].rsplit("_", 1)[0]) for x, q in N[net] if x[0] == "R" for k2, (o, _) in P[x]["pins"].items() if o != net and len(N[o]) < 40 for y, z in N[o] if y[0] in "UQ"})
            kinds.setdefault((k, None if v is None else round(v, 2), None if r is None else round(r / 1e3, 1), " ".join(ends)), []).append(net)
print("| lines | how many | rests at (V) | through (k) | with 1 uA of leakage (V) | reaches |\n|---|---|---|---|---|---|")
for (k, v, r, e), l in sorted(kinds.items()):
    print("| %s | %d | %s | %s | %s | %s |" % (k, len(l), v, r, "" if r is None else "%.2f to %.2f" % (v - LEAK * r * 1e3, v + LEAK * r * 1e3), e))
