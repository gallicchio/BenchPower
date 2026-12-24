#!/usr/bin/env python3
"""local.py - parts around a chip in the chip's own frame (as if the chip stood at 0 degrees, pin 1 top left; x right, y down, mm from its centre).
Run: ~/.local/kicad10/AppDir/AppRun python3.11 local.py U300 L300 C300 ...   (reads the board, writes nothing)"""
import math, os, sys
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
B = pcbnew.LoadBoard(os.path.join(HERE, "..", "..", "..", "..", "hardware", "BenchPower.kicad_pcb"))
mm = lambda v: v / 1e6
chip = B.FindFootprintByReference(sys.argv[1])
c = chip.GetPosition(); a = math.radians(chip.GetOrientationDegrees())
def loc(p):
    dx, dy = mm(p.x - c.x), mm(p.y - c.y)
    # KiCad: a footprint at angle a (counter-clockwise on screen, y down) puts local (x, y) at (x cos a + y sin a, -x sin a + y cos a); the inverse:
    return dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a)
print("%s at rot %.0f" % (sys.argv[1], chip.GetOrientationDegrees()))
for pad in chip.Pads():
    if pad.GetNumber() in ("1", "15", "16", "30", "31", "45", "46", "60"):
        print("   check: pad %s local (%.2f, %.2f)" % ((pad.GetNumber(),) + loc(pad.GetPosition())))
for ref in sys.argv[2:]:
    f = B.FindFootprintByReference(ref)
    if f is None: print(ref, "missing"); continue
    s = "%-5s %-5s" % (ref, f.GetValue())
    for pad in f.Pads():
        s += "  %s(%.2f,%.2f)%s" % ((pad.GetNumber(),) + loc(pad.GetPosition()) + (pad.GetNetname(),))
    print(s)
