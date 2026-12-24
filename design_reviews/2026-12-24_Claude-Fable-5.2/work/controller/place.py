#!/usr/bin/env python3
"""place.py - where the controllers' parts sit on the routed board: position (mm from the board's top left corner), rotation, and each pad's position and net.
Run: ~/.local/kicad10/AppDir/AppRun python3.11 place.py REF [REF ...]   (reads hardware/BenchPower.kicad_pcb, writes nothing)"""
import os, sys
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
B = pcbnew.LoadBoard(os.path.join(HERE, "..", "..", "..", "..", "hardware", "BenchPower.kicad_pcb"))
OX, OY = 50.0, 30.0
mm = lambda v: v / 1e6
for ref in sys.argv[1:]:
    f = B.FindFootprintByReference(ref)
    if f is None:
        print(ref, "not on the board"); continue
    p = f.GetPosition()
    print("%s %s at (%.3f, %.3f) rot %.1f side %s  fp %s" % (ref, f.GetValue(), mm(p.x) - OX, mm(p.y) - OY, f.GetOrientationDegrees(), "B" if f.IsFlipped() else "F", f.GetFPID().GetLibItemName()))
    for pad in f.Pads():
        q = pad.GetPosition()
        print("    pad %-3s (%.3f, %.3f) rel (%+.3f, %+.3f) %s" % (pad.GetNumber(), mm(q.x) - OX, mm(q.y) - OY, mm(q.x - p.x), mm(q.y - p.y), pad.GetNetname()))
    for g in f.GraphicalItems():
        if g.GetClass() == "PCB_SHAPE" and g.GetShape() == pcbnew.SHAPE_T_CIRCLE:
            c = g.GetCenter()
            print("    circle on %s at (%.3f, %.3f) rel (%+.3f, %+.3f)" % (B.GetLayerName(g.GetLayer()), mm(c.x) - OX, mm(c.y) - OY, mm(c.x - p.x), mm(c.y - p.y)))
