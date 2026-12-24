#!/usr/bin/env python3
"""board_look.py - from the routed board, read only: where the parts of supply 1..4 are, their pads' nets, and the silk text near the output connectors.
Run with KiCad's Python:  ~/.local/kicad10/AppDir/AppRun python3.11 board_look.py"""
import sys, os
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
b = pcbnew.LoadBoard(os.path.join(HERE, "..", "..", "..", "..", "hardware", "BenchPower.kicad_pcb"))
OX, OY = 50.0, 30.0
mm = lambda v: v / 1e6
refs = sys.argv[1:] or ["J3100", "J3101", "U3100", "Q3100", "Q3101", "L3100", "R3106", "D3100", "D3101", "C3118", "Q3102", "Q3103"]
for r in refs:
    f = b.FindFootprintByReference(r)
    if not f: print(r, "not found"); continue
    p = f.GetPosition()
    print("%s %s at (%.2f, %.2f) rot %.0f %s" % (r, f.GetValue(), mm(p.x) - OX, mm(p.y) - OY, f.GetOrientationDegrees(), "back" if f.IsFlipped() else "top"))
    for pad in f.Pads():
        q = pad.GetPosition()
        print("    pad %-3s (%.2f, %.2f) %s" % (pad.GetNumber(), mm(q.x) - OX, mm(q.y) - OY, pad.GetNetname()))
# silk text near the output connectors
want = [b.FindFootprintByReference(r) for r in ("J3100", "J3101", "J3200", "J3201", "J3300", "J3301", "J3400", "J3401")]
print("silk text within 12 mm of an output connector:")
def texts():
    for d in b.GetDrawings():
        if d.GetClass() in ("PCB_TEXT", "PCB_TEXTBOX"): yield d
    for f in b.GetFootprints():
        for d in f.GraphicalItems():
            if d.GetClass() in ("PCB_TEXT", "PCB_TEXTBOX"): yield d
for d in texts():
    if "Silk" not in b.GetLayerName(d.GetLayer()): continue
    q = d.GetPosition()
    for f in want:
        p = f.GetPosition()
        if abs(q.x - p.x) < 12e6 and abs(q.y - p.y) < 12e6:
            print("   %-8s near %s: '%s' at (%.2f, %.2f) %s" % (b.GetLayerName(d.GetLayer()), f.GetReference(), d.GetText().replace("\n", " / "), mm(q.x) - OX, mm(q.y) - OY, ""))
            break
