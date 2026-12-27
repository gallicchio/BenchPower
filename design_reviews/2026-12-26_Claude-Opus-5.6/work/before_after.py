"""Two order packages against each other, layer by layer, from the plotted files alone: what copper, mask, paste, ink and holes came and went, and in which net.
    python before_after.py OLD_RELEASE_DIR NEW_RELEASE_DIR        (a python with shapely)"""
import collections, csv, io, math, os, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "gen")]; sys.dont_write_bytecode = True
import plotted as p, shapely
from shapely.geometry import Point
from shapely.strtree import STRtree
from concurrent.futures import ProcessPoolExecutor
NAME = "BenchPower_revA_"


def key(g):
    return tuple(round(v, 3) for v in (*g.centroid.coords[0], g.area))


def layer(a):
    """Shapes gone and new, by net; the pours by area."""
    n, A, B = a
    out = []
    small = lambda L: collections.Counter((t.net or "", t.kind, key(t.shape)) for t in L if t.kind != "region")      # noqa: E731
    x, y = small(A), small(B)
    for tag, d in (("gone", x - y), ("new ", y - x)):
        c = collections.Counter((net, kind) for net, kind, _ in d.elements())
        out.append("   %s flashes and strokes: %s" % (tag, ", ".join("%d %s %s" % (k, net or "(no net)", kind) for (net, kind), k in c.most_common(12)) or "none"))
    if n.endswith("Cu"):
        for net in sorted({t.net or "" for t in A + B if t.kind == "region"}):
            u, w = (shapely.union_all([t.shape for t in L if t.kind == "region" and (t.net or "") == net]) for L in (A, B))
            less, more = u.difference(w).area, w.difference(u).area
            pu, pw = ([g for g in shapely.get_parts(s) if g.area > 0.01] for s in (u, w))
            if less > 0.05 or more > 0.05 or len(pu) != len(pw):
                out.append("   pour %-10s %9.1f mm2 in %d pieces, now %9.1f in %d; less %.1f, more %.1f" % (net, u.area, len(pu), w.area, len(pw), less, more))
    return n, out


def main():
    old, new = sys.argv[1:3]
    a, b = (p.read(os.path.join(d, NAME + "gerbers.zip")) for d in (old, new))
    names = p.LAYERS + ["F_Mask", "B_Mask", "F_Paste", "B_Paste", "F_Silkscreen", "Edge_Cuts"]
    with ProcessPoolExecutor(6) as ex:
        for n, out in ex.map(layer, [(n, a[n], b[n]) for n in names]):
            print(n); print("\n".join(out))
    for kind in ("PTH", "NPTH"):
        x, y = (collections.Counter(key(h) for h in d[kind]) for d in (a, b))
        print("%s: %d gone, %d new; the new ones' diameters: %s" % (kind, sum((x - y).values()), sum((y - x).values()), dict(collections.Counter("%.2f" % (2 * math.sqrt(k[2] / math.pi)) for k in (y - x).elements()))))
    known = {key(h) for h in a["PTH"]}
    vias = [h.centroid for h in b["PTH"] if key(h) not in known]
    for l in p.LAYERS:                                                        # how near the new holes come to copper that is not ground
        other = [t for t in b[l] if t.net not in ("GND", "", None)]
        tree = STRtree([t.shape for t in other])
        near = sorted((round(v.distance(other[k].shape) - 0.1, 3), other[k].net, other[k].kind, "(%.1f, %.1f)" % (v.x, 150 - v.y)) for v in vias for k in [int(tree.nearest(v))])
        fast = [t for t in other if t.kind == "stroke" and (t.net or "").endswith(("_DP", "_DM"))]
        ft = STRtree([t.shape for t in fast]) if fast else None
        f = min(((round(v.distance(fast[int(ft.nearest(v))].shape) - 0.1, 2), fast[int(ft.nearest(v))].net) for v in vias), default=None) if fast else None
        print("%-7s new holes' walls to other nets, nearest: %s; to a USB pair's track: %s" % (l, near[:2], f))
    for f in ("cpl_jlcpcb_upload.csv", "bom.csv"):
        x, y = (collections.Counter(tuple(r) for r in csv.reader(io.StringIO(open(os.path.join(d, NAME + f), encoding="utf-8-sig").read()))) for d in (old, new))
        print(f); [print("   -", ",".join(r)[:230]) for r in (x - y)]; [print("   +", ",".join(r)[:230]) for r in (y - x)]


if __name__ == "__main__":
    main()
