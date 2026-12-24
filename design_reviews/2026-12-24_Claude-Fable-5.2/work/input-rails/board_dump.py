#!/usr/bin/env python3
"""board_dump.py: where my parts are on the routed board, their pads' nets, and the copper on the input's nets.
Run: ~/.local/kicad10/AppDir/AppRun python3.11 board_dump.py   (reads hardware/BenchPower.kicad_pcb, writes nothing)"""
import os, sys, collections
import pcbnew
ROOT = os.path.expanduser("~/pcbs/BenchPower")
b = pcbnew.LoadBoard(os.path.join(ROOT, "hardware", "BenchPower.kicad_pcb"))
mm = lambda v: v / 1e6
OX, OY = 50.0, 30.0
REFS = sys.argv[1:] or ["J200", "F200", "D200", "D201", "D202", "U200", "Q200", "Q201", "R205", "U201", "U210", "L230", "R235", "U230", "U220", "L260",
                        "C200", "C201", "C202", "C203", "R204", "TH500", "TH501", "TH502", "TH503", "C261", "C233", "C235", "C262"]
for r in REFS:
    f = b.FindFootprintByReference(r)
    if not f:
        print(r, "not on the board"); continue
    p = f.GetPosition()
    print("%-6s %-10s at (%.2f, %.2f) rot %.0f %s  %s" % (r, f.GetValue(), mm(p.x) - OX, mm(p.y) - OY, f.GetOrientationDegrees(), "back" if f.IsFlipped() else "top", f.GetFPIDAsString()))
    for pad in f.Pads():
        q = pad.GetPosition()
        print("     pad %-3s (%.2f, %.2f) %-5.2fx%-5.2f net %s" % (pad.GetNumber(), mm(q.x) - OX, mm(q.y) - OY, mm(pad.GetSizeX()), mm(pad.GetSizeY()), pad.GetNetname()))
print()
NETS = ["12V_XT", "12V_IN", "12V_MID", "12V_SW", "DGATE", "HGATE", "HG_SLOW", "IN_CAP", "IN_SW", "IN_OV", "IN_UV", "5V_L", "SW_5V", "SW_3V3"]
w = collections.defaultdict(lambda: collections.defaultdict(float))
vias = collections.Counter()
for t in b.GetTracks():
    n = t.GetNetname()
    if n in NETS:
        if t.GetClass() == "PCB_VIA":
            vias[n] += 1
        else:
            w[n][(b.GetLayerName(t.GetLayer()), round(mm(t.GetWidth()), 3))] += mm(t.GetLength())
for n in NETS:
    print(n, "vias", vias[n], " tracks:", ", ".join("%s %.2f mm wide: %.1f mm" % (k[0], k[1], v) for k, v in sorted(w[n].items())))
print()
for z in b.Zones():
    n = z.GetNetname()
    if n in NETS or n in ("12V",):
        bb = z.GetBoundingBox()
        area = sum(z.GetFilledPolysList(l).Area() for l in z.GetLayerSet().Seq() if z.IsOnLayer(l)) / 1e12 if z.IsFilled() else -1
        print("zone %-8s %-12s box (%.1f, %.1f)-(%.1f, %.1f) filled area %.1f mm2 prio %d" % (n, ",".join(b.GetLayerName(l) for l in z.GetLayerSet().Seq()), mm(bb.GetLeft()) - OX, mm(bb.GetTop()) - OY, mm(bb.GetRight()) - OX, mm(bb.GetBottom()) - OY, area, z.GetAssignedPriority()))
