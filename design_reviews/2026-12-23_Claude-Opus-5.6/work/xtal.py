"""D, A3, A4: every crystal's two legs as routed: length, vias, layers, and an estimate of what their capacitance does to the frequency.  KiCad's python xtal.py BOARD
Trace: 1.0 pF/cm on the outer layers of this stack (estimate, 0.12 to 0.2 mm track over ground at 0.21 mm); via 0.4 pF (estimate)."""
import sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM
print("| crystal | value | net | length, mm | vias | layers | about, pF |\n|---|---|---|---|---|---|---|")
for f in sorted(b.GetFootprints(), key=lambda f: f.GetReference()):
    if not f.GetReference().startswith("Y"): continue
    for n in sorted({p.GetNetname() for p in f.Pads()} - {"GND", "PC_GND", ""}):
        t = [x for x in b.GetTracks() if x.GetNetname() == n]
        v = [x for x in t if x.GetClass() == "PCB_VIA"]; w = [x for x in t if x.GetClass() != "PCB_VIA"]
        l = sum(mm(x.GetLength()) for x in w)
        print("| %s | %s | %s | %.1f | %d | %s | %.1f |" % (f.GetReference(), f.GetValue(), n, l, len(v), ",".join(sorted({b.GetLayerName(x.GetLayer()) for x in w})), l / 10 + .4 * len(v)))
