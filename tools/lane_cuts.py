#!/usr/bin/env python3
"""Where is a pour cut, and by what?  python3 tools/lane_cuts.py [BOARD]

For every named pour that is filled in more than one piece of over 1 mm2: the place where each comes closest to a larger one, and the vias and tracks of
other nets within 1.2 mm of it. Those are the nets for `tools/route.py mend`. A cut pour is no open net to KiCad: the router patches it with a thin track."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import pcbnew
except ImportError:
    import subprocess, kienv
    sys.exit(subprocess.call(kienv.python() + [os.path.abspath(__file__)] + sys.argv[1:], stderr=subprocess.DEVNULL))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
b = pcbnew.LoadBoard(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "hardware", "BenchPower.kicad_pcb"))
MM = pcbnew.ToMM
near, cut = set(), 0


def report(z, l, p, d, x, y, i):
    global cut, near
    who = {}
    for t in b.GetTracks():
        via = t.GetClass() == "PCB_VIA"
        if t.GetNetname() == z.GetNetname() or not (via or t.GetLayer() == l):
            continue
        s, e = (t.GetPosition(), t.GetPosition()) if via else (t.GetStart(), t.GetEnd())
        L = max(1, (e.x - s.x) ** 2 + (e.y - s.y) ** 2); k = max(0, min(1, ((x - s.x) * (e.x - s.x) + (y - s.y) * (e.y - s.y)) / L))
        if ((s.x + k * (e.x - s.x) - x) ** 2 + (s.y + k * (e.y - s.y) - y) ** 2) ** .5 < 1.2e6:
            who.setdefault(t.GetNetname() + (" via" if via else " track"), []).append((round(MM(s.x) - 50, 1), round(MM(s.y) - 30, 1)))
    cut += 1; near |= {n.split()[0] for n in who} - {"GND"}
    print("%s (%s, %s): %d pieces, %s mm2; %.2f mm apart at (%.1f, %.1f): %s" % (z.GetZoneName() or "pour", z.GetNetname(), b.GetLayerName(l), len(p), ", ".join("%.0f" % (abs(c.Area()) / 1e12) for c in p[:4]), MM(int(d)), MM(int(x)) - 50, MM(int(y)) - 30, who))


some = [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetNetname() not in ("GND", "PC_GND", "12V", "5V", "3V3")]
for z in some:
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_NEVER)          # a piece without a pad is dropped otherwise, and the cut looks as wide as the piece was
pcbnew.ZONE_FILLER(b).Fill(some)
for z in some:
    for l in z.GetLayerSet().Seq():
        f = z.GetFilledPolysList(l)
        p = sorted((f.Outline(i) for i in range(f.OutlineCount())), key=lambda c: -abs(c.Area()))
        p = [c for c in p if abs(c.Area()) > 1e12]
        if len(p) < 2:
            continue
        pts = [[(c.CPoint(i).x, c.CPoint(i).y) for i in range(c.PointCount())] for c in p]
        for i in range(1, len(pts)):
            report(z, l, p, *min((((q[0] - r[0]) ** 2 + (q[1] - r[1]) ** 2) ** .5, (q[0] + r[0]) / 2, (q[1] + r[1]) / 2, i) for k in range(len(pts)) if k < i for q in pts[k] for r in pts[i]))
print("%d cut; nets there: %s" % (cut, " ".join(sorted(near)) or "none"))
