import pcbnew, collections
B = pcbnew.LoadBoard("hardware/BenchPower.kicad_pcb")
OX, OY = 50.0, 30.0
mm = pcbnew.ToMM
zs = list(B.Zones())
print(len(zs), "zones")
rows = []
for z in zs:
    for l in z.GetLayerSet().Seq():
        poly = z.GetFilledPolysList(l)
        bb = z.GetBoundingBox()
        rows.append((B.GetLayerName(l), z.GetNetname(), z.GetAssignedPriority(), poly.Area()/1e12, poly.OutlineCount(), sum(poly.HoleCount(i) for i in range(poly.OutlineCount())),
                     mm(bb.GetLeft())-OX, mm(bb.GetTop())-OY, mm(bb.GetRight())-OX, mm(bb.GetBottom())-OY, z.GetPadConnection(), z.GetIsRuleArea(), z.GetZoneName(), mm(z.GetMinThickness())))
for r in sorted(rows):
    if r[0] == "F.Cu" and not r[11] and r[1] not in ("GND","PC_GND","PC_VBUS"): continue
    print("%-7s %-12s prio %3d area %8.1f outl %3d holes %5d bbox (%.1f,%.1f)-(%.1f,%.1f) conn %d rule %s minw %.2f  %s" % (r[:12] + (r[13], r[12])))
