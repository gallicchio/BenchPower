#!/usr/bin/env python3
"""Vias standing in pads:  vip.py REF...  -> for each pad with a via inside: count, sizes."""
import pickle, sys, os, math, collections
HERE = os.path.dirname(os.path.abspath(__file__))
D = pickle.load(open(os.path.join(HERE, "..", "big", "layout", "board.pkl"), "rb"))
def inside(pt, poly):
    x, y = pt; n = len(poly); c = False
    for i in range(n):
        x1, y1 = poly[i]; x2, y2 = poly[(i+1) % n]
        if (y1 > y) != (y2 > y) and x < (x2-x1)*(y-y1)/(y2-y1)+x1: c = not c
    return c
for ref in sys.argv[1:]:
    f = [f for f in D["fps"] if f["ref"] == ref][0]
    print(ref, f["val"], f["fpid"], "at (%.2f, %.2f) rot %g" % (f["pos"]+(f["rot"],)))
    for p in D["pads"]:
        if p["ref"] != ref or not p["layers"]: continue
        shp = p["shape"][p["layers"][0]]
        vs = [v for v in D["vias"] if abs(v["pos"][0]-p["pos"][0]) < 6 and abs(v["pos"][1]-p["pos"][1]) < 6 and any(inside(v["pos"], pts) for pts, h in shp)]
        if vs or (p["size"] and p["size"][0]*p["size"][1] > 1.5):
            print("   pad %-4s %-10s %-10s %.2fx%.2f at (%.2f, %.2f): %d vias %s %s" % (p["num"], p["pname"], p["net"], p["size"][0], p["size"][1], p["pos"][0], p["pos"][1], len(vs),
                  dict(collections.Counter("%.2f/%.2f" % (v["dia"], v["drill"]) for v in vs)), "" if all(v["net"] == p["net"] for v in vs) else "NET MISMATCH " + str(set(v["net"] for v in vs))))
    # through-hole pads of the footprint itself (thermal vias drawn in the footprint)
    th = [p for p in D["pads"] if p["ref"] == ref and p["drill"][0] > 0]
    if th: print("   footprint's own holes:", collections.Counter((p["net"], p["drill"][0], p["size"]) for p in th))
