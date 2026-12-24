#!/usr/bin/env python3
"""Every capacitor: its ordered part's rated voltage (JLCPCB's own description, gen/passives.json and gen/lib.py's codes) against the nets on its two ends.
Prints one line per kind of place (digits in net names replaced by #)."""
import collections, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..", "..", "..")
sys.path.insert(0, HERE)
import netdump
parts, nets = netdump.load()
chosen = json.load(open(os.path.join(ROOT, "gen", "passives.json")))
cache = json.load(open(os.path.join(ROOT, "tools", "jlc_cache.json")))
bom = {}
import csv
for row in csv.DictReader(open(os.path.join(ROOT, "mfg", "release", "BenchPower_revA_bom.csv"))):
    for r in row["Designator"].replace(" ", "").split(","): bom[r] = row
def says(code):
    for k, v in cache.items():
        if isinstance(v, dict) and code in json.dumps(v)[:4000]:
            d = v.get("data", v)
            return json.dumps(d)[:0] or v
    return None
groups = collections.defaultdict(list)
for r, p in parts.items():
    if not r.startswith("C"): continue
    a, b = [p["pins"][k][1] for k in sorted(p["pins"])]
    key = (p["value"], p["footprint"].split(":")[-1], bom[r]["JLCPCB Part #"] if r in bom else "?", re.sub(r"\d+", "#", a) if not re.match(r"^(12V|5V|3V3|GND|1V1)", a) else a, re.sub(r"\d+", "#", b) if not re.match(r"^(12V|5V|3V3|GND|1V1)", b) else b)
    groups[key].append(r)
rate = {}
for k, v in chosen.items():
    m = re.search(r"(\d+(?:\.\d+)?)V", v.get("says", ""))
    rate[v["lcsc"]] = (m.group(1) if m else "?", v.get("says", "")[:60])
for key in sorted(groups, key=lambda k: (k[2], k[3], k[4])):
    v, f, code, a, b = key
    print("%-5s %-18s %-10s %5s V  %-14s %-12s %3d  %s" % (v, f[:18], code, rate.get(code, ("?",))[0], a, b, len(groups[key]), " ".join(sorted(groups[key])[:4])))
