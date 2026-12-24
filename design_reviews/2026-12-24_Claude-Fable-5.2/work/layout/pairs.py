#!/usr/bin/env python3
"""USB pairs: the plane under every 0.05 mm, the distance between the legs, vias and the ground via beside each, stubs.
   pairs.py [NAME_DP NAME_DM ...]   (default: all pairs found)"""
import sys, math, collections, numpy as np
import ras
D = ras.load()
PX = 20; BOX = (0, 0, 200, 150)
REF = {"F.Cu": ["In1.Cu"], "B.Cu": ["In4.Cu"], "In2.Cu": ["In1.Cu", "In3.Cu"]}
_pl = {}
def plane(layer, nets):
    k = (layer, tuple(sorted(nets)))
    if k not in _pl: _pl[k] = ras.raster(layer, BOX, PX, nets=set(nets), tracks=False, pads=False, vias=False)
    return _pl[k]
def at(a, x, y):
    ix, iy = int(x*PX), int(y*PX)
    return a[max(0, iy-3):iy+4, max(0, ix-3):ix+4].all()     # all copper within +-0.15 mm
def seglen(t): return math.hypot(t["a"][0]-t["b"][0], t["a"][1]-t["b"][1])
def samples(t, step=0.05):
    n = max(1, int(seglen(t)/step))
    for i in range(n+1):
        f = i/n; yield (t["a"][0]+f*(t["b"][0]-t["a"][0]), t["a"][1]+f*(t["b"][1]-t["a"][1]))
def dist_pt_seg(p, a, b):
    vx, vy = b[0]-a[0], b[1]-a[1]; L2 = vx*vx+vy*vy
    f = 0 if L2 == 0 else max(0, min(1, ((p[0]-a[0])*vx+(p[1]-a[1])*vy)/L2))
    return math.hypot(p[0]-a[0]-f*vx, p[1]-a[1]-f*vy)
nets = sorted(set(t["net"] for t in D["tracks"]))
pairs = []
for n in nets:
    if n.endswith("_DP") and n[:-1]+"M" in nets: pairs.append((n, n[:-1]+"M"))
    if n.endswith("_UDP") and n[:-1]+"M" in nets: pairs.append((n, n[:-1]+"M"))
if len(sys.argv) > 1: pairs = [p for p in pairs if p[0] in sys.argv[1:]]
gv = np.array([v["pos"] for v in D["vias"] if v["net"] in ("GND", "PC_GND")] + [p["pos"] for p in D["pads"] if p["net"] in ("GND", "PC_GND") and p["drill"][0] > 0])
gvnet = [v["net"] for v in D["vias"] if v["net"] in ("GND", "PC_GND")] + [p["net"] for p in D["pads"] if p["net"] in ("GND", "PC_GND") and p["drill"][0] > 0]
for dp, dm in pairs:
    gnd = {"PC_GND"} if dp.startswith("PC_") else {"GND"}
    print("\n== %s / %s" % (dp, dm))
    tr = {n: [t for t in D["tracks"] if t["net"] == n] for n in (dp, dm)}
    for n in (dp, dm):
        L = collections.Counter()
        for t in tr[n]: L[(t["layer"], round(t["w"], 3))] += seglen(t)
        vs = [v for v in D["vias"] if v["net"] == n]
        print("   %-10s %.2f mm %s, %d vias" % (n, sum(L.values()), {"%s %.2f" % k: round(v, 1) for k, v in L.items()}, len(vs)))
        for v in vs:
            d = np.hypot(gv[:, 0]-v["pos"][0], gv[:, 1]-v["pos"][1]); i = d.argmin()
            print("      via at (%.2f, %.2f) %.2f/%.2f: nearest ground via %.2f mm away%s" % (v["pos"][0], v["pos"][1], v["dia"], v["drill"], d[i], "" if gvnet[i] in gnd else "  OF " + gvnet[i]))
    # plane under each sample
    for n in (dp, dm):
        bad = collections.defaultdict(list); tot = 0
        for t in tr[n]:
            for (x, y) in samples(t):
                tot += 1
                for rl in REF[t["layer"]]:
                    if rl == "In3.Cu":
                        ok = any(at(plane(rl, [s]), x, y) for s in ("12V", "5V", "3V3"))
                    else: ok = at(plane(rl, gnd), x, y)
                    if not ok: bad[(t["layer"], rl)].append((x, y))
        for k, pts in bad.items():
            # cluster
            cl = []
            for p in pts:
                for c in cl:
                    if math.hypot(c[-1][0]-p[0], c[-1][1]-p[1]) < 0.4: c.append(p); break
                else: cl.append([p])
            print("   %s on %s: %d of %d samples (%.1f mm) with %s not whole within 0.15 mm: %s" % (n, k[0], len(pts), tot, len(pts)*0.05, k[1],
                  "; ".join("(%.1f, %.1f)..(%.1f, %.1f) %.1f mm" % (c[0][0], c[0][1], c[-1][0], c[-1][1], len(c)*0.05) for c in cl[:14]) + (" ..." if len(cl) > 14 else "")))
    # distance between the legs, by sample of dp to the nearest dm segment on the same layer
    hist = collections.Counter(); unc = 0; tot = 0
    for t in tr[dp]:
        oth = [o for o in tr[dm] if o["layer"] == t["layer"]]
        for p in samples(t, 0.1):
            tot += 1
            d = min((dist_pt_seg(p, o["a"], o["b"]) for o in oth), default=99)
            gap = d - t["w"]/2 - (oth[0]["w"]/2 if oth else 0)
            hist[round(gap, 2) if gap < 0.5 else ">0.5"] += 1
    print("   edge-to-edge gap along %s (0.1 mm samples of %d): %s" % (dp, tot, ", ".join("%s: %.1f mm" % (k, v*0.1) for k, v in sorted(hist.items(), key=lambda kv: (isinstance(kv[0], str), kv[0])))))
