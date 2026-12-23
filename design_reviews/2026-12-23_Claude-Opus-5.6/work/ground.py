"""What lies under and beside the USB pairs, and how the ground hangs together. With KiCad's Python: ground.py BOARD
Each pair's tracks are sampled every 0.2 mm: is there ground on the next layer (In1 under the front, In4 over the back) under the track's middle, and 0.3 mm to each side? How long is
the longest piece of track without ground under its middle? How near does
another net's track come on the same layer, and over what length nearer than 0.3 mm? Then the pieces of each ground pour, and the vias in each large ground pad."""
import collections, math, re, sys
import pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); MM = 1e6
xy = lambda p: (p.x / MM - 50, p.y / MM - 30)
under = {}
for l in (pcbnew.In1_Cu, pcbnew.In4_Cu):
    ps = pcbnew.SHAPE_POLY_SET()
    for z in b.Zones():
        if not z.GetIsRuleArea() and z.GetNetname() in ("GND", "PC_GND") and z.IsOnLayer(l):
            ps.BooleanAdd(z.GetFilledPolysList(l))
    under[l] = ps
PAIR = re.compile(r"^(HD\d_D[PM]|HC_(UP|DN)\w*|H[A-D]_\w*(DP|DM)|HS_(UP|DN)\w*|J\d_D[PM]|PRB\d_D[PM]|PC_D[PM]|UP_D[PM]|.*_D[PM])$")
nets = sorted({t.GetNetname() for t in b.GetTracks() if PAIR.match(t.GetNetname())})
tracks = [t for t in b.GetTracks() if t.GetClass() != "PCB_VIA"]
seg = lambda p, a, c: (lambda L, k: math.dist(p, (a[0] + (c[0] - a[0]) * k, a[1] + (c[1] - a[1]) * k)))(0, max(0, min(1, ((p[0] - a[0]) * (c[0] - a[0]) + (p[1] - a[1]) * (c[1] - a[1])) / max(1e-9, math.dist(a, c) ** 2))))
cells = collections.defaultdict(set)
for i, t in enumerate(tracks):
    a, c = xy(t.GetStart()), xy(t.GetEnd()); n = int(math.dist(a, c) / 0.5) + 1
    for k in range(n + 1):
        cells[t.GetLayer(), round(a[0] + (c[0] - a[0]) * k / n), round(a[1] + (c[1] - a[1]) * k / n)].add(i)
print("| net | front, mm | back, mm | no ground under it, mm | the longest such, mm | nor 0.3 mm beside it, mm | a stranger nearer than 0.3 mm, mm | the nearest |\n|---|---:|---:|---:|---:|---:|---:|---|")
mate = lambda n: n[:-1] + ("M" if n.endswith("P") else "P")
for net in nets:
    L, bare, open_, run, longest, close, near = collections.Counter(), 0.0, 0.0, 0.0, 0.0, 0.0, (9, "")
    for t in tracks:
        if t.GetNetname() != net:
            continue
        run = 0.0
        a, c, l = xy(t.GetStart()), xy(t.GetEnd()), t.GetLayer(); d = math.dist(a, c); n = max(1, round(d / 0.2)); L[l] += d
        if l not in (pcbnew.F_Cu, pcbnew.B_Cu) or d < 1e-6:
            continue
        ref = under[pcbnew.In1_Cu if l == pcbnew.F_Cu else pcbnew.In4_Cu]; ux, uy = -(c[1] - a[1]) / d, (c[0] - a[0]) / d
        for k in range(n):
            q = (a[0] + (c[0] - a[0]) * (k + .5) / n, a[1] + (c[1] - a[1]) * (k + .5) / n)
            if not all(ref.Contains(pcbnew.VECTOR2I(int((q[0] + s * ux + 50) * MM), int((q[1] + s * uy + 30) * MM))) for s in (-0.3, 0, 0.3)):
                bare += d / n
            if not ref.Contains(pcbnew.VECTOR2I(int((q[0] + 50) * MM), int((q[1] + 30) * MM))):
                open_ += d / n; run += d / n; longest = max(longest, run)
            else:
                run = 0.0
            best = 9
            for i in set().union(*(cells.get((l, round(q[0]) + e, round(q[1]) + f), ()) for e in (-1, 0, 1) for f in (-1, 0, 1))):
                o = tracks[i]
                if o.GetNetname() not in (net, mate(net), "GND", "PC_GND"):
                    g = seg(q, xy(o.GetStart()), xy(o.GetEnd())) - o.GetWidth() / MM / 2 - t.GetWidth() / MM / 2
                    if g < best:
                        best = g
                        if g < near[0]:
                            near = (g, o.GetNetname())
            close += (best < 0.3) * d / n
    print("| %s | %.1f | %.1f | %.1f | %.1f | %.1f | %.1f | %s |" % (net, L[pcbnew.F_Cu], L[pcbnew.B_Cu], open_, longest, bare, close, "%.2f mm, %s" % near if near[1] else ""))
print("\n| ground | pieces | the largest, mm2 | the rest, mm2 |\n|---|---:|---:|---:|")
for l in b.GetEnabledLayers().CuStack():
    for net in ("GND", "PC_GND"):
        ps = pcbnew.SHAPE_POLY_SET()
        for z in b.Zones():
            if not z.GetIsRuleArea() and z.GetNetname() == net and z.IsOnLayer(l):
                ps.BooleanAdd(z.GetFilledPolysList(l))
        A = sorted((abs(ps.Outline(i).Area()) / 1e12 for i in range(ps.OutlineCount())), reverse=True)
        if A:
            print("| %s %s | %d | %.0f | %.0f |" % (net, b.GetLayerName(l), len(A), A[0], sum(A[1:])))
print("\n| part | value | pad | net | vias in it | drill |\n|---|---|---|---|---:|---|")
vias = [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA"]
for f in sorted(b.GetFootprints(), key=lambda f: f.GetReference()):
    if f.GetReference()[0] in "UQ":
        for p in f.Pads():
            s = p.GetBoundingBox()
            if s.GetWidth() / MM * s.GetHeight() / MM > 1.2:
                v = [t for t in vias if t.GetNetname() == p.GetNetname() and s.Contains(t.GetPosition())]
                holes = [q for q in f.Pads() if q.GetNetname() == p.GetNetname() and q.GetDrillSize().x and s.Contains(q.GetPosition())]
                print("| %s | %s | %s | %s | %d | %s |" % (f.GetReference(), f.GetValue(), p.GetNumber(), p.GetNetname(), len(v) + len(holes), " ".join(sorted({"%.2f" % (t.GetDrillValue() / MM) for t in v} | {"%.2f" % (q.GetDrillSize().x / MM) for q in holes}))))
size = collections.Counter((round(t.GetWidth(pcbnew.F_Cu) / MM, 2), round(t.GetDrillValue() / MM, 2)) for t in vias)
print("\nvias: " + ", ".join("%d of %.2f/%.2f mm" % (n, *k) for k, n in size.most_common()) + "; tracks: " + ", ".join("%d of %.2f mm" % (n, k) for k, n in collections.Counter(round(t.GetWidth() / MM, 2) for t in tracks).most_common()))
