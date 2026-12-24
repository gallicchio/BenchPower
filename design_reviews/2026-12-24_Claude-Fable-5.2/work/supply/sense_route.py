#!/usr/bin/env python3
"""sense_route.py - how the converter's ISP (pad 12) and ISN (pad 13) and the monitor's IN+ / IN- reach the 10 mohm shunt on the routed board: the tracks, vias and zones
of S<n>_VO and SUP<n> near them. Read only.  ~/.local/kicad10/AppDir/AppRun python3.11 -B sense_route.py [n]"""
import sys, os
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
b = pcbnew.LoadBoard(os.path.join(HERE, "..", "..", "..", "..", "hardware", "BenchPower.kicad_pcb"))
n = int(sys.argv[1]) if len(sys.argv) > 1 else 1
OX, OY = 50.0, 30.0
mm = lambda v: v / 1e6
xy = lambda p: "(%.2f, %.2f)" % (mm(p.x) - OX, mm(p.y) - OY)
u, r, m = (b.FindFootprintByReference(x % n) for x in ("U3%d00", "R3%d06", "U3%d01"))
for f in (u, r, m):
    print(f.GetReference(), xy(f.GetPosition()), "rot", f.GetOrientationDegrees())
    for p in f.Pads():
        if p.GetNetname() in ("S%d_VO" % n, "SUP%d" % n):
            print("   pad %-3s %s %-6s size %.2f x %.2f" % (p.GetNumber(), xy(p.GetPosition()), p.GetNetname(), mm(p.GetSize().x), mm(p.GetSize().y)))
for net in ("S%d_VO" % n, "SUP%d" % n):
    print(net)
    for t in b.GetTracks():
        if t.GetNetname() != net: continue
        if t.GetClass() == "PCB_VIA":
            print("   via  %s drill %.2f" % (xy(t.GetPosition()), mm(t.GetDrillValue())))
        else:
            print("   track %-6s %s -> %s  w %.2f  len %.2f" % (b.GetLayerName(t.GetLayer()), xy(t.GetStart()), xy(t.GetEnd()), mm(t.GetWidth()), mm(t.GetLength())))
    for z in b.Zones():
        if z.GetNetname() == net:
            bb = z.GetBoundingBox()
            print("   zone %-6s prio %d  x %.1f..%.1f  y %.1f..%.1f  pad connection %s" % (b.GetLayerName(z.GetFirstLayer()), z.GetAssignedPriority(), mm(bb.GetLeft()) - OX, mm(bb.GetRight()) - OX, mm(bb.GetTop()) - OY, mm(bb.GetBottom()) - OY, z.GetPadConnection()))
