#!/usr/bin/env python3
"""Isolation distance per layer, ground islands without a via, hole-to-hole, copper to the edge, annular rings, smallest tracks."""
import math, collections, numpy as np
from scipy import ndimage
import ras
D = ras.load()
LAY = ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"]
pcnets = sorted(set(p["net"] for p in D["pads"] if p["net"].startswith("PC_")) | set(t["net"] for t in D["tracks"] if t["net"].startswith("PC_")))
print("PC-side nets:", pcnets)
print("parts with pads on both sides:", sorted(set(p["ref"] for p in D["pads"] if p["net"].startswith("PC_")) & set(p["ref"] for p in D["pads"] if p["net"] and not p["net"].startswith("PC_"))))
print("parts with PC pads and unnamed pads:", sorted(set((p["ref"], p["num"], p["net"]) for p in D["pads"] if p["ref"] in set(q["ref"] for q in D["pads"] if q["net"].startswith("PC_")) and not p["net"].startswith("PC_")))[:40])
box = (0, 30, 45, 66); px = 50
for L in LAY:
    pc = ras.raster(L, box, px, nets=set(pcnets))
    allc = ras.raster(L, box, px)
    oth = allc & ~ras.raster(L, box, px, nets=set(pcnets) | {""})
    nonet = ras.raster(L, box, px, nets={""})
    if not pc.any(): print(L, "no PC copper"); continue
    d = ndimage.distance_transform_edt(~pc)/px
    m = np.where(oth, d, 99); iy, ix = np.unravel_index(m.argmin(), m.shape)
    s = "%s: PC copper to bench copper %.2f mm, at (%.1f, %.1f)" % (L, m.min(), box[0]+ix/px, box[1]+iy/px)
    m2 = np.where(nonet & ~pc, d, 99)
    if (m2 < 99).any():
        iy, ix = np.unravel_index(m2.argmin(), m2.shape); s += "; to copper without a net %.2f mm at (%.1f, %.1f)" % (m2.min(), box[0]+ix/px, box[1]+iy/px)
    print(s)
# U100's pads
for p in D["pads"]:
    if p["ref"] == "U100": print("   U100.%s %s (%.2f, %.2f)" % (p["num"], p["net"], p["pos"][0], p["pos"][1]))
# ground islands: outlines of GND fills on F.Cu, In2, B.Cu holding no GND via and no through pad
def inside(pt, poly):
    x, y = pt; n = len(poly); c = False
    for i in range(n):
        x1, y1 = poly[i]; x2, y2 = poly[(i+1) % n]
        if (y1 > y) != (y2 > y) and x < (x2-x1)*(y-y1)/(y2-y1)+x1: c = not c
    return c
def area(poly): return abs(sum(poly[i][0]*poly[(i+1) % len(poly)][1]-poly[(i+1) % len(poly)][0]*poly[i][1] for i in range(len(poly))))/2
thr = [(v["pos"], v["net"]) for v in D["vias"]] + [(p["pos"], p["net"]) for p in D["pads"] if p["drill"][0] > 0]
for z in D["zones"]:
    if z["net"] not in ("GND", "PC_GND") or z["layer"] in ("In1.Cu", "In4.Cu"): continue
    n0 = 0; lone = []
    for pts, holes in z["poly"]:
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]; bb = (min(xs), min(ys), max(xs), max(ys))
        k = sum(1 for (pos, net) in thr if net == z["net"] and bb[0] <= pos[0] <= bb[2] and bb[1] <= pos[1] <= bb[3] and inside(pos, pts))
        if k == 0:
            # smd pads of the net inside?
            sm = [p["ref"]+"."+p["num"] for p in D["pads"] if p["net"] == z["net"] and z["layer"] in p["layers"] and bb[0]-0.3 <= p["pos"][0] <= bb[2]+0.3 and bb[1]-0.3 <= p["pos"][1] <= bb[3]+0.3 and (inside(p["pos"], pts))]
            lone.append((area(pts), (bb[0]+bb[2])/2, (bb[1]+bb[3])/2, sm))
        n0 += 1
    print("%s %s '%s': %d pieces, %d with no via or through pad inside:" % (z["layer"], z["net"], z["name"], n0, len(lone)))
    for a, x, y, sm in sorted(lone, reverse=True)[:12]: print("      %.2f mm2 at (%.1f, %.1f) pads inside: %s" % (a, x, y, sm[:6]))
# hole to hole
H = [(v["pos"][0], v["pos"][1], v["drill"]/2, v["net"], "via") for v in D["vias"]] + [(p["pos"][0], p["pos"][1], max(p["drill"])/2, p["net"], p["ref"]+"."+p["num"]) for p in D["pads"] if p["drill"][0] > 0]
H.sort()
best = []
for i, a in enumerate(H):
    for b in H[i+1:]:
        if b[0]-a[0] > 3.5: break
        d = math.hypot(a[0]-b[0], a[1]-b[1]) - a[2] - b[2]
        if d < 0.3: best.append((d, a, b))
best.sort(key=lambda r: r[0])
print("hole wall to hole wall under 0.30 mm: %d pairs; the closest:" % len(best))
for d, a, b in best[:12]: print("   %.3f mm: %s %s (%.2f, %.2f) d%.2f  -  %s %s (%.2f, %.2f) d%.2f" % (d, a[4], a[3], a[0], a[1], 2*a[2], b[4], b[3], b[0], b[1], 2*b[2]))
print("   by distance:", sorted(collections.Counter(round(d, 2) for d, a, b in best).items())[:12])
samenet = sum(1 for d, a, b in best if a[3] == b[3]); print("   same net: %d, different nets: %d" % (samenet, len(best)-samenet))
# copper to the board's edge (a rectangle 200 x 150 is assumed; slots and inner cuts are not looked at here)
for L in LAY:
    cu = ras.raster(L, (0, 0, 200, 150), 20)
    ys, xs = np.nonzero(cu)
    print("%s: copper nearest the edge: left %.2f, top %.2f, right %.2f, bottom %.2f mm" % (L, xs.min()/20, ys.min()/20, 200-(xs.max()+1)/20, 150-(ys.max()+1)/20))
# rings
print("via rings:", collections.Counter((v["dia"], v["drill"], round((v["dia"]-v["drill"])/2, 3)) for v in D["vias"]))
print("through pads' smallest rings:", sorted(set((round((min(p["size"])-min(p["drill"]))/2, 3), p["ref"], p["num"], p["size"], p["drill"]) for p in D["pads"] if p["drill"][0] > 0 and p["net"]))[:8])
print("tracks under 0.15:", collections.Counter((t["layer"], round(t["w"], 3), t["net"]) for t in D["tracks"] if t["w"] < 0.149).most_common(30))
print("edges:", D["edges"])
