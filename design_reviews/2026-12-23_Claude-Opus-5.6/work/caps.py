"""C4: every capacitor's rated voltage, from JLCPCB's description of the ordered code, against the most its net can carry:  python3 caps.py NETLIST PROJECT_DIR"""
import json, re, sys, collections
from net import load
P, N = load(sys.argv[1]); R = sys.argv[2]
desc = {}
for k, v in json.load(open(R + "/tools/jlc_cache.json")).items():
    for x in v.get("list", []) if isinstance(v, dict) else []:
        desc[x["componentCode"]] = " ".join(str(x.get(q) or "") for q in ("describe", "componentModelEn", "componentSpecificationEn", "componentBrandEn")) + " " + json.dumps(x.get("attributes") or "")
pas = json.load(open(R + "/gen/passives.json"))
MOST = [(r"^GND$|^PC_GND$", 0), (r"^12V$", 16.1), (r"^12V_", 38.9), (r"^IN_CAP$", 36), (r"^HG", 36), (r"^OUT\d$", 16.1), (r"^SUP\d$|^S\d_VO$|^VBUS[5-8]$|^VBSW[5-8]$", 22), (r"^S\d_SW", 27), (r"^S\d_B", 27), (r"^VBUS[1-4]$|^VBSW[1-4]$", 20), (r"^5V|^SW_5V|^PC_", 5.5),
        (r"^SW_3V3$", 16.1), (r"^BST_", 21.5), (r"^1V1_|^H._CR$|^H._PLL$", 1.3), (r"^CC\d|_LVL$", 5), (r"^DVDT_", 30), (r"^S\d_VCC$", 5.5), (r"^OV_", 6.5), (r"", 5.5)]
most = lambda n: next(v for p, v in MOST if re.search(p, n))
rows = collections.defaultdict(list)
for r, i in P.items():
    if r[0] != "C" or not r[1].isdigit(): continue
    a, b = [i["pins"][k][0] for k in ("1", "2")]
    boot = {a[:4], b[:4]} and any(re.search(r"B[12]$|^BST|CAP$", n) for n in (a, b))
    v = 6 if boot and "IN_CAP" not in (a, b) else 15 if boot else 12 if {a, b} == {"HGATE", "12V_SW"} else max(most(a), most(b)) if "GND" in a + b else abs(most(a) - most(b)) or most(a)
    m = re.search(r"C_(\d{4})_RPi_wide|_(\d{4})_", i["foot"]); size = (m.group(1) or m.group(2)) if m else i["foot"].split(":")[-1]
    code = i["fields"].get("LCSC") or next((q.get("lcsc") or q.get("code") or (q if isinstance(q, str) else "") for k, q in pas.items() if k == "C %s %s%s" % (i["value"], size, " wide" if "wide" in i["foot"] else "")), "") if True else ""
    rows[i["value"], size, code if isinstance(code, str) else str(code)].append((v, r, a, b))
print("| capacitor | code | how many | rated | the most on it (V) | where | share |\n|---|---|---|---|---|---|---|")
bad = 0
for (val, size, code), l in sorted(rows.items(), key=lambda q: -max(q[1])[0]):
    t = desc.get(code, ""); m = re.findall(r"(\d+(?:\.\d+)?)\s*(k?)V\b", t); rated = min([float(x) * (1e3 if k else 1) for x, k in m], default=None)
    v, r, a, b = max(l); share = v / rated if rated else None; no = share is None or share > (0.9 if val.endswith("u") and size[0] == "C" else 1.0); bad += no
    print("| %s %s | %s | %d | %s | %g | %s, %s | %s%s |" % (val, size, code or "?", len(l), "%g V" % rated if rated else "not found", v, r, a if a != "GND" else b, "" if share is None else "%.0f %%" % (100 * share), " **LOOK**" if no else ""))
print("\n%d to look at" % bad)
