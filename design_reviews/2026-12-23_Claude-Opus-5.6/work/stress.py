"""C4: resistors that a voltage or a current can load, against their size's rating:  python3 stress.py NETLIST PROJECT_DIR
Series resistors in signals are left out: what they carry is set by the pins they join, not by their ends' largest voltages."""
import re, sys, json
from net import load
P, N = load(sys.argv[1]); R = sys.argv[2]
desc = {x["componentCode"]: str(x.get("describe") or "") for v in json.load(open(R + "/tools/jlc_cache.json")).values() if isinstance(v, dict) for x in v.get("list") or []}          # not in git: mfg/make_release.py asks for it
says = {k: v.get("says", "") for k, v in json.load(open(R + "/gen/passives.json")).items() if isinstance(v, dict)}          # JLCPCB's description of each code
def val(v):
    m = re.match(r"^(\d+)(?:([mRkM])(\d*))?$", v.split()[0])
    return float(m[1] + "." + (m[3] or "0")) * {"m": 1e-3, "R": 1, "k": 1e3, "M": 1e6, None: 1}[m[2]] if m else None
V = [(r"^GND$|^PC_GND$", 0), (r"^12V$|^OUT\d$|^SW_12", 16.1), (r"^12V_", 38.9), (r"^(SUP\d|S\d_VO|VBUS[5-8]|VBSW[5-8])$", 22), (r"^(VBUS[1-4]|VBSW[1-4]|CC\d[AB])$", 20), (r"^5V", 5.5), (r"^VIN\d", 100)]
v_of = lambda n: next((v for p, v in V if re.search(p, n)), 3.45)
AMPS = {"R205": (21, "input trip"), "R235": (11, "5 V trip")}
for n in range(1, 5): AMPS["R1%d05" % n] = (2.22, "fuse's limit"); AMPS["R1%d11" % (n + 4)] = (5.52, "fuse's limit"); AMPS["R3%d06" % n] = (6.05, "monitor's limit at 5 A")
for n in range(1, 9): AMPS["R2%d03" % n] = (3.95, "fuse's limit")
RATE = {"0402": .0625, "0603": .1, "0805": .125, "1206": .25}
rows = []
for r, i in P.items():
    if not re.match(r"^R\d", r) or len(i["pins"]) != 2: continue
    v = val(i["value"]); a, b = [q[0] for q in i["pins"].values()]; m = re.search(r"_(\d{4})_", i["foot"]); t = says.get("R %s %s" % (i["value"], m[1] if m else "")) or desc.get(i["fields"].get("LCSC"), "")
    w = re.search(r"(\d+(?:\.\d+)?)\s*(m?)W\b", t); rated = float(w[1]) * (1e-3 if w and w[2] else 1) if w else RATE.get(m[1], .0625) if m else None
    if r in AMPS: p, why = AMPS[r][0] ** 2 * v, "%.3g A, %s" % AMPS[r]
    elif "GND" in (a, b) or re.match(r"CC\d[AB]$", a) or re.match(r"CC\d[AB]$", b):
        u = max(v_of(a), v_of(b)); p, why = u * u / v, "%g V" % u
    else: continue
    rows.append((p / rated, p, rated, "code" if w else "size", r, i["value"], m[1] if m else "", a, b, why))
print("| share | resistor | load | rated (from) | between | with |\n|---|---|---|---|---|---|"); seen = set()
for s, p, rt, f, r, v, z, a, b, why in sorted(rows, reverse=True):
    k = (v, z, re.sub(r"\d+", "#", a), re.sub(r"\d+", "#", b))
    if k in seen or s < .2: continue
    seen.add(k); print("| %.0f %%%s | %s %s %s | %.0f mW | %g W (%s) | %s, %s | %s |" % (100 * s, " **LOOK**" if s > .9 else "", r, v, z, 1e3 * p, rt, f, a, b, why))
