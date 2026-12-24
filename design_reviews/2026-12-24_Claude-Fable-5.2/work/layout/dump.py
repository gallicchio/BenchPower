# Overview of the routed board: layers, tracks, vias, zones. Reads only.
import pcbnew, sys, collections
B = pcbnew.LoadBoard("hardware/BenchPower.kicad_pcb")
OX, OY = 50.0, 30.0
mm = pcbnew.ToMM
def xy(p): return (round(mm(p.x)-OX,3), round(mm(p.y)-OY,3))
print("layers:", [B.GetLayerName(l) for l in B.GetEnabledLayers().CuStack()])
ds = B.GetDesignSettings()
print("min track", mm(ds.m_TrackMinWidth), "min clearance", mm(ds.m_MinClearance), "min via", mm(ds.m_ViasMinSize), "min hole", mm(ds.m_MinThroughDrill), "edge", mm(ds.m_CopperEdgeClearance), "h2h", mm(ds.m_HoleToHoleMin), "holeclr", mm(ds.m_HoleClearance))
tw = collections.Counter(); vias = collections.Counter()
for t in B.GetTracks():
    if t.GetClass() == "PCB_VIA":
        vias[(mm(t.GetWidth(pcbnew.F_Cu)), mm(t.GetDrillValue()), t.GetViaType())] += 1
    else:
        tw[(B.GetLayerName(t.GetLayer()), mm(t.GetWidth()))] += 1
print("track widths by layer:")
for k in sorted(tw): print("  ", k, tw[k])
print("vias (pad, drill, type):")
for k in sorted(vias): print("  ", k, vias[k])
print("zones:")
for z in B.Zones():
    for l in z.GetLayerSet().Seq():
        try:
            poly = z.GetFilledPolysList(l)
            area = poly.Area()/1e12
            n = poly.OutlineCount()
        except Exception as e:
            area = -1; n = -1
        bb = z.GetBoundingBox()
        print("  %-14s %-8s prio %d  area %8.1f mm2  islands %3d  bbox (%.1f,%.1f)-(%.1f,%.1f) conn %s minw %.3f clr %.3f rule=%s keep=%s" % (
            z.GetNetname(), B.GetLayerName(l), z.GetAssignedPriority(), area, n, mm(bb.GetLeft())-OX, mm(bb.GetTop())-OY, mm(bb.GetRight())-OX, mm(bb.GetBottom())-OY,
            z.GetPadConnection(), mm(z.GetMinThickness()), mm(z.GetLocalClearance().value() if hasattr(z.GetLocalClearance(),'value') and z.GetLocalClearance().has_value() else 0) if True else 0, z.GetIsRuleArea(), z.GetZoneName()))
