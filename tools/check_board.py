#!/usr/bin/env python3
"""What KiCad's rules do not see, checked on the written board:  python3 tools/check_board.py [BOARD] [--planted]

    barrier     no copper of the PC's side within 5 mm of the bench's, seen from above through all the layers (KiCad's clearance rule looks
                at one layer at a time, and between two layers there are only 0.2 mm of glass)
    pairs       D+ and D- of every USB pair equally long, within 2.5 mm from chip to chip (17 ps; USB 2.0 allows 100 ps in the cable
                alone); within 10 mm for the three RP2354As, which only do 12 Mbit/s
    bypass      every capacitor that gen/place/tiles.py ties to a supply pin within 4 mm of it
    power       nothing of a net that carries amperes left to a thin track: every pad of it in one piece of copper with its pours
    loops       the switching loop of every converter closed on the front: the switch and its input capacitors in one piece of the front's copper,
                at both ends, and not through vias and a plane
    sense       the monitors' IN+ and IN- (and the TPS55288s' ISP and ISN) meet the copper of their nets at their shunt's pad and nowhere else
    edge        copper 0.3 mm from the edge
    regulators  the switching node of each RP2354A's core regulator one piece of the front's copper from the pin to the coil, with no via in it
    screws      nothing but ground within 3.5 mm of a mounting hole's middle on the two outsides: a washer is that wide, and solder mask is paint
    shells      no track or via under a USB-C socket's metal shell on the front but ground and the socket's own nets
    dots        three fiducials at least, not in one line, 5 mm from the edge, each the only copper in its opening of the mask

--planted runs each check on the board with a fault put in, and fails if it is not found. Runs inside KiCad's Python.
"""
import collections, math, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, "gen"), os.path.join(ROOT, "gen", "place")]
# What one process does, in the order of the report: each loads the board (4 s) and they run side by side, which is three times as fast as one after another.
GROUPS = ["barrier", "pairs,bypass", "power", "loops,sense,edge", "regulators,screws,shells,dots,heat,values,nets,necks", "fills"]
if "--inside" not in sys.argv:
    import subprocess, kienv
    runs = [subprocess.Popen(kienv.python() + [os.path.abspath(__file__), "--inside", g] + sys.argv[1:], cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE) for g in GROUPS]
    code = 0
    for g, p in zip(GROUPS, runs):
        out, err = p.communicate()
        lines = [x for x in out.splitlines() if "Font '" not in x and "memory leak" not in x]
        print("\n".join(lines))
        if p.returncode not in (0, 1) or {x.split()[0] for x in lines if x[:1].strip()} != set(g.split(",")):
            print("THE CHECKS %s DID NOT ALL RUN\n%s" % (g, err[-2000:])); code = 1
        code |= p.returncode != 0
    sys.exit(code)
import pcbnew                                                                                              # noqa: E402
import board_info as BI                                                                                    # noqa: E402
mm, MM = pcbnew.FromMM, pcbnew.ToMM
B = lambda v: (MM(v.x) - 50.0, MM(v.y) - 30.0)                                                             # noqa: E731
BARRIER, SKEW, BYPASS = 5.0, 2.5, 4.0


def side(f, p):
    """The net that a pad counts as: a pin without one belongs to the side its part stands on (the isolator's pins 1 to 10 are the PC's)."""
    n = p.GetNetname()
    if n and not n.startswith("unconnected"):
        return n
    if f.GetReference() == "U100":
        return "PC_" if int(p.GetNumber()) <= 10 else "bench"
    return "PC_" if any(q.GetNetname().startswith("PC_") for q in f.Pads()) else "bench"


def copper(board, want):
    """Everything of the wanted nets, all layers pressed into one: tracks, vias, pads and filled zones."""
    ps = pcbnew.SHAPE_POLY_SET()
    for t in board.GetTracks():
        if want(t.GetNetname()):
            t.TransformShapeToPolygon(ps, t.GetLayer() if t.GetClass() != "PCB_VIA" else pcbnew.F_Cu, 0, mm(0.005), pcbnew.ERROR_OUTSIDE)
    for f in board.GetFootprints():
        for p in f.Pads():
            if p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH and want(side(f, p)):
                for layer in p.GetLayerSet().CuStack():
                    p.TransformShapeToPolygon(ps, layer, 0, mm(0.005), pcbnew.ERROR_OUTSIDE)
    for z in board.Zones():
        if not z.GetIsRuleArea() and want(z.GetNetname()):
            for layer in z.GetLayerSet().CuStack():
                ps.BooleanAdd(z.GetFilledPolysList(layer))
    ps.Simplify()
    return ps


def barrier(board):
    pc = copper(board, lambda n: n.startswith("PC_"))
    rest = copper(board, lambda n: not n.startswith("PC_"))
    if pc.IsEmpty() or rest.IsEmpty():
        return ["one side has no copper: nothing was checked"], ""
    # the largest inflation of the PC's copper that still touches nothing: by halving
    lo, hi = 0.0, 8.0
    def touches(d):
        a = pcbnew.SHAPE_POLY_SET(pc); a.Inflate(mm(d), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, mm(0.01)); a.BooleanIntersection(rest)
        return a
    for _ in range(10):
        m = (lo + hi) / 2
        lo, hi = (lo, m) if touches(m).OutlineCount() else (m, hi)
    out = []
    if lo < BARRIER - 0.01:
        a = touches(BARRIER)
        for i in range(min(6, a.OutlineCount())):
            x, y = B(a.Outline(i).BBox().GetCenter()); out.append("bench copper %.2f mm at the nearest from the PC's, about (%.1f, %.1f)" % (lo, x, y))
    return out, "%.2f mm between the two sides, through all layers" % lo


def way(board, net):
    """The length of a net's copper between the two of its chips and sockets that are farthest apart along it, vias counted as 1.6 mm."""
    segs = [(B(t.GetStart()), B(t.GetEnd()), t.GetLayer()) for t in board.GetTracks() if t.GetNetname() == net and t.GetClass() != "PCB_VIA"]
    vias = [B(t.GetPosition()) for t in board.GetTracks() if t.GetNetname() == net and t.GetClass() == "PCB_VIA"]
    pads = [(f.GetReference(), p) for f in board.GetFootprints() for p in f.Pads() if p.GetNetname() == net]
    chips = [q for q in pads if q[0][0] in "UJ"]
    pads = chips if len({r for r, _ in chips}) > 1 else [q for q in pads if q[0][0] in "UJR"]             # a pair may end at its 27 ohm
    key = lambda q, l: (round(q[0], 2), round(q[1], 2), l)                                                # noqa: E731
    ends = {(q, l) for a, b, l in segs for q in (a, b)}
    graph = collections.defaultdict(list)
    def join(u, v, d):
        graph[u].append((v, d)); graph[v].append((u, d))
    for a, b, l in segs:
        L = math.dist(a, b)
        met = []                                                                 # a via the track touches, though not at its centre
        for q in vias if L else ():
            t = max(0.0, min(L, ((q[0] - a[0]) * (b[0] - a[0]) + (q[1] - a[1]) * (b[1] - a[1])) / L))
            if math.dist(q, (a[0] + (b[0] - a[0]) * t / L, a[1] + (b[1] - a[1]) * t / L)) < 0.2:
                met.append((t, q))
        on = sorted({0.0, L} | {math.dist(a, q) for q, m in ends if m == l and abs(math.dist(a, q) + math.dist(q, b) - L) < 0.004} | {t for t, _ in met})
        at = [key((a[0] + (b[0] - a[0]) * t / L, a[1] + (b[1] - a[1]) * t / L), l) for t in on]
        for (u, t), (v, w) in zip(zip(at, on), zip(at[1:], on[1:])):
            join(u, v, w - t)
        for t, q in met:
            join(key((a[0] + (b[0] - a[0]) * t / L, a[1] + (b[1] - a[1]) * t / L), l), ("via", *q), 0.8)
    layers = {l for _, _, l in segs}
    for q in vias:
        for l in layers:
            join(key(q, l), ("via", *q), 0.8)
    for k, (ref, p) in enumerate(pads):
        for q, l in ends:
            if p.IsOnLayer(l) and p.HitTest(pcbnew.VECTOR2I(mm(50 + q[0]), mm(30 + q[1]))):
                join(key(q, l), (ref, k), 0.0)
        for q in vias:
            if p.HitTest(pcbnew.VECTOR2I(mm(50 + q[0]), mm(30 + q[1]))):
                join(("via", *q), (ref, k), 0.0)
    import heapq
    best = 0.0
    refs = sorted({r for r, _ in pads})
    for r in refs:
        dist, heap = {}, [(0.0, str(k), (r, k)) for k, (o, _) in enumerate(pads) if o == r]
        while heap:
            d, _, u = heapq.heappop(heap)
            if u in dist:
                continue
            dist[u] = d
            for v, w in graph[u]:
                if v not in dist:
                    heapq.heappush(heap, (d + w, str(v), v))
        for o in refs:
            ds = [dist[o, k] for k, (x, _) in enumerate(pads) if x == o and (o, k) in dist]
            if o != r and not ds:
                return None
            if o != r:
                best = max(best, min(ds))
    return best


def pairs(board):
    """D+ and D- of every pair, each measured along its copper."""
    names = {t.GetNetname() for t in board.GetTracks()}
    out, worst, far, n = [], (0, "-"), (0, "-"), 0
    for dp in sorted(x for x in names if re.search(r"(_DP|_UDP)$", x)):
        a, b = way(board, dp), way(board, dp[:-1] + "M")
        n += 1
        if a is None or b is None:
            out.append("%s: a leg is not whole" % dp[:-3]); continue
        worst, far = max(worst, (abs(a - b), dp[:-3])), max(far, (a, dp[:-3]))
        if abs(a - b) > (10.0 if re.match(r"(MCU|PRB\d|M|P\d)_", dp) else SKEW):
            out.append("%s: %.1f and %.1f mm" % (dp[:-3], a, b))
    return out, "%d pairs, the least equal, %s, differs by %.1f mm; the longest, %s, is %.0f mm" % (n, worst[1], worst[0], far[1], far[0])


def bypass(board):
    import floorplan, tiles
    pad = {(f.GetReference(), p.GetNumber()): (B(p.GetPosition()), p.GetNetname(), max(MM(p.GetBoundingBox().GetWidth()), MM(p.GetBoundingBox().GetHeight())) / 2) for f in board.GetFootprints() for p in f.Pads()}
    import blocks, model
    T = tiles.tiles(blocks.build(model.Circuit("x")))
    out, n, worst = [], 0, (0, "")
    for name, add, _, _ in floorplan.PLACED:
        for a, pa, b, pb, w in T[name]["springs"]:
            if w < 4 or a[0] != "C":
                continue
            a, b = floorplan.rename(a, add), floorplan.rename(b, add)
            (p, na, _), (q, nb, r) = pad[a, pa], pad[b, pb]
            d = max(0.0, math.dist(p, q) - (r if r > 1 else 0)); n += 1
            if na != nb:
                out.append("%s.%s (%s) is tied to %s.%s (%s), another net" % (a, pa, na, b, pb, nb))
            worst = max(worst, (d, "%s to %s.%s" % (a, b, pb)))
            if d > BYPASS:
                out.append("%s is %.1f mm from %s.%s (%s)" % (a, d, b, pb, na))
    return out, "%d capacitors, the farthest %.1f mm (%s)" % (n, *worst)


AMPS = re.compile(r"^(VBSW\d|VBUS\d|P\d_SW|OUT\d|S\d_SW\d|S\d_VO|SUP\d|SW_5V|5V_L|SW_3V3|12V_XT|12V_IN|12V_MID|12V_SW)$")


def power(board):
    """In every net that carries amperes, the pads that carry them (over 0.29 mm wide both ways, or a connector's) hang together through
    zones, pads and vias alone: take the tracks away and see."""
    out, n = [], 0
    sensing = {f.GetReference() for f in board.GetFootprints() if f.GetValue().startswith(("INA226", "LM7480"))} | {"D202"}      # the gate's clamp
    nets = sorted({p.GetNetname() for f in board.GetFootprints() for p in f.Pads() if AMPS.match(p.GetNetname())})
    for net in nets:
        measured = sensing | ({"U3%s00" % net[3]} if net.startswith("SUP") else set())        # the converter's ISN pin
        layers = {}
        for l in board.GetEnabledLayers().CuStack():
            ps = pcbnew.SHAPE_POLY_SET()
            for z in board.Zones():
                if not z.GetIsRuleArea() and z.GetNetname() == net and z.GetLayerSet().Contains(l):
                    ps.BooleanAdd(z.GetFilledPolysList(l))
            layers[l] = ps
        items = []                                                                    # (what, layers, position, polygon)
        for f in board.GetFootprints():
            for p in f.Pads():
                if p.GetNetname() == net:
                    items.append(("%s.%s" % (f.GetReference(), p.GetNumber()), p))
        for t in board.GetTracks():
            if t.GetClass() == "PCB_VIA" and t.GetNetname() == net:
                items.append((None, t))
        islands = [(l, i) for l, ps in layers.items() for i in range(ps.OutlineCount())]
        up = list(range(len(items) + len(islands)))
        def find(k):
            while up[k] != k:
                up[k] = up[up[k]]; k = up[k]
            return k
        shapes = {}
        for k, (l, i) in enumerate(islands):
            one = pcbnew.SHAPE_POLY_SET(); one.AddOutline(layers[l].Outline(i))
            for h in range(layers[l].HoleCount(i)):
                one.AddHole(layers[l].Hole(i, h), 0)
            shapes[k] = one
        for q, (what, it) in enumerate(items):
            for k, (l, i) in enumerate(islands):
                if it.IsOnLayer(l) and shapes[k].BBox().Intersects(it.GetBoundingBox()):
                    ps = pcbnew.SHAPE_POLY_SET(); it.TransformShapeToPolygon(ps, l, 0, mm(0.005), pcbnew.ERROR_OUTSIDE); ps.BooleanIntersection(shapes[k])
                    if ps.OutlineCount():
                        up[find(q)] = find(len(items) + k)
        groups = collections.defaultdict(list)
        for q, (what, it) in enumerate(items):
            if what and min(MM(it.GetBoundingBox().GetWidth()), MM(it.GetBoundingBox().GetHeight())) > 0.29 and what.split(".")[0] not in measured:
                groups[find(q)].append(what)
        n += 1
        if len(groups) > 1:
            big = max(groups.values(), key=len)
            for g in groups.values():
                if g is not big:
                    small = [w for w in g if not re.match(r"^(R|C)", w)]
                    if small:
                        out.append("%s: %s not in one piece of copper with %s" % (net, " ".join(small), " ".join(big[:4])))
    return out, "%d nets" % n


LOOPS = [("U220.3", "C261.1"), ("U220.4", "C261.2"), ("U210.8", "C230.1", "C231.1", "C233.1"), ("U210.9", "C231.2", "C233.2")]          # C230's ground goes down through its own two vias, 0.1 mm to the plane
for _n in range(1, 5):
    LOOPS += [tuple(x.replace("#", str(_n)) for x in t) for t in (("Q3#00.5", "C3#04.1", "C3#00.1", "C3#01.1"), ("Q3#01.1", "Q3#01.3", "C3#04.2", "C3#00.2"))]


def loops(board):
    pads = {}
    for f in board.GetFootprints():
        for p in f.Pads():
            pads.setdefault("%s.%s" % (f.GetReference(), p.GetNumber()), []).append(p)
    front, out = {}, []
    for row in LOOPS:
        net = pads[row[0]][0].GetNetname()
        if net not in front:
            front[net] = pcbnew.SHAPE_POLY_SET()
            for z in board.Zones():
                if not z.GetIsRuleArea() and z.GetNetname() == net and z.IsOnLayer(pcbnew.F_Cu):
                    front[net].BooleanAdd(z.GetFilledPolysList(pcbnew.F_Cu))
        on = {}
        for w in row:
            for p in pads[w]:
                a = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(a, pcbnew.F_Cu, 0, mm(0.005), pcbnew.ERROR_OUTSIDE)
                for i in range(front[net].OutlineCount()):
                    if front[net].Outline(i).BBox().Intersects(a.BBox()):
                        one = pcbnew.SHAPE_POLY_SET(); one.AddOutline(front[net].Outline(i)); one.BooleanIntersection(a)
                        if one.OutlineCount():
                            on.setdefault(w, set()).add(i)
        for w in row[1:]:
            if not on.get(w, set()) & on.get(row[0], set()):
                out.append("%s: %s meets %s only through vias" % (net, w, row[0]))
    return out, "%d ends of the converters' input loops" % len(LOOPS)


def sense(board):
    """From each measuring pin along its tracks and vias: where they first touch a pour or a plane of the net, or the shunt."""
    fps = list(board.GetFootprints())
    laid, zones = collections.defaultdict(list), collections.defaultdict(list)
    for t in board.GetTracks():
        laid[t.GetNetname()].append(t)
    for z in board.Zones():
        if not z.GetIsRuleArea():
            zones[z.GetNetname()].append(z)
    cu, out, n = list(board.GetEnabledLayers().CuStack()), [], 0
    todo = []
    for f in fps:
        if f.GetValue() == "INA226":
            a, b = (f.FindPadByNumber(k) for k in ("10", "9"))
            nets = {a.GetNetname(), b.GetNetname()}
            near = [g for g in fps if g.GetReference()[0] == "R" and {p.GetNetname() for p in g.Pads()} == nets]
            s = min(near, key=lambda g: (g.GetPosition() - f.GetPosition()).EuclideanNorm())
            todo += [(f, a, s), (f, b, s)]
        elif f.GetValue() == "TPS55288":
            s = board.FindFootprintByReference("R" + f.GetReference()[1:3] + "06")
            todo += [(f, f.FindPadByNumber(k), s) for k in ("12", "13")]
    for f, pad, s in todo:
        n += 1
        net = pad.GetNetname()
        goal = next(p for p in s.Pads() if p.GetNetname() == net)
        box = goal.GetBoundingBox(); box.Inflate(mm(0.75))
        name = "%s.%s (%s)" % (f.GetReference(), pad.GetNumber(), net)
        def inside(p, l): return any(z.IsOnLayer(l) and z.HitTestFilledArea(l, p, 0) for z in zones[net])     # noqa: E306, B023
        seen, front, far, home = set(), [(pad.GetPosition(), pcbnew.F_Cu)], [], False                    # an odd pad's own position may lie beside its copper
        own = [p for g in fps if g.GetReference() != s.GetReference() for p in g.Pads() if p.GetNetname() == net and p.IsOnLayer(pcbnew.F_Cu)]
        front += [(e, pcbnew.F_Cu) for t in laid[net] if t.GetClass() != "PCB_VIA" and t.IsOnLayer(pcbnew.F_Cu) for e in (t.GetStart(), t.GetEnd()) if pad.HitTest(e)]
        touched = {(f.GetReference(), pad.GetNumber())}
        if inside(pad.GetPosition(), pcbnew.F_Cu):
            far.append(pad.GetPosition())
        while front:
            p, l = front.pop()
            for k, t in enumerate(laid[net]):
                if k in seen or not t.IsOnLayer(l) or not t.HitTest(p, mm(0.02)):
                    continue
                seen.add(k)
                if t.GetClass() == "PCB_VIA":
                    for q in cu:
                        if goal.HitTest(t.GetPosition()):
                            home = True
                        elif inside(t.GetPosition(), q):
                            far.append(t.GetPosition())
                        front.append((t.GetPosition(), q))
                    continue
                a, b = t.GetStart(), t.GetEnd()
                steps = max(2, int(MM(t.GetLength()) / 0.1))
                pts = [pcbnew.VECTOR2I(int(a.x + (b.x - a.x) * i / steps), int(a.y + (b.y - a.y) * i / steps)) for i in range(steps + 1)]
                if (pts[0] - p).EuclideanNorm() > (pts[-1] - p).EuclideanNorm():
                    pts.reverse()
                for q in pts:
                    if box.Contains(q) and (goal.HitTest(q) or inside(q, l)):
                        home = True
                    elif inside(q, l):
                        far.append(q)
                    else:
                        front.append((q, l)); continue
                    break
            for q in own:                                                           # through another pad on the way, and out by its tracks
                k = (q.GetParentFootprint().GetReference(), q.GetNumber())
                if l == pcbnew.F_Cu and k not in touched and q.HitTest(p):
                    touched.add(k); front.append((q.GetPosition(), l))
                    if inside(q.GetPosition(), l):
                        far.append(q.GetPosition())
        if far:
            out.append("%s also meets its net's copper at (%.1f, %.1f), away from %s" % ((name,) + B(far[0]) + (s.GetReference(),)))
        elif not home:
            out.append("%s has no line of its own to %s" % (name, s.GetReference()))
    return out, "%d pins at their shunts" % n


def edge(board):
    ps = pcbnew.SHAPE_POLY_SET(); board.GetBoardPolygonOutlines(ps, True) if board.GetBoardPolygonOutlines.__doc__ and "bool" in board.GetBoardPolygonOutlines.__doc__ else board.GetBoardPolygonOutlines(ps)
    ps.Inflate(-mm(0.29), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, mm(0.01))
    cu = pcbnew.SHAPE_POLY_SET()
    for t in board.GetTracks():
        t.TransformShapeToPolygon(cu, t.GetLayer() if t.GetClass() != "PCB_VIA" else pcbnew.F_Cu, 0, mm(0.005), pcbnew.ERROR_OUTSIDE)
    for z in board.Zones():
        if not z.GetIsRuleArea():
            for l in z.GetLayerSet().CuStack():
                cu.BooleanAdd(z.GetFilledPolysList(l))
    cu.BooleanSubtract(ps)
    return ["copper within 0.3 mm of the edge at (%.1f, %.1f)" % B(cu.Outline(i).BBox().GetCenter()) for i in range(min(5, cu.OutlineCount()))], ""


def front_of(board, net, layer=pcbnew.F_Cu):
    """The pours, pads, tracks and vias of a net on one layer, joined."""
    ps = pcbnew.SHAPE_POLY_SET()
    for z in board.Zones():
        if not z.GetIsRuleArea() and z.GetNetname() == net and z.IsOnLayer(layer):
            ps.BooleanAdd(z.GetFilledPolysList(layer))
    for t in board.GetTracks():
        if t.GetNetname() == net and t.IsOnLayer(layer):
            t.TransformShapeToPolygon(ps, layer, 0, mm(0.005), pcbnew.ERROR_OUTSIDE)
    for f in board.GetFootprints():
        for p in f.Pads():
            if p.GetNetname() == net and p.IsOnLayer(layer):
                p.TransformShapeToPolygon(ps, layer, 0, mm(0.005), pcbnew.ERROR_OUTSIDE)
    ps.Simplify()
    return ps


def regulators(board):
    nets = sorted({p.GetNetname() for f in board.GetFootprints() for p in f.Pads() if p.GetNetname().startswith("LX_")})
    out = [] if len(nets) == 3 else ["%d switching nodes found, not 3" % len(nets)]
    for net in nets:
        n = front_of(board, net).OutlineCount()
        if n != 1:
            out.append("%s is in %d pieces on the front" % (net, n))
        if any(t.GetNetname() == net and t.GetClass() == "PCB_VIA" for t in board.GetTracks()):
            out.append("%s has a via" % net)
        pour = pcbnew.SHAPE_POLY_SET()
        for z in board.Zones():
            if z.GetNetname() == net and not z.GetIsRuleArea():
                pour.BooleanAdd(z.GetFilledPolysList(pcbnew.F_Cu))
        for f in board.GetFootprints():
            for p in f.Pads():
                if p.GetNetname() == net:
                    a = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(a, pcbnew.F_Cu, 0, mm(0.005), pcbnew.ERROR_OUTSIDE); a.BooleanIntersection(pour)
                    if not a.OutlineCount():
                        out.append("%s: the pour does not reach %s.%s" % (net, f.GetReference(), p.GetNumber()))
    return out, "%d switching nodes" % len(nets)


SCREW, SHELL = 3.5, (-4.47, -3.65, 4.47, 3.65)


def foreign(board, area, layers, own):
    """What of the nets not in `own` has copper inside a polygon."""
    seen = {}
    def look(ps, net, layer, what):
        ps.BooleanIntersection(area)
        if ps.OutlineCount():
            seen.setdefault((net, what), B(ps.Outline(0).BBox().GetCenter()))
    for layer in layers:
        for t in board.GetTracks():
            if t.GetNetname() not in own and t.IsOnLayer(layer) and area.BBox().Intersects(t.GetBoundingBox()):
                ps = pcbnew.SHAPE_POLY_SET(); t.TransformShapeToPolygon(ps, layer, 0, mm(0.005), pcbnew.ERROR_OUTSIDE); look(ps, t.GetNetname(), layer, "a via" if t.GetClass() == "PCB_VIA" else "a track")
        for z in board.Zones():
            if not z.GetIsRuleArea() and z.GetNetname() not in own and z.IsOnLayer(layer) and area.BBox().Intersects(z.GetBoundingBox()):
                look(pcbnew.SHAPE_POLY_SET(z.GetFilledPolysList(layer)), z.GetNetname(), layer, "a pour")
    return ["%s of %s at (%.1f, %.1f)" % (what, net, *at) for (net, what), at in sorted(seen.items())]


def screws(board):
    import floorplan
    out = []
    for x, y in floorplan.HOLES:
        ring = pcbnew.SHAPE_POLY_SET(); ring.NewOutline()
        for k in range(48):
            ring.Append(mm(50 + x + SCREW * math.cos(k * math.pi / 24)), mm(30 + y + SCREW * math.sin(k * math.pi / 24)))
        out += ["%s, under the screw at (%.1f, %.1f)" % (w, x, y) for w in foreign(board, ring, (pcbnew.F_Cu, pcbnew.B_Cu), {"GND"})]
    return out, "%d mounting holes" % len(floorplan.HOLES)


def shells(board):
    out, n = [], 0
    for ref in ("J100", "J1500", "J1600", "J1700", "J1800"):
        f = board.FindFootprintByReference(ref); n += 1
        turn = math.radians(f.GetOrientationDegrees()); c, s = math.cos(turn), math.sin(turn)
        x0, y0, x1, y1 = SHELL
        box = pcbnew.SHAPE_POLY_SET(); box.NewOutline()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            box.Append(f.GetPosition().x + mm(x * c + y * s), f.GetPosition().y + mm(-x * s + y * c))
        own = {"GND", "PC_GND"} | {p.GetNetname() for p in f.Pads()}
        out += ["%s, under the shell of %s" % (w, ref) for w in foreign(board, box, (pcbnew.F_Cu,), own)]
    return out, "%d USB-C sockets" % n


def dots(board):
    """The placing machine's marks: a dot of copper without a net in an opening of the mask that bares nothing else."""
    import floorplan as FP
    out, at = [], []
    rounds = [g for g in board.GetDrawings() if g.GetClass() == "PCB_SHAPE" and g.GetShape() == pcbnew.SHAPE_T_CIRCLE and g.IsSolidFill()]
    for g in rounds:
        if g.GetLayer() != pcbnew.F_Cu:
            continue
        c, r = g.GetCenter(), g.GetRadius()
        x, y = B(c)
        holes = [m.GetRadius() for m in rounds if m.GetLayer() == pcbnew.F_Mask and m.GetCenter() == c]
        if not holes or max(holes) < 1.9 * r:
            out.append("the dot at (%.1f, %.1f) has no opening twice as wide" % (x, y)); continue
        if min(x, y, FP.W - x, FP.H - y) < 5:
            out.append("the dot at (%.1f, %.1f) stands under 5 mm from the edge" % (x, y))
        ring = pcbnew.SHAPE_POLY_SET(); ring.NewOutline()
        for k in range(48):
            ring.Append(int(c.x + max(holes) * math.cos(k * math.pi / 24)), int(c.y + max(holes) * math.sin(k * math.pi / 24)))
        out += ["%s, in the opening of the dot at (%.1f, %.1f)" % (w, x, y) for w in foreign(board, ring, (pcbnew.F_Cu,), set())]
        at.append((x, y))
    wide = max([abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) / 2 for a in at for b in at for c in at], default=0)
    if wide < 0.25 * FP.W * FP.H:
        out.append("%d dots, and no three of them span a quarter of the board" % len(at))
    return out, "%d fiducials" % len(at)


def fills(board):
    """The pours in the file are what KiCad makes of them under the project's rules: whoever opens the board and fills them changes nothing."""
    zones = [(z, l) for z in board.Zones() if not z.GetIsRuleArea() for l in z.GetLayerSet().Seq()]
    look = lambda z, l: (z.GetFilledPolysList(l).Area() / 1e12, z.GetFilledPolysList(l).OutlineCount())            # noqa: E731
    was = [look(z, l) for z, l in zones]
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    out = []
    for (z, l), (a, n) in zip(zones, was):
        b, m = look(z, l)
        if m != n or abs(b - a) > max(0.05, 1e-4 * a):
            out.append("%s, %s: %.1f mm2 in %d pieces in the file, %.1f in %d when filled again" % (z.GetZoneName() or z.GetNetname(), board.GetLayerName(l), a, n, b, m))
    return out, "%d fills" % len(zones)


LEAST = {"AON7544 12V": ("5", 4), "BSC014N04LS": ("5", 25), "RP2354A": ("61", 9), "TCA6416A": ("25", 4), "TPS55288": ("24", 3), "TPS56A37": ("9", 4), "USB2514B": ("37", 21)}      # which land, and its holes


def heat(board):
    """The holes that take a chip's heat down are all there: a net check is content with one."""
    out, n = [], 0
    vias = collections.defaultdict(list)
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            vias[t.GetNetname()].append(t.GetPosition())
    kinds = {kind.split()[0] for kind in LEAST}
    for f in [f for f in board.GetFootprints() if f.GetValue() in kinds]:
        for kind, (num, least) in LEAST.items():
            if f.GetValue() == kind.split()[0]:
                lands = [p for p in f.Pads() if p.GetNumber() == num and (" " not in kind or p.GetNetname() == kind.split()[1])]
                if lands:
                    n += 1
                    shapes = [(p.GetBoundingBox(), p.GetEffectiveShape(pcbnew.F_Cu)) for p in lands]
                    k = sum(p.GetDrillSize().x > 0 for p in lands) + sum(any(b.Contains(v) and s.Collide(v, 0) for b, s in shapes) for v in vias[lands[0].GetNetname()])
                    if k < least:
                        out.append("%s.%s (%s) has %d holes, %d planned" % (f.GetReference(), num, f.GetValue(), k, least))
    return out, "%d lands" % n


def values(board):
    """What each part on the board says it is, and its order code if it is a part of one maker, against the circuit's model. (A resistor's and a capacitor's
    code comes from gen/passives.json into the order; mfg/make_release.py holds each code's record at JLCPCB against the model's value.)"""
    import blocks, model
    parts, out = blocks.build(model.Circuit("x")).parts, []
    on = {f.GetReference(): f for f in board.GetFootprints() if not f.GetReference().startswith("H") or f.GetReference() in parts}
    for ref in sorted(set(parts) ^ set(on)):
        out.append("%s is %s" % (ref, "not on the board" if ref in parts else "not in the circuit"))
    for ref in sorted(set(parts) & set(on)):
        t = parts[ref].type
        f, code = on[ref], t.lcsc or ""
        has = (f.GetValue(), f.GetFieldText("LCSC") if f.HasField("LCSC") else "")
        if has != (t.value, code) and not (getattr(parts[ref], "dnp", False) and has[0] == t.value):
            out.append("%s is %s %s, the circuit has %s %s" % (ref, *has, t.value, code))
    return out, "%d parts" % len(parts)


def necks(board):
    """Where two tracks meet there is copper of 0.09 mm at the least, not two round ends that only touch (gen/joints.py)."""
    import joints
    tracks, vias, pads = [], [], []
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            vias.append((t.GetNetname(), *B(t.GetPosition()), pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu))))
        else:
            tracks.append((t.GetNetname(), board.GetLayerName(t.GetLayer()), *B(t.GetStart()), *B(t.GetEnd()), pcbnew.ToMM(t.GetWidth())))
    for f in board.GetFootprints():
        for p in f.Pads():
            b = p.GetBoundingBox()
            for l in ("F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"):
                if p.IsOnLayer(board.GetLayerID(l)):
                    pads.append((p.GetNetname(), l, *B(pcbnew.VECTOR2I(b.GetLeft(), b.GetTop())), *B(pcbnew.VECTOR2I(b.GetRight(), b.GetBottom()))))
    return ["%s on %s at (%.2f, %.2f): %.3f mm" % (n, l, *p, b) for n, l, p, _, _, b in joints.weak(tracks, vias, pads, 0.09)], "%d tracks" % len(tracks)


def nets(board):
    """Every pad is on the net that the circuit's model gives it. (The schematic is compared with the model when it is drawn; here the board is.)"""
    import blocks, model
    parts, out, n = blocks.build(model.Circuit("x")).parts, [], 0
    for f in board.GetFootprints():
        inst = parts.get(f.GetReference())
        for p in f.Pads() if inst else ():
            want = inst.net.get(p.GetNumber())
            if p.GetNumber() in inst.net:
                n += 1
                if p.GetNetname() != want and not (want is None and p.GetNetname().startswith("unconnected-")):
                    out.append("%s.%s is on %s, the circuit has it on %s" % (f.GetReference(), p.GetNumber(), p.GetNetname() or "no net", want))
    return out, "%d pads" % n


CHECKS = [("barrier", barrier), ("pairs", pairs), ("bypass", bypass), ("power", power), ("loops", loops), ("sense", sense), ("edge", edge),
          ("regulators", regulators), ("screws", screws), ("shells", shells), ("dots", dots), ("heat", heat), ("values", values), ("nets", nets), ("necks", necks), ("fills", fills)]          # fills alone: it fills the pours anew
assert ",".join(GROUPS).split(",") == [n for n, _ in CHECKS]


def plant(board):
    """One fault for each check, on a copy in memory."""
    info = board.GetNetInfo()
    def track(net, a, b, layer, w=0.2):
        t = pcbnew.PCB_TRACK(board); t.SetStart(pcbnew.VECTOR2I(mm(50 + a[0]), mm(30 + a[1]))); t.SetEnd(pcbnew.VECTOR2I(mm(50 + b[0]), mm(30 + b[1]))); t.SetLayer(layer); t.SetWidth(mm(w)); t.SetNet(info.GetNetItem(net)); board.Add(t)
    track("GND", (12, 40), (12, 48), pcbnew.In2_Cu)                                      # an inner layer, under the PC's plane
    leg = [t for t in board.GetTracks() if t.GetNetname() == "HD1_DP" and t.GetClass() != "PCB_VIA"]      # one leg of a pair goes a longer way round
    if leg:
        t = max(leg, key=lambda t: t.GetLength()); (x0, y0), (x1, y1) = B(t.GetStart()), B(t.GetEnd()); far = (x0 + 6, y0 + 6)
        board.Delete(t); track("HD1_DP", (x0, y0), far, pcbnew.F_Cu); track("HD1_DP", far, (x1, y1), pcbnew.F_Cu)
    c = board.FindFootprintByReference("C503"); c.SetPosition(pcbnew.VECTOR2I(mm(60), mm(40)))
    for z in list(board.Zones()):
        if z.GetNetname() == "SUP2" and "into" in z.GetZoneName():
            board.Delete(z)
    for z in list(board.Zones()):
        if z.GetNetname() == "12V" and z.IsOnLayer(pcbnew.F_Cu) and z.HitTestFilledArea(pcbnew.F_Cu, board.FindFootprintByReference("C3204").FindPadByNumber("1").GetPosition(), 0):
            board.Delete(z)
    board.FindFootprintByReference("R2603").SetValue("10m")                                 # half the shunt: twice the trip current
    p = board.FindFootprintByReference("U3100").FindPadByNumber("24")
    board.Delete(next(t for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND" and p.GetEffectiveShape(pcbnew.F_Cu).Collide(t.GetPosition(), 0)))
    board.FindFootprintByReference("L3200").FindPadByNumber("1").SetNet(info.GetNetItem("S2_HG"))      # the coil on the gate's wire: a label on a crossing did that once
    v = pcbnew.PCB_VIA(board); v.SetPosition(board.FindFootprintByReference("U201").FindPadByNumber("8").GetPosition())     # into the 12 V plane at the pin
    v.SetWidth(mm(0.45)); v.SetDrill(mm(0.25)); v.SetNet(info.GetNetItem("12V")); board.Add(v)
    track("GND", (0.1, 70), (0.1, 72), pcbnew.B_Cu)
    track("GND", (170, 70), (171, 70), pcbnew.In2_Cu, 0.15); track("GND", (171.1, 70.1), (172, 70.1), pcbnew.In2_Cu, 0.15)      # two ends that only touch
    for z in list(board.Zones()):
        if z.GetNetname() == "LX_M" and not z.GetIsRuleArea():
            board.Delete(z)
    track("3V3", (60, 77.5), (64, 77.5), pcbnew.B_Cu)
    q = board.FindFootprintByReference("J1500").GetPosition(); x, y = B(q)
    track("ALLOFF_N", (x - 4, y), (x + 4, y), pcbnew.F_Cu)
    import floorplan
    x, y = floorplan.FIDUCIALS[0]; track("GND", (x - 0.9, y - 0.9), (x - 0.9, y + 0.9), pcbnew.F_Cu)      # a ground track inside a fiducial's opening


def main():
    a = [x for x in sys.argv[3:] if not x.startswith("--")]
    board = pcbnew.LoadBoard(a[0] if a else BI.PCB)
    planted = "--planted" in sys.argv
    mine = [(n, f) for n, f in CHECKS if n in sys.argv[sys.argv.index("--inside") + 1].split(",")]
    if planted:
        before = {name: set(f(board)[0]) for name, f in mine}
        plant(board)
    bad = 0
    for name, f in mine:
        faults, note = f(board)
        if planted:
            faults = [x for x in faults if x not in before[name]]
            bad += not faults
            print("%-10s %s" % (name, "finds the planted fault: " + faults[0] if faults else "DOES NOT FIND THE PLANTED FAULT"))
        else:
            bad += bool(faults)
            print("%-10s %s%s" % (name, "ok" if not faults else "%d FAULTS" % len(faults), "   " + note if note else ""))
            for x in faults[:12]:
                print("         " + x)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
