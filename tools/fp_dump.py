#!/usr/bin/env python3
"""Every footprint the model uses, measured by KiCad: pads (number, x, y, w, h, drill, unplated hole?, custom or plain shape) and courtyard, at rot 0.

    python3 tools/fp_dump.py      writes build/footprints.json (runs itself under KiCad's Python)
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, "gen")]
import kienv                                                                                               # noqa: E402

if "--inside" not in sys.argv:
    import blocks, model, sch
    c = blocks.build(model.Circuit("x"))
    os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
    json.dump(sorted({sch.foot(i.type) for i in c.parts.values()}), open(os.path.join(ROOT, "build", "footprint_names.json"), "w"))
    sys.exit(__import__("subprocess").call(kienv.python() + [os.path.abspath(__file__), "--inside"]))
import pcbnew                                                                                              # noqa: E402
names = json.load(open(os.path.join(ROOT, "build", "footprint_names.json")))
out = {}
mm = lambda v: round(v / 1e6, 4)                                                                           # noqa: E731
for f in names:
    lib, name = f.split(":")
    path = os.path.join(ROOT, "hardware", "lib", "BenchPower.pretty") if lib == "BenchPower" else os.path.join(kienv.share(), "footprints", lib + ".pretty")
    fp = pcbnew.FootprintLoad(path, name)
    if fp is None:
        raise SystemExit("no footprint " + f)
    pads = []
    for p in fp.Pads():
        b = p.GetBoundingBox()
        pads.append([p.GetNumber(), mm(b.GetCenter().x), mm(b.GetCenter().y), mm(b.GetWidth()), mm(b.GetHeight()), mm(p.GetDrillSize().x), p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH,
                     "custom" if p.GetShape() == pcbnew.PAD_SHAPE_CUSTOM else "plain"])
    cy = fp.GetCourtyard(pcbnew.F_CrtYd)
    if cy.OutlineCount():
        b = cy.BBox()
        c = [mm(b.GetLeft()), mm(b.GetTop()), mm(b.GetRight()), mm(b.GetBottom())]
    else:
        xs = [v for p in pads for v in (p[1] - p[3] / 2, p[1] + p[3] / 2)]
        ys = [v for p in pads for v in (p[2] - p[4] / 2, p[2] + p[4] / 2)]
        c = [min(xs) - 0.25, min(ys) - 0.25, max(xs) + 0.25, max(ys) + 0.25]
    out[f] = dict(pads=pads, court=c)
json.dump(out, open(os.path.join(ROOT, "build", "footprints.json"), "w"))
print("%d footprints measured" % len(out))
