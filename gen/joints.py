"""joints.py - where two tracks of a net only just touch.

KiCad calls tracks joined when their round ends overlap; two ends of 0.15 mm that are 0.141 mm apart have a neck of 0.05 mm between them, and JLCPCB makes no track under
0.09. tools/check_board.py (necks) looks for such places on the finished board. None has been found: the 18 that a first version named lay on a pad or a via, full width,
which it had not counted."""
import collections
import math

LEAST = 0.10                                                                    # mm of copper across a joint


def lens(g, r, s):
    """The width of the overlap of two discs of radii r and s, g apart."""
    if g <= abs(r - s):
        return 2 * min(r, s)
    a = (g * g + r * r - s * s) / (2 * g)
    return 2 * math.sqrt(r * r - a * a) if a < r else 0.0


def meets(p, r, t):
    """The width of the joint between the round end of radius r at p and the track t = (x0, y0, x1, y1, w), and the place on t's middle nearest to p."""
    x0, y0, x1, y1, w = t
    L2 = (x1 - x0) ** 2 + (y1 - y0) ** 2
    s = max(0.0, min(1.0, ((p[0] - x0) * (x1 - x0) + (p[1] - y0) * (y1 - y0)) / L2)) if L2 else 0.0
    q = x0 + s * (x1 - x0), y0 + s * (y1 - y0)
    g = math.dist(p, q)
    if 0 < s < 1:
        d = max(0.0, g - w / 2)
        return (2 * math.sqrt(r * r - d * d) if d < r else 0.0), q
    return lens(g, r, w / 2), q


def weak(tracks, vias, pads=(), least=LEAST):
    """[(net, layer, end, place on the neighbour, its width, neck)] of every track end whose best joint is narrower than it should be: the two places a bridge joins.
    tracks: (net, layer, x0, y0, x1, y1, w); vias: (net, x, y, d); pads: (net, layer, x0, y0, x1, y1), boxes"""
    cell, size = collections.defaultdict(list), 1.0
    for k, t in enumerate(tracks):
        n = max(1, int(math.dist(t[2:4], t[4:6]) / (size / 2)) + 1)
        for c in {(round((t[2] + (t[4] - t[2]) * i / n) / size), round((t[3] + (t[5] - t[3]) * i / n) / size)) for i in range(n + 1)}:
            cell[(t[0], t[1]) + c].append(k)
    at = collections.defaultdict(list)
    for v in vias:
        at[v[0], round(v[1]), round(v[2])].append(v)
    on = collections.defaultdict(list)
    for p in pads:
        on[p[0], p[1]].append(p)
    out = []
    for k, (net, layer, x0, y0, x1, y1, w) in enumerate(tracks):
        for p in ((x0, y0), (x1, y1)):
            best, where, r = 0.0, None, w / 2                                   # where: from, to, the neighbour's width
            cx, cy = round(p[0]), round(p[1])
            near = {j for i in (-1, 0, 1) for m in (-1, 0, 1) for j in cell[net, layer, round(p[0] / size) + i, round(p[1] / size) + m] if j != k}
            for j in near:
                u = tracks[j]
                b, q = meets(p, r, u[2:7])
                if b > best:
                    best, where = b, (p, q, u[6])
                for e in (u[2:4], u[4:6]):                                      # or the neighbour's end against this track's side
                    if math.dist(e, p) < 1.0:
                        b, q = meets(e, u[6] / 2, (x0, y0, x1, y1, w))
                        if b > best:
                            best, where = b, (e, q, u[6])
            for i in (-1, 0, 1):
                for m in (-1, 0, 1):
                    best = max([best] + [lens(math.dist(p, v[1:3]), r, v[3] / 2) for v in at[net, cx + i, cy + m]])
            for b in on[net, layer]:
                d = math.hypot(max(b[2] - p[0], p[0] - b[4], 0), max(b[3] - p[1], p[1] - b[5], 0))
                if d < r:
                    best = max(best, 2 * math.sqrt(r * r - d * d))
            if where and 0 < best < min(least, 0.8 * w):
                out.append((net, layer, where[0], where[1], min(w, where[2]), best))
    return out
