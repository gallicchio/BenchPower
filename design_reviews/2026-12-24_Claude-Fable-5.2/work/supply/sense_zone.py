#!/usr/bin/env python3
"""sense_zone.py - is the converter's ISP pad (12) joined to the S<n>_VO pour at the chip, or only by its own track to the shunt?
For each supply: the pad's own zone-connection setting, and whether the filled pour on F.Cu touches the pad (the pour's outline against the pad's outline).
Read only.  ~/.local/kicad10/AppDir/AppRun python3.11 -B sense_zone.py"""
import os
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
b = pcbnew.LoadBoard(os.path.join(HERE, "..", "..", "..", "..", "hardware", "BenchPower.kicad_pcb"))
OX, OY = 50.0, 30.0
mm = lambda v: v / 1e6
F = pcbnew.F_Cu
for n in (1, 2, 3, 4):
    u = b.FindFootprintByReference("U3%d00" % n)
    for num in ("11", "12", "13", "26"):
        pad = [p for p in u.Pads() if p.GetNumber() == num][0]
        net = pad.GetNetname()
        c = pad.GetPosition()
        out = []
        for z in b.Zones():
            if z.GetNetname() != net or not z.IsOnLayer(F): continue
            poly = z.GetFilledPolysList(F)
            inside = poly.Contains(pcbnew.VECTOR2I(c.x, c.y))
            # the least distance from the pad's centre to the pour's edge, if the centre is outside
            d = None
            try:
                d = mm(poly.Distance(pcbnew.VECTOR2I(c.x, c.y)))
            except Exception as e:
                d = str(e)[:40]
            out.append("pour prio %d: centre %s, distance to copper %s mm" % (z.GetAssignedPriority(), "INSIDE" if inside else "outside", ("%.3f" % d) if isinstance(d, float) else d))
        print("U3%d00 pad %-2s %-6s at (%.2f, %.2f) local zone connection %s; %s" % (n, num, net, mm(c.x) - OX, mm(c.y) - OY, pad.GetLocalZoneConnection(), "; ".join(out) or "no pour of its net on F.Cu here"))
