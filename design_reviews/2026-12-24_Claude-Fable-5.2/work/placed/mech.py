#!/usr/bin/env python3
"""mech.py - overhang of each connector (from its F.Fab drawing's bounding box), copper of other parts within 1 mm of the edge,
courtyards that overlap, and what stands within 2.5 mm of a connector's body."""
import re, collections
from q import FP, B
W, H = 200.0, 150.0
def fab(f):
    g = [x for x in f["gfx"] if x.get("layer") == "F.Fab" and x.get("cls") == "PCB_SHAPE"]
    if not g: return None
    return (min(x["x0"] for x in g), min(x["y0"] for x in g), max(x["x1"] for x in g), max(x["y1"] for x in g))
print("== connectors: body (F.Fab box) and overhang beyond the edge")
conn = {}
for r, f in sorted(FP.items()):
    if not r.startswith("J"): continue
    b = fab(f); conn[r] = b
    over = max(-b[0], -b[1], b[2] - W, b[3] - H)
    print(f"  {r:<6} {f['value']:<8} body x {b[0]:7.2f}..{b[2]:7.2f}  y {b[1]:7.2f}..{b[3]:7.2f}   overhang {over:5.2f} mm" if over > 0 else f"  {r:<6} {f['value']:<8} body x {b[0]:7.2f}..{b[2]:7.2f}  y {b[1]:7.2f}..{b[3]:7.2f}   inside the board")
print("== copper of parts other than connectors within 1.0 mm of the edge")
n = 0
for r, f in FP.items():
    if r[0] in "JH": continue
    for p in f["pads"]:
        hw, hh = (p["sx"] / 2, p["sy"] / 2) if round(p["rot"]) % 180 == 0 else (p["sy"] / 2, p["sx"] / 2)
        d = min(p["x"] - hw, p["y"] - hh, W - p["x"] - hw, H - p["y"] - hh)
        if d < 1.0: n += 1; print(f"  {r} pad {p['num']} {d:.2f} mm from the edge")
print("  count:", n)
print("== courtyards that overlap by more than 0.05 mm in both directions")
items = [(r, f["crtyd"]) for r, f in FP.items() if f["crtyd"]]
m = 0
for i in range(len(items)):
    a = items[i][1]
    for j in range(i + 1, len(items)):
        c = items[j][1]
        ox = min(a[2], c[2]) - max(a[0], c[0]); oy = min(a[3], c[3]) - max(a[1], c[1])
        if ox > 0.05 and oy > 0.05 and (items[i][0][0] in "JH" or items[j][0][0] in "JH"):
            m += 1; print(f"  {items[i][0]} / {items[j][0]}: {ox:.2f} x {oy:.2f} mm")
print("  count (pairs with a connector or a hole):", m)
print("== parts whose courtyard is within 1.0 mm of a mounting hole's 6.4 mm washer circle")
for h in ("H1", "H2", "H3", "H4", "H5"):
    hx, hy = FP[h]["x"], FP[h]["y"]
    for r, c in items:
        if r == h: continue
        dx = max(c[0] - hx, 0, hx - c[2]); dy = max(c[1] - hy, 0, hy - c[3])
        d = (dx * dx + dy * dy) ** 0.5
        if d < 3.2 + 1.0: print(f"  {h} ({hx},{hy}): {r} {FP[r]['value']} courtyard {d:.2f} mm from the hole's centre")
