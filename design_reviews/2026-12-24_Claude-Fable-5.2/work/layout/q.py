#!/usr/bin/env python3
"""Queries on board.pkl:  q.py pads REF...   |  q.py near x y r  |  q.py net NET  |  q.py vias NET [x0 y0 x1 y1]"""
import pickle, sys, os, math, collections
HERE = os.path.dirname(os.path.abspath(__file__))
D = pickle.load(open(os.path.join(HERE, "..", "big", "layout", "board.pkl"), "rb"))
a = sys.argv[1:]
if a[0] == "pads":
    for f in D["fps"]:
        if f["ref"] in a[1:]: print(f["ref"], f["val"], f["fpid"], "at (%.2f, %.2f) rot %g" % (f["pos"] + (f["rot"],)))
    for p in D["pads"]:
        if p["ref"] in a[1:]:
            print("  %-6s %-4s %-12s %-12s (%.3f, %.3f) size %s %s drill %s" % (p["ref"], p["num"], p["pname"], p["net"], p["pos"][0], p["pos"][1], "%.2fx%.2f" % p["size"] if p["size"] else "-", ",".join(p["layers"]) if len(p["layers"]) < 6 else "all", p["drill"] if p["drill"][0] else ""))
elif a[0] == "near":
    x, y, r = map(float, a[1:4])
    for f in D["fps"]:
        if math.hypot(f["pos"][0]-x, f["pos"][1]-y) < r: print(f["ref"], f["val"], f["fpid"], "at (%.2f, %.2f)" % f["pos"])
elif a[0] == "net":
    for n in a[1:]:
        print(n, "pads:", " ".join("%s.%s" % (p["ref"], p["num"]) for p in D["pads"] if p["net"] == n))
        tw = collections.Counter((t["layer"], round(t["w"], 3)) for t in D["tracks"] if t["net"] == n)
        ln = collections.Counter()
        for t in D["tracks"]:
            if t["net"] == n: ln[(t["layer"], round(t["w"], 3))] += math.hypot(t["a"][0]-t["b"][0], t["a"][1]-t["b"][1])
        print("   tracks:", {k: "%d seg %.1f mm" % (tw[k], ln[k]) for k in sorted(tw)})
        print("   vias:", collections.Counter((v["dia"], v["drill"]) for v in D["vias"] if v["net"] == n))
        print("   zones:", [(z["layer"], z["name"], round(sum(abs(area(p)) for p, h in z["poly"]) if False else 0)) for z in D["zones"] if z["net"] == n])
elif a[0] == "vias":
    n = a[1]; box = list(map(float, a[2:6])) if len(a) > 2 else None
    for v in D["vias"]:
        if v["net"] == n and (not box or (box[0] <= v["pos"][0] <= box[2] and box[1] <= v["pos"][1] <= box[3])): print("  (%.3f, %.3f) %.2f/%.2f" % (v["pos"][0], v["pos"][1], v["dia"], v["drill"]))
