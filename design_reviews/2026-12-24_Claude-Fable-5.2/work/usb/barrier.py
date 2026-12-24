"""barrier.py : the nearest copper of the PC's side to copper of any other net, on every copper layer (pcbnew; reads only).
Pads, tracks, vias and the filled areas of zones; distances between outlines, by pcbnew's own polygon distance."""
import os
import pcbnew
B = pcbnew.LoadBoard(os.path.expanduser("~/pcbs/BenchPower/hardware/BenchPower.kicad_pcb"))
layers = [l for l in B.GetEnabledLayers().Seq() if pcbnew.IsCopperLayer(l)]
import sys
if len(sys.argv) > 1: layers = [l for l in layers if B.GetLayerName(l) in sys.argv[1:]]
def poly(item, layer):
    s = pcbnew.SHAPE_POLY_SET()
    item.TransformShapeToPolygon(s, layer, 0, 5000, pcbnew.ERROR_INSIDE)
    return s
box = pcbnew.BOX2I(pcbnew.VECTOR2I(pcbnew.FromMM(50), pcbnew.FromMM(30 + 30)), pcbnew.VECTOR2I(pcbnew.FromMM(45), pcbnew.FromMM(40)))   # x 0..45, y 30..70 of the board
best = {}
for layer in layers:
    pc, other = [], []
    items = list(B.GetTracks()) + [p for f in B.GetFootprints() for p in f.Pads()]
    for it in items:
        if not it.IsOnLayer(layer) or not box.Intersects(it.GetBoundingBox()): continue
        n = it.GetNetname()
        (pc if n.startswith("PC_") or n.startswith("unconnected-(J100") else other).append((poly(it, layer), n, it))
    for z in B.Zones():
        if not z.IsOnLayer(layer) or z.GetIsRuleArea(): continue
        f = z.GetFilledPolysList(layer)
        if f.OutlineCount() == 0 or not box.Intersects(z.GetBoundingBox()): continue
        (pc if z.GetNetname().startswith("PC_") else other).append((pcbnew.SHAPE_POLY_SET(f), z.GetNetname(), z))
    m = (1e9, None)
    for a, na, ia in pc:
        ba = a.BBox()
        for b, nb, ib in other:
            bb = b.BBox()
            if ba.Distance(bb) > m[0] or (not nb and ib.GetClass() == "PAD"): continue
            d = 1e9
            for i in range(a.OutlineCount()):
                o = a.Outline(i)
                for j in range(o.PointCount()):
                    p = o.CPoint(j)
                    d = min(d, 0 if b.Contains(p) else (b.Outline(0).Distance(p) if b.OutlineCount() == 1 else min(b.Outline(k).Distance(p) for k in range(b.OutlineCount()))))
            for i in range(b.OutlineCount()):
                o = b.Outline(i)
                for j in range(o.PointCount()):
                    p = o.CPoint(j)
                    d = min(d, 0 if a.Contains(p) else min(a.Outline(k).Distance(p) for k in range(a.OutlineCount())))
            if d < m[0]: m = (d, (na, ia.GetClass(), nb, ib.GetClass(), ib.GetParentFootprint().GetReference() if ib.GetClass() == "PAD" else ""))
    print("%-7s PC items %3d, others %4d: nearest %.2f mm %s" % (B.GetLayerName(layer), len(pc), len(other), m[0] / 1e6, m[1]))
