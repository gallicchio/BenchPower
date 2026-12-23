"""E3: room for the plugs. Along each edge, the distance between neighbouring connectors' middles against what two plugs' bodies need:  KiCad's python plugs.py BOARD
Plug bodies, mm across: the largest usual moulding, estimated from makers' drawings of cables, not measured here."""
import sys, pcbnew
BODY = {"USB-A": 16.0, "USB-C": 12.35, "5.5x2.1": 11.0, "5.08 2P": 10.6, "XT60": 16.5, "SH 1x3": 5.0, "Qwiic": 6.0, "2x8": 21.0}
b = pcbnew.LoadBoard(sys.argv[1]); X, Y = 50, 30
rows = {}
for f in b.GetFootprints():
    r = f.GetReference()
    if not r.startswith("J"): continue
    v = f.GetValue(); bb = f.GetBoundingBox(False)
    x0, x1, y0, y1 = [pcbnew.ToMM(q) - o for q, o in ((bb.GetLeft(), X), (bb.GetRight(), X), (bb.GetTop(), Y), (bb.GetBottom(), Y))]
    p = [q for q in f.Pads()]; cx = (min(q.GetPosition().x for q in p) + max(q.GetPosition().x for q in p)) / 2e6 - X; cy = (min(q.GetPosition().y for q in p) + max(q.GetPosition().y for q in p)) / 2e6 - Y
    d = {"top": y0, "bottom": 150 - y1, "left": x0, "right": 200 - x1}; e = min(d, key=d.get)
    if d[e] > 6: e = "inside"
    rows.setdefault(e, []).append((cx if e in ("top", "bottom", "inside") else cy, r, v, cx, cy))
bad = 0
for e, l in rows.items():
    if e == "inside": print("inside:", ", ".join("%s %s (%.1f, %.1f)" % (r, v, x, y) for _, r, v, x, y in sorted(l))); continue
    l.sort(); print("\n%s edge\n| from | to | between middles | two plugs need | room |\n|---|---|---|---|---|" % e)
    for (a, r, v, *_), (c, s, w, *_) in zip(l, l[1:]):
        need = (BODY.get(v, 12) + BODY.get(w, 12)) / 2; bad += c - a < need
        print("| %s %s | %s %s | %.1f | %.1f | %.1f%s |" % (r, v, s, w, c - a, need, c - a - need, " **LOOK**" if c - a < need else ""))
print("\n%d places to look at" % bad)
