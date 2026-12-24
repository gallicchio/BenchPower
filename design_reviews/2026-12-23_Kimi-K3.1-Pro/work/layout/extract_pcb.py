#!/usr/bin/env python3
"""Read-only extraction of the placed PCB; writes audit evidence beside this script."""
import collections
import csv
import json
import math
import os
import sys
import pcbnew

ROOT = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.abspath(sys.argv[1])
b = pcbnew.LoadBoard(PCB)
MM = pcbnew.ToMM
xy = lambda p: [round(MM(p.x), 6), round(MM(p.y), 6)]
size = lambda p: [round(MM(p.x), 6), round(MM(p.y), 6)]

components = []
pads = []
for f in b.GetFootprints():
    ref = f.GetReference()
    pos = xy(f.GetPosition())
    fp = {
        "ref": ref, "value": f.GetValue(), "footprint": f.GetFPIDAsString(),
        "at": pos + [round(f.GetOrientationDegrees(), 6)], "layer": f.GetLayerName(),
        "properties": {}, "pads": [],
    }
    for p in f.Pads():
        d = {
            "ref": ref, "number": p.GetNumber(), "net": p.GetNetname(),
            "at": xy(p.GetPosition()), "local": xy(p.GetFPRelativePosition()),
            "size": size(p.GetSize()), "drill": size(p.GetDrillSize()),
            "layers": [b.GetLayerName(l) for l in p.GetLayerSet().CuStack()],
            "attribute": int(p.GetAttribute()), "shape": int(p.GetShape()),
            "mask_margin": None if p.GetLocalSolderMaskMargin() is None else round(MM(p.GetLocalSolderMaskMargin()), 6),
        }
        fp["pads"].append(d)
        pads.append(d)
    components.append(fp)

tracks = []
vias = []
for t in b.GetTracks():
    if t.GetClass() == "PCB_VIA":
        vias.append({"net": t.GetNetname(), "at": xy(t.GetPosition()),
                     "diameter": round(MM(t.GetWidth(pcbnew.F_Cu)), 6), "drill": round(MM(t.GetDrill()), 6),
                     "layers": [b.GetLayerName(t.TopLayer()), b.GetLayerName(t.BottomLayer())]})
    else:
        tracks.append({"net": t.GetNetname(), "layer": b.GetLayerName(t.GetLayer()),
                       "start": xy(t.GetStart()), "end": xy(t.GetEnd()), "width": round(MM(t.GetWidth()), 6)})

for v in vias:
    p = pcbnew.VECTOR2I(pcbnew.FromMM(v["at"][0]), pcbnew.FromMM(v["at"][1]))
    hits = []
    for f in b.GetFootprints():
        for pad in f.Pads():
            if (pad.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH
                    and (pad.IsOnLayer(pcbnew.F_Cu) or pad.IsOnLayer(pcbnew.B_Cu)) and pad.HitTest(p)):
                hits.append(f"{f.GetReference()}.{pad.GetNumber()}({pad.GetNetname()})")
    v["in_pads"] = hits

zones = []
for z in b.Zones():
    fills = []
    for l in z.GetLayerSet().CuStack():
        poly = z.GetFilledPolysList(l)
        fills.append({"layer": b.GetLayerName(l), "outlines": poly.OutlineCount(),
                      "area_mm2": round(poly.Area(), 6)})
    zones.append({"name": z.GetZoneName(), "net": z.GetNetname(), "rule_area": z.GetIsRuleArea(),
                  "priority": z.GetAssignedPriority(), "fills": fills})

with open(os.path.join(ROOT, "pcb_inventory.json"), "w") as f:
    json.dump({"source": PCB, "components": components, "tracks": tracks, "vias": vias, "zones": zones}, f, indent=2)

fields = ["ref", "value", "footprint", "x", "y", "rotation", "side", "pad1_x", "pad1_y", "pad1_local_x", "pad1_local_y", "pad1_net", "pad_numbers"]
with open(os.path.join(ROOT, "footprints.tsv"), "w", newline="") as f:
    w = csv.DictWriter(f, fields, delimiter="\t"); w.writeheader()
    for c in sorted(components, key=lambda c: c["ref"]):
        p1 = next((p for p in c["pads"] if p["number"] == "1"), None)
        w.writerow({"ref": c["ref"], "value": c["value"], "footprint": c["footprint"],
                    "x": c["at"][0], "y": c["at"][1], "rotation": c["at"][2], "side": c["layer"],
                    "pad1_x": p1["at"][0] if p1 else "", "pad1_y": p1["at"][1] if p1 else "",
                    "pad1_local_x": p1["local"][0] if p1 else "", "pad1_local_y": p1["local"][1] if p1 else "",
                    "pad1_net": p1["net"] if p1 else "", "pad_numbers": ",".join(p["number"] for p in c["pads"])})

with open(os.path.join(ROOT, "via_in_pad.tsv"), "w", newline="") as f:
    w = csv.writer(f, delimiter="\t"); w.writerow(["net", "x", "y", "diameter", "drill", "pads"])
    for v in vias:
        if v["in_pads"]:
            w.writerow([v["net"], *v["at"], v["diameter"], v["drill"], ";".join(v["in_pads"])])

by_value = collections.Counter((c["value"], c["footprint"]) for c in components)
with open(os.path.join(ROOT, "component_kinds.tsv"), "w", newline="") as f:
    w = csv.writer(f, delimiter="\t"); w.writerow(["count", "value", "footprint", "references"])
    for (value, footprint), n in sorted(by_value.items()):
        refs = sorted(c["ref"] for c in components if c["value"] == value and c["footprint"] == footprint)
        w.writerow([n, value, footprint, ",".join(refs)])

summary = {
    "footprints": len(components), "tracks": len(tracks), "vias": len(vias), "zones": len(zones),
    "via_sizes": {"%g/%g" % k: n for k, n in collections.Counter((v["diameter"], v["drill"]) for v in vias).items()},
    "vias_in_pads": sum(bool(v["in_pads"]) for v in vias),
    "pads_with_vias": len({p for v in vias for p in v["in_pads"]}),
    "components_with_via_in_pad": sorted({p.split(".")[0] for v in vias for p in v["in_pads"]}),
    "track_widths": dict(collections.Counter(t["width"] for t in tracks)),
    "layer_tracks": dict(collections.Counter(t["layer"] for t in tracks)),
    "api_via_members": [x for x in dir(next(t for t in b.GetTracks() if t.GetClass() == "PCB_VIA")) if any(k in x.lower() for k in ("fill", "cap", "tent", "plug"))],
}
with open(os.path.join(ROOT, "extraction_summary.json"), "w") as f:
    json.dump(summary, f, indent=2)
print(json.dumps(summary, indent=2))
