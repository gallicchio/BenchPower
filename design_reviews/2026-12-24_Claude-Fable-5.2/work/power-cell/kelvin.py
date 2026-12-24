"""kelvin.py - where does each monitor's sense trace leave the current path? (KiCad's python: ~/.local/kicad10/AppDir/AppRun python3.11 kelvin.py)
For a few cells: the pads of the shunt and of the INA226's IN+ (10), IN- (9), VBUS (8), then every track and zone on the two nets
with layer, width and ends, in mm from the board's corner (page offset 50, 30). Reads only.
"""
import sys, os
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
b = pcbnew.LoadBoard(os.path.join(HERE, "..", "..", "..", "..", "hardware", "BenchPower.kicad_pcb"))
mm = lambda v: v / 1e6
P = lambda p: "(%.2f, %.2f)" % (mm(p.x) - 50, mm(p.y) - 30)
CELLS = [("R2103", "U2101", "U2100"), ("R1511", "U1502", "U1500"), ("R1105", "U1101", "U1100"), ("R3106", "U3101", None)]
for sh, ina, fuse in CELLS[: int(sys.argv[1]) if len(sys.argv) > 1 else 4]:
    print("==", sh, ina)
    netnames = set()
    for ref, pins in ((sh, ("1", "2")), (ina, ("8", "9", "10")), (fuse, ("6",)) if fuse else (sh, ())):
        fp = b.FindFootprintByReference(ref)
        for pad in fp.Pads():
            if pad.GetNumber() in pins:
                bb = pad.GetBoundingBox()
                print("  pad %s.%s %-8s at %s size %.2f x %.2f" % (ref, pad.GetNumber(), pad.GetNetname(), P(pad.GetPosition()), mm(bb.GetWidth()), mm(bb.GetHeight())))
                netnames.add(pad.GetNetname())
    for t in b.GetTracks():
        if t.GetNetname() in netnames:
            if t.GetClass() == "PCB_VIA":
                print("  via   %-8s at %s" % (t.GetNetname(), P(t.GetPosition())))
            else:
                print("  track %-8s %-6s w %.2f  %s -> %s" % (t.GetNetname(), t.GetLayerName(), mm(t.GetWidth()), P(t.GetStart()), P(t.GetEnd())))
    for z in b.Zones():
        if z.GetNetname() in netnames:
            bb = z.GetBoundingBox()
            print("  zone  %-8s %-6s box %s .. %s" % (z.GetNetname(), ",".join(b.GetLayerName(l) for l in z.GetLayerSet().Seq()), P(bb.GetOrigin()), P(bb.GetEnd())))
