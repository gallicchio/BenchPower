#!/usr/bin/env python3
"""Build exhaustive orientation candidate tables and unique placed-land maps."""
import collections, csv, json, os
R = os.path.dirname(os.path.abspath(__file__))
x = json.load(open(os.path.join(R, "pcb_inventory.json")))

def wanted(c):
    if c["ref"].startswith(("U", "J", "D", "Q")): return True
    return c["ref"].startswith("C") and "CP_Elec" in c["footprint"]

cs = sorted((c for c in x["components"] if wanted(c)), key=lambda c: c["ref"])
fields = ["ref", "value", "footprint", "x", "y", "rotation", "side", "pad1", "pad1_x", "pad1_y", "pad1_local_x", "pad1_local_y", "pad1_net", "all_pads"]
with open(os.path.join(R, "orientation_candidates.tsv"), "w", newline="") as f:
    w = csv.DictWriter(f, fields, delimiter="\t"); w.writeheader()
    for c in cs:
        p1 = next((p for p in c["pads"] if p["number"] in ("1", "A1")), None)
        w.writerow({"ref": c["ref"], "value": c["value"], "footprint": c["footprint"],
                    "x": c["at"][0], "y": c["at"][1], "rotation": c["at"][2], "side": c["layer"],
                    "pad1": p1["number"] if p1 else "NO_PAD_1", "pad1_x": p1["at"][0] if p1 else "", "pad1_y": p1["at"][1] if p1 else "",
                    "pad1_local_x": p1["local"][0] if p1 else "", "pad1_local_y": p1["local"][1] if p1 else "",
                    "pad1_net": p1["net"] if p1 else "", "all_pads": ",".join(p["number"] or "<blank>" for p in c["pads"])})

kinds = collections.defaultdict(list)
for c in cs: kinds[(c["value"], c["footprint"])].append(c)
out = []
for (value, fp), group in sorted(kinds.items()):
    out.append(f"===== {value} | {fp} | {len(group)} placed =====")
    patterns = collections.defaultdict(list)
    for c in group:
        pattern = tuple((p["number"], *p["local"], *p["size"]) for p in c["pads"])
        patterns[pattern].append(c)
    for pi, (pattern, placed) in enumerate(patterns.items(), 1):
        out.append(f"LAND {pi}: {len(placed)} placement(s)")
        for c in placed:
            p1 = next((p for p in c["pads"] if p["number"] in ("1", "A1")), None)
            out.append(f"  {c['ref']} at {c['at']} {c['layer']} pad1={p1['at'] if p1 else None} local={p1['local'] if p1 else None} net={p1['net'] if p1 else None}")
        exemplar = placed[0]
        for p in exemplar["pads"]:
            out.append(f"    {exemplar['ref']}.{p['number'] or '<blank>'}: local={p['local']} page={p['at']} size={p['size']} net={p['net']}")
        if len(placed) > 1 and (value in ("USB-C", "USB-A", "XT60", "5.5x2.1", "5.08 2P", "SH 1x3", "Qwiic", "2x8") or "CP_Elec" in fp):
            for c in placed[1:]:
                out.append("    " + c["ref"] + " nets: " + ", ".join(f"{p['number'] or '<blank>'}={p['net']}" for p in c["pads"]))
open(os.path.join(R, "orientation_maps.log"), "w").write("\n".join(out) + "\n")
print(f"{len(cs)} orientation candidates in {len(kinds)} manufacturer/land kinds; {sum(1 for c in cs if not any(p['number'] in ('1','A1') for p in c['pads']))} without pad 1")
