#!/usr/bin/env python3
"""The board file as JSON, for the measurements of this review: pads with their true outlines, tracks, vias, filled zones, courtyards, fab outlines, silkscreen texts.
Millimetres from the board's top left corner.   python3 dump_board.py OUT.json  (from the repository's root)"""
import json, os, subprocess, sys
ROOT = os.getcwd()
sys.path.insert(0, os.path.join(ROOT, "tools"))
if "--inside" not in sys.argv:
    import kienv
    sys.exit(subprocess.call(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], cwd=ROOT))
import pcbnew
b = pcbnew.LoadBoard(os.path.join(ROOT, "hardware", "BenchPower.kicad_pcb"))
MM = pcbnew.ToMM
P = lambda v: [round(MM(v.x) - 50, 4), round(MM(v.y) - 30, 4)]
def poly(ps):
    out = []
    for i in range(ps.OutlineCount()):
        o = ps.Outline(i)
        out.append([[P(o.CPoint(k)) for k in range(o.PointCount())]] + [[P(ps.Hole(i, h).CPoint(k)) for k in range(ps.Hole(i, h).PointCount())] for h in range(ps.HoleCount(i))])
    return out
CU = [l for l in b.GetEnabledLayers().CuStack()]
D = dict(layers=[b.GetLayerName(l) for l in CU], parts=[], tracks=[], vias=[], zones=[], texts=[], edge=[])
for f in b.GetFootprints():
    q = dict(ref=f.GetReference(), value=f.GetValue(), fp=str(f.GetFPID().GetLibItemName()), at=P(f.GetPosition()), rot=f.GetOrientationDegrees(), back=f.IsFlipped(), pads=[], fab=[], silk=[])
    for p in f.Pads():
        e = dict(num=p.GetNumber(), net=p.GetNetname(), at=P(p.GetPosition()), drill=[round(MM(p.GetDrillSize().x), 3), round(MM(p.GetDrillSize().y), 3)], kind=int(p.GetAttribute()), shape={}, layers=[b.GetLayerName(l) for l in p.GetLayerSet().Seq()], rot=p.GetOrientationDegrees())
        for l in CU:
            if p.IsOnLayer(l) and (p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH):
                ps = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(ps, l, 0, pcbnew.FromMM(0.005), pcbnew.ERROR_OUTSIDE); e["shape"][b.GetLayerName(l)] = poly(ps)
        for l, n in ((pcbnew.F_Mask, "F.Mask"), (pcbnew.B_Mask, "B.Mask"), (pcbnew.F_Paste, "F.Paste")):
            if p.IsOnLayer(l):
                ps = pcbnew.SHAPE_POLY_SET()
                m = p.GetSolderMaskExpansion(l) if n != "F.Paste" else 0
                p.TransformShapeToPolygon(ps, pcbnew.F_Cu if n[0] == "F" else pcbnew.B_Cu, m, pcbnew.FromMM(0.005), pcbnew.ERROR_OUTSIDE)
                e["shape"][n] = poly(ps)
        q["pads"].append(e)
    for g in f.GraphicalItems():
        n = b.GetLayerName(g.GetLayer())
        if n in ("F.Fab", "F.Silkscreen", "F.Courtyard", "B.Silkscreen") and g.GetClass() == "PCB_SHAPE":
            bb = g.GetBoundingBox(); q["silk" if "Silk" in n else "fab"].append([n, P(bb.GetOrigin()), P(bb.GetEnd())])
    c = f.GetCourtyard(pcbnew.F_CrtYd); q["court"] = poly(c)
    D["parts"].append(q)
for t in b.GetTracks():
    if t.GetClass() == "PCB_VIA":
        D["vias"].append([t.GetNetname(), P(t.GetPosition()), round(MM(t.GetWidth(pcbnew.F_Cu)), 3), round(MM(t.GetDrillValue()), 3)])
    else:
        D["tracks"].append([t.GetNetname(), b.GetLayerName(t.GetLayer()), P(t.GetStart()), P(t.GetEnd()), round(MM(t.GetWidth()), 4)])
for z in b.Zones():
    if not z.GetIsRuleArea():
        for l in z.GetLayerSet().Seq():
            D["zones"].append([z.GetNetname(), b.GetLayerName(l), z.GetZoneName(), poly(z.GetFilledPolysList(l))])
for d in list(b.GetDrawings()) + [x for f in b.GetFootprints() for x in [f.Reference(), f.Value()] + [g for g in f.GraphicalItems() if "TEXT" in g.GetClass()]]:
    n = b.GetLayerName(d.GetLayer())
    if "TEXT" in d.GetClass() or d.GetClass() == "PCB_FIELD":
        if d.IsVisible():
            bb = d.GetBoundingBox(); D["texts"].append([n, d.GetShownText(True), P(bb.GetOrigin()), P(bb.GetEnd()), round(MM(d.GetTextSize().y), 3)])
    elif n == "Edge.Cuts":
        bb = d.GetBoundingBox(); D["edge"].append([P(bb.GetOrigin()), P(bb.GetEnd())])
json.dump(D, open(sys.argv[-1], "w"))
print(len(D["parts"]), "parts", len(D["tracks"]), "tracks", len(D["vias"]), "vias", len(D["zones"]), "fills", len(D["texts"]), "texts")
