# Extract the board's copper into a pickle for analysis outside KiCad's Python. Reads the board only.
import pcbnew, pickle, sys
B = pcbnew.LoadBoard("hardware/BenchPower.kicad_pcb")
OX, OY = 50.0, 30.0
mm = pcbnew.ToMM
def P(p): return (mm(p.x)-OX, mm(p.y)-OY)
CU = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu, pcbnew.B_Cu]
LN = {l: B.GetLayerName(l) for l in CU}
def polys(ps):
    out = []
    for i in range(ps.OutlineCount()):
        o = ps.Outline(i)
        pts = [P(o.CPoint(k)) for k in range(o.PointCount())]
        holes = []
        for h in range(ps.HoleCount(i)):
            ho = ps.Hole(i, h)
            holes.append([P(ho.CPoint(k)) for k in range(ho.PointCount())])
        out.append((pts, holes))
    return out
D = dict(pads=[], tracks=[], vias=[], zones=[], fps=[], edges=[], rules=[])
for fp in B.GetFootprints():
    bb = fp.GetBoundingBox(False)
    D["fps"].append(dict(ref=fp.GetReference(), val=fp.GetValue(), fpid=str(fp.GetFPID().GetLibItemName()), pos=P(fp.GetPosition()), rot=fp.GetOrientationDegrees(),
                         bbox=(mm(bb.GetLeft())-OX, mm(bb.GetTop())-OY, mm(bb.GetRight())-OX, mm(bb.GetBottom())-OY), layer=B.GetLayerName(fp.GetLayer())))
    for pad in fp.Pads():
        ls = [l for l in CU if pad.IsOnLayer(l)]
        shp = {}
        for l in ls:
            ps = pcbnew.SHAPE_POLY_SET()
            pad.TransformShapeToPolygon(ps, l, 0, 5000, pcbnew.ERROR_INSIDE)
            key = repr(polys(ps))
            shp[LN[l]] = polys(ps)
            if l != ls[0] and shp[LN[l]] == shp[LN[ls[0]]]:
                shp[LN[l]] = None       # same as first
        D["pads"].append(dict(ref=fp.GetReference(), num=pad.GetNumber(), net=pad.GetNetname(), pos=P(pad.GetPosition()), layers=[LN[l] for l in ls], shape=shp,
                              drill=(mm(pad.GetDrillSize().x), mm(pad.GetDrillSize().y)), attr=pad.GetAttribute(), size=(mm(pad.GetSize(ls[0]).x), mm(pad.GetSize(ls[0]).y)) if ls else None,
                              pname=pad.GetPinFunction(), zc=pad.GetLocalZoneConnection()))
for t in B.GetTracks():
    c = t.GetClass()
    if c == "PCB_VIA":
        D["vias"].append(dict(pos=P(t.GetPosition()), dia=mm(t.GetWidth(pcbnew.F_Cu)), drill=mm(t.GetDrillValue()), net=t.GetNetname(), top=B.GetLayerName(t.TopLayer()), bot=B.GetLayerName(t.BottomLayer())))
    elif c == "PCB_ARC":
        D["tracks"].append(dict(a=P(t.GetStart()), b=P(t.GetEnd()), m=P(t.GetMid()), w=mm(t.GetWidth()), layer=LN[t.GetLayer()], net=t.GetNetname()))
    else:
        D["tracks"].append(dict(a=P(t.GetStart()), b=P(t.GetEnd()), w=mm(t.GetWidth()), layer=LN[t.GetLayer()], net=t.GetNetname()))
for z in B.Zones():
    if z.GetIsRuleArea():
        o = z.Outline()
        D["rules"].append(dict(name=z.GetZoneName(), layers=[B.GetLayerName(l) for l in z.GetLayerSet().Seq()], poly=polys(o)))
        continue
    for l in z.GetLayerSet().Seq():
        D["zones"].append(dict(net=z.GetNetname(), layer=B.GetLayerName(l), name=z.GetZoneName(), prio=z.GetAssignedPriority(), conn=z.GetPadConnection(), poly=polys(z.GetFilledPolysList(l)),
                               outline=polys(z.Outline()), minw=mm(z.GetMinThickness()), clr=repr(z.GetLocalClearance()),
                               tgap=mm(z.GetThermalReliefGap()), tspoke=mm(z.GetThermalReliefSpokeWidth())))
for d in B.GetDrawings():
    if d.GetLayer() == pcbnew.Edge_Cuts:
        D["edges"].append(dict(shape=d.GetShape(), a=P(d.GetStart()), b=P(d.GetEnd()), c=P(d.GetCenter()) if d.GetShape() in (pcbnew.SHAPE_T_ARC, pcbnew.SHAPE_T_CIRCLE) else None))
for fp in B.GetFootprints():
    for d in fp.GraphicalItems():
        if d.GetLayer() == pcbnew.Edge_Cuts and d.GetClass() == "PCB_SHAPE":
            D["edges"].append(dict(shape=d.GetShape(), a=P(d.GetStart()), b=P(d.GetEnd()), c=P(d.GetCenter()) if d.GetShape() in (pcbnew.SHAPE_T_ARC, pcbnew.SHAPE_T_CIRCLE) else None, ref=fp.GetReference()))
pickle.dump(D, open(sys.argv[1], "wb"), protocol=2)
print({k: len(v) for k, v in D.items()})
