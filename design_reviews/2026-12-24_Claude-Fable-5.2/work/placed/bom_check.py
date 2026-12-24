#!/usr/bin/env python3
"""bom_check.py - the BOM and the placement file against the netlist and the placed board; each order code against JLCPCB's record in tools/jlc_cache.json."""
import csv, json, os, re, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..", "..", "..", "..")
sys.path.insert(0, os.path.join(HERE, ".."))
import netdump
from q import FP
parts, nets = netdump.load()
bom = list(csv.DictReader(open(os.path.join(ROOT, "mfg/release/BenchPower_revA_bom.csv"), encoding="utf-8")))
cpl = list(csv.DictReader(open(os.path.join(ROOT, "mfg/release/BenchPower_revA_cpl_jlcpcb_upload.csv"), encoding="utf-8")))
cache = json.load(open(os.path.join(ROOT, "tools/jlc_cache.json"), encoding="utf-8"))
# index the cache by component code
rec = {}
def walk(o):
    if isinstance(o, dict):
        if "componentCode" in o and o.get("componentCode"): rec.setdefault(o["componentCode"], o)
        for v in o.values(): walk(v)
    elif isinstance(o, list):
        for v in o: walk(v)
walk(cache)
seen = collections.Counter(); bomref = {}
for line in bom:
    for r in line["Designator"].split(","):
        seen[r] += 1; bomref[r] = line
print("BOM lines", len(bom), "references", len(seen), "netlist parts", len(parts), "board footprints", len(FP))
print(" in netlist, not in BOM:", sorted(set(parts) - set(seen)))
print(" in BOM, not in netlist:", sorted(set(seen) - set(parts)))
print(" twice in BOM:", [r for r, n in seen.items() if n > 1])
print(" dnp in netlist:", [r for r, p in parts.items() if p["dnp"]])
print(" BOM lines without a code:", [l["Designator"][:40] for l in bom if not l["JLCPCB Part #"].strip()])
c = collections.Counter(l["Designator"] for l in cpl)
print("CPL rows", len(cpl), " not in CPL:", sorted(set(parts) - set(c)), " extra:", sorted(set(c) - set(parts)), " twice:", [r for r, n in c.items() if n > 1], " layers:", collections.Counter(l["Layer"] for l in cpl))
# value / footprint / code agree with the netlist?
bad = 0
for r, p in parts.items():
    l = bomref.get(r)
    if not l: continue
    if l["Comment"] != p["value"] or l["Footprint"] != p["footprint"].split(":")[-1] or (p["lcsc"] and p["lcsc"] != l["JLCPCB Part #"]):
        bad += 1; print("  differs:", r, l["Comment"], p["value"], l["Footprint"], p["footprint"], l["JLCPCB Part #"], p["lcsc"])
print("BOM lines whose value/footprint/code differ from the netlist:", bad)
# placement positions against the board
worst = 0; rotdiff = collections.Counter()
for l in cpl:
    f = FP[l["Designator"]]
    x = float(l["Mid X"].replace("mm", "")); y = float(l["Mid Y"].replace("mm", ""))
    worst = max(worst, abs(x - f["x"]), abs(abs(y) - f["y"]))
    rotdiff[(f["fpid"].split(":")[-1], (float(l["Rotation"]) - f["rot"]) % 360)] += 1
print("worst |CPL position - footprint origin| mm:", round(worst, 4), "(y sign in file:", cpl[0]["Mid Y"], ")")
if "-v" in sys.argv:
    for k, n in sorted(rotdiff.items()): print("   rotation offset", k, n)
if "-c" in sys.argv:
    for l in bom:
        code = l["JLCPCB Part #"]; o = rec.get(code)
        d = (o.get("componentModelEn", "?"), o.get("componentSpecificationEn", "?"), o.get("componentBrandEn", "?"), (o.get("describe") or "")[:110], o.get("componentLibraryType"), o.get("stockCount")) if o else ("NOT IN CACHE",)
        print(f"{l['Comment']:<14} {l['Footprint'][:38]:<38} {code:<10} n={len(l['Designator'].split(',')):<3} -> ", " | ".join(str(x) for x in d))
