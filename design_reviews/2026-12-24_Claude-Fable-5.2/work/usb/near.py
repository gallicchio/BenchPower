"""near.py NET... : for each named net, its routed length by layer, and which other nets have tracks on the same layer within 0.5 mm of it (length of this net's segments so accompanied). pcbnew; reads only."""
import os, sys, collections, math
import pcbnew
B = pcbnew.LoadBoard(os.path.expanduser("~/pcbs/BenchPower/hardware/BenchPower.kicad_pcb"))
tr = [t for t in B.GetTracks() if t.GetClass() != "PCB_VIA"]
def seg(t): return (t.GetStart().x / 1e6, t.GetStart().y / 1e6, t.GetEnd().x / 1e6, t.GetEnd().y / 1e6)
def d_pt_seg(px, py, s):
    x1, y1, x2, y2 = s; dx, dy = x2 - x1, y2 - y1; L2 = dx * dx + dy * dy
    u = 0 if L2 == 0 else max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / L2))
    return math.hypot(px - x1 - u * dx, py - y1 - u * dy)
for net in sys.argv[1:]:
    mine = [t for t in tr if t.GetNetname() == net]
    by = collections.defaultdict(float); close = collections.defaultdict(float)
    xs = [c for t in mine for c in seg(t)[0::2]]; ys = [c for t in mine for c in seg(t)[1::2]]
    for t in mine:
        s = seg(t); L = t.GetLength() / 1e6; by[B.GetLayerName(t.GetLayer())] += L
        n = max(1, int(L / 0.25)); seen = collections.defaultdict(int)
        for i in range(n + 1):
            px, py = s[0] + (s[2] - s[0]) * i / n, s[1] + (s[3] - s[1]) * i / n
            hit = set()
            for o in tr:
                if o.GetLayer() != t.GetLayer() or o.GetNetname() == net: continue
                so = seg(o)
                if min(so[0], so[2]) - 1 > px or max(so[0], so[2]) + 1 < px or min(so[1], so[3]) - 1 > py or max(so[1], so[3]) + 1 < py: continue
                if d_pt_seg(px, py, so) - o.GetWidth() / 2e6 - t.GetWidth() / 2e6 < 0.5: hit.add(o.GetNetname())
            for h in hit: seen[h] += 1
        for h, c in seen.items(): close[h] += L * c / (n + 1)
    print("%s: %.1f mm (%s), x %.1f..%.1f y %.1f..%.1f (page mm; subtract 50, 30)" % (net, sum(by.values()), ", ".join("%s %.1f" % kv for kv in sorted(by.items())), min(xs), max(xs), min(ys), max(ys)))
    for h, c in sorted(close.items(), key=lambda kv: -kv[1])[:12]: print("     within 0.5 mm of %-22s for %.1f mm" % (h, c))
