#!/usr/bin/env python3
"""fp0.py REF... - a placed footprint's pads turned back to the library's zero rotation (x right, y down), with size, shape, paste/mask layers, net."""
import math, sys
from q import FP
def k0(ref):
    f = FP[ref]; a = math.radians(f["rot"]); out = []
    for p in f["pads"]:
        dx, dy = p["x"] - f["x"], p["y"] - f["y"]
        x0 = dx * math.cos(a) - dy * math.sin(a); y0 = dx * math.sin(a) + dy * math.cos(a)
        pr = (p["rot"] - f["rot"]) % 180
        sx, sy = (p["sx"], p["sy"]) if abs(pr) < 1 or abs(pr - 180) < 1 else (p["sy"], p["sx"])
        out.append((p["num"], round(x0, 3), round(y0, 3), round(sx, 3), round(sy, 3), p["shape"], p["attr"], p["net"], [l for l in p["layers"] if "Paste" in l or "Mask" in l], p.get("mask_margin")))
    return out
if __name__ == "__main__":
    for ref in sys.argv[1:]:
        print(ref, FP[ref]["value"], FP[ref]["fpid"], "placed at rot", FP[ref]["rot"])
        for p in sorted(k0(ref), key=lambda p: (len(p[0]), p[0])): print("   ", *p)
