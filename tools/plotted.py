#!/usr/bin/env python3
"""The order's Gerber and drill files as an electrical tester sees them, against the circuit: no KiCad and no board file in between.

    python3 tools/plotted.py [GERBERS.zip] [--planted]      needs numpy and shapely; default mfg/release/BenchPower_revA_gerbers.zip; 45 s

The copper of each layer is put together from the plotted flashes, strokes and regions, and the layers are joined by the plated holes. Then:

    nets        every pad of the circuit (gen/blocks.py) is plotted, all pads of a net hang together, and no two nets do
    necks       the same with every layer's copper 0.05 mm smaller from all sides: a net that falls apart hung on a neck under 0.10 mm
    gaps        between two nets on a layer 0.095 mm at least (JLCPCB makes 0.09)
    holes       from a plated hole's wall to another net's copper 0.20 mm on every layer; from an unplated one's to any copper 0.20 mm
    rings       copper round every plated hole on both outsides: 0.07 mm at least
    edge        copper 0.29 mm from the outline
    shell       under a USB-C socket's steel shell no copper but ground, unless silkscreen ink lies over it
    marks       every 2 mm opening of the mask without a pad bares one whole 1 mm disc of copper without a net's name, no paste, no ink; there are seven
    mask        every pad is open on its side; 0.10 mm of mask between two nets' openings: of a narrower web JLCPCB makes one opening ("will automatically remove
                the solder mask dams", its page on solder mask; the limit is on its capabilities page, both read 2026-12-26); no opening bares two nets; and from
                an opening to another net's copper under the mask 0.09 mm (the same capabilities page)
    paste       every pad that takes a surface part has paste, and all paste lies on a pad's copper
    parts       the placement list and the plotted pads name the same parts
    balance     the share of copper, layer against its partner through the board's middle, and by quarters (limits ours: 25 and 40 points)
    classes     every net class pattern of the project binds a net

Gates 16, 20, 34 and 35 of ai-pcb-design's guide/verification/gates.md. --planted puts faults into the plotted data and fails if one is not found.
"""
import collections, csv, fnmatch, io, json, math, os, re, sys, zipfile
try:
    import numpy as np, shapely
except ImportError:                                                          # the build's python need not have shapely: $SHAPELY_PYTHON or the usual place
    other = os.path.expanduser(os.environ.get("SHAPELY_PYTHON", "~/.local/micromamba/envs/em/bin/python"))
    if not os.path.exists(other) or os.path.realpath(other) == os.path.realpath(sys.executable):
        sys.exit("tools/plotted.py needs numpy and shapely: name a python that has them in SHAPELY_PYTHON")
    os.execv(other, [other] + sys.argv)
from shapely.geometry import LineString, Point, Polygon, box
from shapely.affinity import rotate, translate
from shapely.strtree import STRtree
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "gen"))
RELEASE = os.path.join(ROOT, "mfg", "release")
LAYERS = ["F_Cu", "In1_Cu", "In2_Cu", "In3_Cu", "In4_Cu", "B_Cu"]
NECK, GAP, HOLE, RING, EDGE, WEB, BARE = 0.10, 0.095, 0.20, 0.07, 0.29, 0.10, 0.09
Q = 16                                                                       # chords in a quarter circle
Thing = collections.namedtuple("Thing", "shape net pad kind")                # kind: flash, stroke, region


# ---- the plotted files -----------------------------------------------------------------------------------------------
def macro(body, args):
    """An aperture macro's shape: circles, polygons, lines and rectangles by their corners, which is all that KiCad writes."""
    out = []
    val = lambda t: sum(float(args[int(u[1:]) - 1]) if u[0] == "$" else float(u) for u in t.split("+"))      # noqa: E731
    for prim in body:
        f = prim.split(",")
        if f[0].startswith("0 "):
            continue
        v = [val(x) for x in f]
        if v[0] == 1:
            s = Point(v[3], v[4]).buffer(v[2] / 2, Q); turn = v[5] if len(v) > 5 else 0
        elif v[0] == 4:
            n = int(v[2]); s = Polygon([(v[3 + 2 * i], v[4 + 2 * i]) for i in range(n + 1)]); turn = v[5 + 2 * n]
        elif v[0] == 20:
            a, b = (v[3], v[4]), (v[5], v[6])
            s = LineString([a, b]).buffer(v[2] / 2, cap_style="flat") if a != b and v[2] else Polygon(); turn = v[7]
        else:
            raise ValueError("macro primitive %s" % prim)
        assert v[1] == 1, "a macro that takes away"
        out.append(rotate(s, turn, origin=(0, 0)) if turn else s)
    return shapely.union_all([s if s.is_valid else s.buffer(0) for s in out])


def gerber(text):
    """[(dark, Thing)] of one Gerber file, mm."""
    macros, tools, out = {}, {}, []
    text = re.sub(r"%AM([^*]+)\*(.*?)%", lambda m: macros.__setitem__(m[1], [p.strip() for p in m[2].replace("\n", "").split("*") if p.strip()]) or "", text, flags=re.S)
    assert "%FSLAX46Y46*%" in text and "%MOMM*%" in text, "another number format"
    x = y = 0.0
    tool, dark, mode, region, net, pad, ring, fresh = None, True, 1, None, "", None, [], None

    def add(shape, kind):
        if not shape.is_empty:
            out.append((dark, Thing(shape, net, pad, kind)))
    for m in re.finditer(r"%([^%]*)%|([^*%\n]+)\*", text):
        if m[1] is not None:
            for c in [c for c in m[1].replace("\n", "").split("*") if c]:
                if c.startswith("ADD"):
                    k = re.fullmatch(r"ADD(\d+)([A-Za-z_]\w*),?(.*)", c)
                    a = [float(v) for v in k[3].split("X") if v]
                    if k[2] == "C":
                        s = Point(0, 0).buffer(a[0] / 2, Q); assert len(a) == 1
                    elif k[2] == "R":
                        s = box(-a[0] / 2, -a[1] / 2, a[0] / 2, a[1] / 2)
                    elif k[2] == "O":
                        w, h = a[:2]; r = min(w, h) / 2
                        s = LineString([(-(w / 2 - r), -(h / 2 - r)), (w / 2 - r, h / 2 - r)]).buffer(r, Q) if w != h else Point(0, 0).buffer(r, Q)
                    else:
                        s = macro(macros[k[2]], k[3].split("X"))
                    tools[int(k[1])] = (k[2], a[0] if a else 0, s)
                elif c.startswith("TO.N,"):
                    net = c[5:]
                elif c.startswith("TO.P,"):
                    pad = tuple(c[5:].split(",")[:2])
                elif c.startswith("TO.C,"):
                    pad = (c[5:], None)
                elif c.startswith("TD"):
                    if c == "TD":
                        net, pad = "", None
                elif c in ("LPD", "LPC"):
                    dark = c == "LPD"
                elif not c.startswith(("TF", "TA", "FS", "MO")):
                    raise ValueError(c)
            continue
        c = m[2]
        if c.startswith("G04"):
            continue
        g = re.fullmatch(r"(?:G(0?[123]))?(?:X(-?\d+))?(?:Y(-?\d+))?(?:I(-?\d+))?(?:J(-?\d+))?(?:D(0?\d+))?", c)
        if c == "G36":
            region, ring = [], []; continue
        if c == "G37":
            if len(ring) > 2:
                region.append(ring)
            for r in region:
                p = Polygon(r); s = p if p.is_valid else p.buffer(0)
                a = np.array(r); raw = abs(np.sum(a[:, 0] * np.roll(a[:, 1], -1) - np.roll(a[:, 0], -1) * a[:, 1])) / 2
                assert abs(s.area - raw) < 1e-3 + 1e-5 * raw, "a region of %.4f mm2 was read as %.4f" % (raw, s.area)
                add(s, "region")
            region, ring = None, []; continue
        if c in ("G75", "M02"):
            continue
        if c.startswith("D") and int(c[1:]) >= 10:
            tool = tools[int(c[1:])]; continue
        assert g, c
        if g[1]:
            mode = int(g[1])
        if not (g[2] or g[3] or g[6]):
            continue
        nx, ny = float(g[2]) / 1e6 if g[2] else x, float(g[3]) / 1e6 if g[3] else y
        d = int(g[6]) if g[6] else 1
        if d == 1:
            pts = [(nx, ny)]
            if mode in (2, 3):
                cx, cy = x + float(g[4] or 0) / 1e6, y + float(g[5] or 0) / 1e6
                r, a0, a1 = math.hypot(x - cx, y - cy), math.atan2(y - cy, x - cx), math.atan2(ny - cy, nx - cx)
                if mode == 2 and a1 >= a0 - 1e-9:
                    a1 -= 2 * math.pi
                if mode == 3 and a1 <= a0 + 1e-9:
                    a1 += 2 * math.pi
                n = max(2, int(abs(a1 - a0) * 4 * Q / (2 * math.pi)))
                pts = [(cx + r * math.cos(a0 + (a1 - a0) * i / n), cy + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(1, n)] + pts
            if region is not None:
                ring += pts
            else:
                assert tool[0] == "C", "a stroke with a %s" % tool[0]
                add(LineString([(x, y)] + pts).buffer(tool[1] / 2, Q) if (nx, ny) != (x, y) or len(pts) > 1 else Point(x, y).buffer(tool[1] / 2, Q), "stroke")
        elif d == 2:
            if region is not None:
                if len(ring) > 2:
                    region.append(ring)
                ring = [(nx, ny)]
        elif d == 3:
            add(translate(tool[2], nx, ny), "flash")
        x, y = nx, ny
    return out


def drill(text):
    """[hole's shape] of an Excellon file, mm; a slot (G85) too."""
    size, t, out = {}, None, []
    for line in text.splitlines():
        k = re.fullmatch(r"T(\d+)C([\d.]+)", line)
        if k:
            size[k[1]] = float(k[2]); continue
        k = re.fullmatch(r"T(\d+)", line)
        if k:
            t = size.get(k[1]); continue
        k = re.fullmatch(r"X(-?[\d.]+)Y(-?[\d.]+)(?:G85X(-?[\d.]+)Y(-?[\d.]+))?", line)
        if k:
            a = (float(k[1]), float(k[2]))
            out.append((LineString([a, (float(k[3]), float(k[4]))]) if k[3] else Point(a)).buffer(t / 2, Q))
        else:
            assert re.match(r"M48|M30|;|FMAT|METRIC|%|G90|G05|T0", line), line
    return out


def inked(things):
    """The same layer without its clear shapes: each is taken from what was drawn before it."""
    clear = [(i, t.shape) for i, (dark, t) in enumerate(things) if not dark]
    if not clear:
        return things
    tree, out = STRtree([s for _, s in clear]), []
    for i, (dark, t) in enumerate(things):
        if dark:
            cut = [clear[k][1] for k in tree.query(t.shape, predicate="intersects") if clear[k][0] > i]
            s = t.shape.difference(shapely.union_all(cut)) if cut else t.shape
            if not s.is_empty:
                out.append((True, t._replace(shape=s)))
    return out


def read(path):
    z = zipfile.ZipFile(path)
    t = {n.split("-", 1)[1]: z.read(n).decode() for n in z.namelist() if n.startswith("BenchPower-")}
    d = {n: gerber(t[n + ".gbr"]) for n in LAYERS + ["F_Mask", "B_Mask", "F_Paste", "B_Paste", "F_Silkscreen", "Edge_Cuts"]}
    d["F_Silkscreen"] = inked(d["F_Silkscreen"])                             # KiCad takes the mask's openings out of the ink in clear
    assert all(dark for things in d.values() for dark, _ in things), "something is plotted in clear"
    d = {n: [s for _, s in v] for n, v in d.items()}
    d["PTH"], d["NPTH"] = drill(t["PTH.drl"]), drill(t["NPTH.drl"])
    return d


# ---- the tester ------------------------------------------------------------------------------------------------------
def tiles(shape, most=250):
    """A shape cut into squares of few corners: a pour of 300,000 corners is slow to ask 3,800 times."""
    if shapely.get_num_coordinates(shape) <= most:
        return [shape]
    x0, y0, x1, y1 = shape.bounds
    halves = [(x0, y0, (x0 + x1) / 2, y1), ((x0 + x1) / 2, y0, x1, y1)] if x1 - x0 > y1 - y0 else [(x0, y0, x1, (y0 + y1) / 2), (x0, (y0 + y1) / 2, x1, y1)]
    return [t for h in halves for q in shapely.get_parts(shape.intersection(box(*h))) if q.area > 0 for t in tiles(q, most)]


class Near:
    """Shapes, to be asked for what of them lies round a place."""
    def __init__(self, shapes):
        self.shapes = np.array(shapes, dtype=object); self.tree = STRtree(self.shapes)

    def at(self, shape):
        return shapely.union_all(self.shapes[self.tree.query(shape, predicate="intersects")])


class Joined:
    """The pieces of copper on each layer, joined by the plated holes."""
    def __init__(self, d, less=0.0):
        self.pieces, self.tile, self.owner, self.trees, self.first, at = {}, {}, {}, {}, {}, 0
        for l in LAYERS:
            g = shapely.union_all([t.shape for t in d[l]])
            if less:
                g = g.buffer(-less, Q // 2)
            self.pieces[l] = np.array([p for p in shapely.get_parts(g) if p.area > 1e-6], dtype=object)
            cut = [(t, k) for k, p in enumerate(self.pieces[l]) for t in tiles(p)]
            self.tile[l], self.owner[l] = np.array([t for t, _ in cut], dtype=object), [k for _, k in cut]
            assert abs(sum(t.area for t in self.tile[l]) - sum(p.area for p in self.pieces[l])) < 0.01
            self.trees[l], self.first[l] = STRtree(self.tile[l]), at
            at += len(self.pieces[l])
        self.up = list(range(at + len(d["PTH"])))
        self.at = at
        grown = [h.buffer(0.002, Q) for h in d["PTH"]]
        for l in LAYERS:
            hole, piece = self.trees[l].query(np.array(grown, dtype=object), predicate="intersects")
            for h, p in zip(hole, piece):
                self.join(at + int(h), self.first[l] + self.owner[l][p])

    def find(self, k):
        while self.up[k] != k:
            self.up[k] = self.up[self.up[k]]; k = self.up[k]
        return k

    def join(self, a, b):
        self.up[self.find(a)] = self.find(b)

    def of(self, layer, shape):
        """The groups that a shape touches on a layer."""
        return {self.group(layer, k) for k in self.trees[layer].query(shape, predicate="intersects")}

    def group(self, layer, k):
        """The group of a tile."""
        return self.find(self.first[layer] + self.owner[layer][k])


def circuit():
    import blocks, model
    c = blocks.build(model.Circuit("x"))
    return {(r, str(p)): n for r, i in c.parts.items() for p, n in i.net.items()}, {n for i in c.parts.values() for n in i.net.values() if n}


def where(s):
    p = s.representative_point()
    return "(%.2f, %.2f)" % (p.x, p.y)


def nets(d, want, less=0.0, joined=None):
    """[faults], {group: net}: what an electrical tester with a needle on every pad would say."""
    j = joined or Joined(d, less)
    at, out, seen = collections.defaultdict(lambda: collections.defaultdict(list)), [], set()
    for l in LAYERS:
        for t in d[l]:
            if t.pad and t.pad[1] is not None:
                seen.add(t.pad)
                got = j.of(l, t.shape.buffer(-less) if less else t.shape)
                if not got:
                    if not less:
                        out.append("%s.%s has no copper on %s" % (*t.pad, l))
                    continue
                if t.pad in want and want[t.pad]:
                    for g in got:
                        at[want[t.pad]][g].append("%s.%s" % t.pad)
    named = {}
    for pad in sorted(set(want) - seen):
        if want[pad]:
            out.append("%s.%s, on %s, is not plotted" % (*pad, want[pad]))
    for n in sorted(at):
        groups = sorted(at[n].items(), key=lambda kv: -len(kv[1]))
        if len(groups) > 1:
            out.append("%s is in %d pieces: %s hang apart from the rest" % (n, len(groups), ", ".join(sorted(set(groups[1][1]))[:4])))
        for g, pads in groups:
            if g in named and named[g] != n:
                out.append("%s and %s are joined (at %s)" % (named[g], n, pads[0]))
            named.setdefault(g, n)
    return sorted(set(out)), named, j


def gaps(j, limit):
    out, least = [], (9.0, "")
    for l in LAYERS:
        P = j.tile[l]
        a, b = j.trees[l].query(P, predicate="dwithin", distance=0.13)
        for i, k in zip(a, b):
            if i < k and j.group(l, i) != j.group(l, k):
                s = shapely.distance(P[i], P[k])
                p = shapely.shortest_line(P[i], P[k])
                least = min(least, (s, "%s at %s" % (l, where(p))))
                if s < limit:
                    out.append("%.3f mm on %s at %s" % (s, l, where(p)))
    return out, least


def holes(d, j, named):
    out, least = [], {}
    for kind in ("PTH", "NPTH"):
        for l in LAYERS:
            hits, piece = j.trees[l].query(np.array(d[kind], dtype=object), predicate="dwithin", distance=0.6)
            for h, k in zip(hits, piece):
                if kind == "PTH" and j.find(j.at + int(h)) == j.group(l, k):
                    continue
                s = shapely.distance(d[kind][h], j.tile[l][k])
                b = d[kind][h].bounds; w = min(b[2] - b[0], b[3] - b[1])
                key = "unplated" if kind == "NPTH" else "plated, to 0.3 mm" if w < 0.31 else "plated, larger"
                least[key] = min(least.get(key, (9, "")), (s, "%s at %s" % (l, where(d[kind][h]))))
                if s < HOLE - 0.002:
                    out.append("%s hole %s: %.3f mm to other copper on %s" % (kind, where(d[kind][h]), s, l))
    return out, least


def rings(d):
    out, least = [], (9.0, "")
    for l in ("F_Cu", "B_Cu"):
        flat = Near([t.shape for t in d[l] if t.kind == "flash"])
        for h in d["PTH"]:
            g = flat.at(h)
            s = shapely.distance(h, g.boundary) if g.covers(h) else 0.0
            least = min(least, (s, "%s at %s" % (l, where(h))))
            if s < RING:
                out.append("%s, hole %s: %.3f mm" % (l, where(h), s))
    return out, least


def edge(d, j):
    line = shapely.union_all([t.shape.boundary if t.kind == "region" else t.shape for t in d["Edge_Cuts"]])
    outer = shapely.convex_hull(line)
    outer = outer.buffer(-min(t.shape.bounds[2] - t.shape.bounds[0] for t in d["Edge_Cuts"]) / 2)      # a rectangle with round corners; the middle of the line is the edge
    s = min(shapely.distance(outer.boundary, p) for l in LAYERS for p in j.pieces[l])
    over = [l for l in LAYERS for p in j.pieces[l] if not outer.covers(p)]
    return (["copper %.3f mm from the edge" % s] if s < EDGE else []) + ["copper past the edge on %s" % l for l in sorted(set(over))], s, outer


def mask(d, j, want):
    out, n, least, close, narrow = [], 0, (9.0, ""), (9.0, ""), collections.defaultdict(list)
    leads = STRtree([h for h in d["PTH"] if h.area > math.pi * 0.151 ** 2])      # all parts stand on the top: below, a pad is open where a lead comes through; a heat pad's far side stays covered
    for l, m in (("F_Cu", "F_Mask"), ("B_Cu", "B_Mask")):
        parts = shapely.get_parts(shapely.union_all([t.shape for t in d[m]])); open_ = Near(parts)
        who = Near([t.shape for t in d[m]])
        ref = lambda o: next((d[m][k].pad[0] for k in who.tree.query(o, predicate="intersects") if d[m][k].pad), "?")      # noqa: E731, B023
        by = collections.defaultdict(list)
        for t in d[l]:
            if t.pad and t.pad[1] is not None and t.kind == "flash":
                by[t.pad].append(t.shape)
        for pad, shapes in by.items():
            g = shapely.union_all(shapes)
            if l == "B_Cu" and not len(leads.query(g, predicate="intersects")):
                continue
            n += 1
            c = min(q.intersection(open_.at(q)).area / q.area for q in shapely.get_parts(g))      # a jack's legs have one number: each by itself (BenchRF found that one covered leg of two passed)
            if c < 0.5 and want.get(pad) is not None:
                out.append("%s.%s on %s is open over only %.0f %%" % (*pad, l, 100 * c))
        bares = []
        for o in parts:
            groups = {j.group(l, k) for k in j.trees[l].query(o, predicate="intersects") if j.tile[l][k].intersection(o).area > 1e-4}
            bares.append(groups)
            if len(groups) > 1:
                out.append("one opening bares %d nets at %s on %s, %s" % (len(groups), where(o), l, ref(o)))
        a, b = open_.tree.query(parts, predicate="dwithin", distance=0.2)
        for i, k in zip(a, b):
            if i < k and bares[i] and bares[k] and bares[i] != bares[k]:
                w = shapely.distance(parts[i], parts[k])
                least = min(least, (w, "%s at %s" % (ref(parts[i]), where(shapely.shortest_line(parts[i], parts[k])))))
                if w < WEB - 0.002:
                    narrow[ref(parts[i])].append(w)
        a, b = j.trees[l].query(parts, predicate="dwithin", distance=0.2)
        for i, k in zip(a, b):
            if bares[i] and j.group(l, k) not in bares[i]:
                c = shapely.distance(parts[i], j.tile[l][k])
                close = min(close, (c, "%s at %s" % (ref(parts[i]), where(shapely.shortest_line(parts[i], j.tile[l][k])))))
                if c < BARE - 0.002:
                    out.append("%.3f mm from an opening of %s to another net's copper at %s on %s" % (c, ref(parts[i]), where(shapely.shortest_line(parts[i], j.tile[l][k])), l))
    out = ["%s: %d webs of mask between two nets are narrower than %.2f mm, the least %.3f" % (r, len(w), WEB, min(w)) for r, w in sorted(narrow.items())] + out
    return out, n, least, close


def paste(d, want, placed):
    out, n = [], 0
    done = {}
    for l, p in (("F_Cu", "F_Paste"), ("B_Cu", "B_Paste")):
        flat = [t for t in d[l] if t.pad and t.pad[1] is not None and t.kind == "flash"]
        lands = Near([t.shape.buffer(0.006) for t in flat])
        for t in d[p]:
            n += 1
            off = t.shape.difference(lands.at(t.shape)).area / t.shape.area
            if off > 0.02:
                out.append("%s: paste of %s at %s lies %.0f %% beside its pad" % (p, t.pad[0] if t.pad else "?", where(t.shape), 100 * off))
        done[l] = Near([t.shape for t in d[p]])
    drilled = STRtree(d["PTH"])
    by = collections.defaultdict(list)
    for t in d["F_Cu"]:
        if t.pad and t.pad[1] is not None and t.kind == "flash":
            by[t.pad].append(t.shape)
    for pad, shapes in sorted(by.items()):
        s = shapely.union_all(shapes)
        wide = [k for k in drilled.query(s, predicate="intersects") if d["PTH"][k].area > math.pi * 0.151 ** 2]
        if pad[0] in placed and not wide and s.intersection(done["F_Cu"].at(s)).area < 0.25 * s.area:
            out.append("%s.%s: paste on %.0f %% of it" % (*pad, 100 * s.intersection(done["F_Cu"].at(s)).area / s.area))
    return out, n


def balance(d, outer):
    x0, y0, x1, y1 = outer.bounds
    xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
    quarters = [box(x0, ym, xm, y1), box(xm, ym, x1, y1), box(x0, y0, xm, ym), box(xm, y0, x1, ym)]
    share, out = {}, []
    for l in LAYERS:
        g = shapely.union_all([t.shape for t in d[l]])
        share[l] = [100 * g.intersection(q).area / q.area for q in quarters]
        if max(share[l]) - min(share[l]) > 40:
            out.append("%s: its quarters have %s %%" % (l, " ".join("%.0f" % s for s in share[l])))
    for a, b in zip(LAYERS[:3], LAYERS[::-1]):
        if abs(np.mean(share[a]) - np.mean(share[b])) > 25:
            out.append("%s has %.0f %%, %s %.0f %%" % (a, np.mean(share[a]), b, np.mean(share[b])))
    return out, share


def shell(d, j, named):
    """Under each USB-C socket's steel shell (HRO's drawing: 8.94 mm wide), from its pads' openings to its mouth, no copper but ground unless ink lies over it. BenchRF's question
    (2026-12-26): check_board.py leaves out the socket's own nets, and those are the ones that run there."""
    out, total, refs = [], 0, sorted({t.pad[0] for t in d["F_Cu"] if t.pad and t.pad[0] in ("J100", "J1500", "J1600", "J1700", "J1800")})
    for ref in refs:
        lands = [t for t in d["F_Cu"] if t.pad and t.pad[0] == ref and t.kind == "flash"]
        pins = shapely.union_all([t.shape for t in lands if t.pad[1] not in (None, "SH", "")]); legs = shapely.union_all([t.shape for t in lands if t.pad[1] == "SH"])
        x0, y0, x1, y1 = pins.bounds; mx, my = (x0 + x1) / 2, (y0 + y1) / 2; dx, dy = legs.centroid.x - mx, legs.centroid.y - my      # the mouth is on the legs' side of the pins
        if abs(dy) > abs(dx):
            under = box(mx - 4.47, y1 + 0.17, mx + 4.47, y1 + 7) if dy > 0 else box(mx - 4.47, y0 - 7, mx + 4.47, y0 - 0.17)      # ink stays 0.16 mm from a pad
        else:
            under = box(x1 + 0.17, my - 4.47, x1 + 7, my + 4.47) if dx > 0 else box(x0 - 7, my - 4.47, x0 - 0.17, my + 4.47)
        under = under.difference(shapely.union_all([t.shape for t in lands]).buffer(0.17, Q))
        ink = shapely.union_all([t.shape for t in d["F_Silkscreen"] if t.shape.intersects(under)])
        for k in j.trees["F_Cu"].query(under, predicate="intersects"):
            n, g = named.get(j.group("F_Cu", k)), j.tile["F_Cu"][k].intersection(under)
            if n in ("GND", "PC_GND"):
                continue
            total += g.area
            if g.difference(ink).area > 0.02:
                out.append("%s runs bare under the shell of %s at %s, %.2f mm2" % (n, ref, where(g.difference(ink)), g.difference(ink).area))
    if len(refs) != 5:
        out.append("%d USB-C sockets, not 5" % len(refs))
    return out, "%d sockets; %.1f mm2 of their own copper under the shells, all under ink" % (len(refs), total)


def marks(d):
    """The placing machine's marks as they are plotted. A sister board's had lost their copper on the way to the Gerbers, and others' carried the name of the net drawn before them
    (CostasLink-FMC, BenchRF, 2026-12-26). Looked for in the mask, not in the generator's list."""
    out, at = [], []
    for o in shapely.get_parts(shapely.union_all([t.shape for t in d["F_Mask"] if not t.pad])):
        x0, y0, x1, y1 = o.bounds
        if abs(x1 - x0 - 2) > 0.1 or abs(y1 - y0 - 2) > 0.1:
            continue
        c = o.centroid; at.append((c.x, c.y)); inside = o.buffer(-0.02)
        cu = [t for t in d["F_Cu"] if t.shape.intersects(inside)]
        parts = [] if not cu else [g for g in shapely.get_parts(shapely.union_all([t.shape for t in cu]).intersection(inside)) if g.area > 1e-4]
        if len(parts) != 1 or len(parts[0].interiors) or parts[0].symmetric_difference(Point(c.x, c.y).buffer(0.5, Q)).area > 0.02:
            out.append("the mark at %s is not one whole 1 mm disc: %d pieces, %.2f mm2 of 0.79" % (where(o), len(parts), sum(g.area for g in parts)))
        out += ["the mark at %s has the name of %s" % (where(o), n) for n in sorted({t.net for t in cu if t.net})]
        out += ["%s in the mark at %s" % (l, where(o)) for l in ("F_Paste", "F_Silkscreen") if any(t.shape.intersects(inside) for t in d[l])]
    if len(at) != 7:
        out.append("%d marks, not 7" % len(at))
    return out, "%d marks, each one whole disc without a net" % len(at)


def classes(names, pats=None):
    pats = pats if pats is not None else [p["pattern"] for p in json.load(open(os.path.join(ROOT, "hardware", "BenchPower.kicad_pro")))["net_settings"]["netclass_patterns"]]
    return ["%s binds no net" % p for p in pats if not any(fnmatch.fnmatchcase(n, p) for n in names)], len(pats)


def returns(d, j, named):
    """For each hole of a 480 Mbit/s pair, how far the nearest ground hole is: the way back for the pair's current from one ground plane to the other."""
    at = [(named.get(j.find(j.at + i), ""), h.centroid) for i, h in enumerate(d["PTH"]) if h.area < 0.08]
    gnd = [p for n, p in at if n == "GND"]
    fast = [(n, p) for n, p in at if re.fullmatch(r"(J|HD|H|UP|U)\w*_(DP|DM|UDP|UDM)", n)]
    return sorted((round(min(p.distance(q) for q in gnd), 2), n, "(%.1f, %.1f)" % (p.x, p.y)) for n, p in fast)


def check(d, want, names, cpl, pats=None):
    """{check: ([faults], what was looked at)}"""
    r = {}
    bad, named, j = nets(d, want)
    pads = {t.pad for l in LAYERS for t in d[l] if t.pad and t.pad[1] is not None}
    r["nets"] = bad, "%d pads of %d parts, %d nets, %d plated holes; %d pieces of copper" % (len(pads), len({p[0] for p in pads}), len(names), len(d["PTH"]), sum(map(len, j.pieces.values())))
    loose = [(l, k) for l in LAYERS for k in range(len(j.pieces[l])) if j.find(j.first[l] + k) not in named]
    big = [(l, j.pieces[l][k]) for l, k in loose if j.pieces[l][k].area > 1.0]
    r["nets"] = bad, r["nets"][1] + "; %d pieces belong to no pad of the circuit%s" % (len(loose), ", over 1 mm2: " + ", ".join("%s %s %.1f" % (l, where(p), p.area) for l, p in big[:6]) if big else "")
    bad2 = [b for b in nets(d, want, NECK / 2)[0] if b not in bad]
    r["necks"] = bad2, "every layer %.2f mm smaller all round" % (NECK / 2)
    bad, least = gaps(j, GAP)
    r["gaps"] = bad, "the least %.3f mm, %s" % least
    bad, least = holes(d, j, named)
    r["holes"] = bad, "; ".join("%s: least %.3f mm, %s" % (k, *v) for k, v in sorted(least.items()))
    bad, least = rings(d)
    r["rings"] = bad, "the least %.3f mm, %s" % least
    bad, s, outer = edge(d, j)
    r["edge"] = bad, "the least %.3f mm" % s
    bad, n, least, close = mask(d, j, want)
    r["mask"] = bad, "%d pads; the narrowest web between two nets %.3f mm, %s; the nearest other copper to an opening %.3f mm, %s" % (n, *least, *close)
    placed = {row["Designator"] for row in cpl}
    bad, n = paste(d, want, placed)
    r["paste"] = bad, "%d openings" % n
    have = {p[0] for p in pads}
    r["parts"] = ["%s is placed and has no pad" % x for x in sorted(placed - have)] + ["%s has pads and is not placed" % x for x in sorted(have - placed) if any(p[0] == x for p in want)], "%d placed" % len(placed)
    bad, share = balance(d, outer)
    r["balance"] = bad, "; ".join("%s %.0f %% (%s)" % (l, np.mean(share[l]), " ".join("%.0f" % x for x in share[l])) for l in LAYERS)
    bad, n = classes(names, pats)
    r["classes"] = bad, "%d patterns" % n
    r["shell"] = shell(d, j, named)
    r["marks"] = marks(d)
    return r, returns(d, j, named)


def plant(d, want, cpl):
    """Faults put into the plotted data, all at once: (data, placements, patterns, [(check, what its report must say)])."""
    d = {k: list(v) for k, v in d.items()}
    pad = lambda r, n, l="F_Cu": next(t for t in d[l] if t.pad == (r, n) and t.kind == "flash")      # noqa: E731
    dot = lambda x, y, w: Thing(Point(x, y).buffer(w / 2, Q), "", None, "flash")                      # noqa: E731
    out = []
    d["F_Cu"] = [t for t in d["F_Cu"] if not (t.net == "SWAP1" and t.kind == "stroke")]
    out.append(("nets", "SWAP1 is in"))                                                              # a net's tracks forgotten
    a, b = pad("R1307", "1"), pad("R1307", "2")
    d["F_Cu"].append(Thing(LineString([a.shape.centroid, b.shape.centroid]).buffer(0.05), "", None, "stroke"))
    out.append(("nets", "%s and %s are joined" % tuple(sorted((want[a.pad], want[b.pad])))))         # a whisker of copper under a resistor
    gone = pad("C315", "1"); d["F_Cu"].remove(gone)
    out.append(("nets", "C315.1, on"))                                                               # a pad forgotten
    d["F_Cu"] = [t if not (t.net == "SWAP2" and t.kind == "stroke") else t._replace(shape=t.shape.buffer(-0.04)) for t in d["F_Cu"]]
    out.append(("necks", "SWAP2 is in"))                                                             # tracks 0.08 mm thinner
    a, b = pad("R1407", "1").shape, pad("R1407", "2").shape
    ax, ay, bx, by = a.centroid.x, a.centroid.y, b.centroid.x, b.centroid.y
    u = ((bx - ax) / math.hypot(bx - ax, by - ay), (by - ay) / math.hypot(bx - ax, by - ay))
    far = max((x - ax) * u[0] + (y - ay) * u[1] for x, y in a.exterior.coords) + 0.05 + 0.05
    d["F_Cu"].append(dot(ax + u[0] * far, ay + u[1] * far, 0.1)); out.append(("gaps", "0.050 mm on F_Cu"))      # a spatter of copper
    d["NPTH"].append(Point(100.0, 75.0).buffer(0.5, Q)); out.append(("holes", "NPTH hole (100.0"))   # a hole through the planes
    k = next(i for i, h in enumerate(d["PTH"]) if h.area < 0.04)
    c = d["PTH"][k].centroid
    d["PTH"][k] = translate(d["PTH"][k], 0.05, 0); out.append(("rings", "hole (%.2f, %.2f)" % (c.x + 0.05, c.y)))      # a hole drilled 0.05 mm beside its pad
    d["B_Cu"].append(dot(0.2, 75.0, 0.2)); out.append(("edge", "from the edge"))
    m = pad("J200", "2", "B_Cu").shape
    d["B_Mask"] = [t for t in d["B_Mask"] if not t.shape.contains(m.centroid)]; out.append(("mask", "J200.2 on B_Cu is open over only"))      # a plug's pin covered below
    m = max((t.shape for t in d["B_Cu"] if t.pad == ("J1100", "SH") and t.kind == "flash"), key=lambda s: s.centroid.x)
    d["B_Mask"] = [t for t in d["B_Mask"] if not t.shape.contains(m.centroid)]; out.append(("mask", "J1100.SH on B_Cu is open over only"))      # one leg of two
    m = pad("C413", "1").shape
    d["F_Mask"] = [t for t in d["F_Mask"] if not t.shape.contains(m.centroid)]; out.append(("mask", "C413.1 on F_Cu is open over only"))
    d["F_Mask"] = [t if not (t.pad and t.pad[0] == "U1202") else t._replace(shape=t.shape.buffer(0.04)) for t in d["F_Mask"]]
    out += [("mask", "U1202: "), ("mask", "from an opening of U1202")]                               # openings 0.04 mm wider, as they were until 2026-12-26
    m = pad("R1507", "1").shape
    d["F_Mask"].append(Thing(m.union(pad("R1507", "2").shape).convex_hull, "", ("R1507", None), "flash")); out.append(("mask", "one opening bares 2 nets"))
    k = next(i for i, t in enumerate(d["F_Paste"]) if t.pad and t.pad[0] == "R1607")
    d["F_Paste"][k] = d["F_Paste"][k]._replace(shape=translate(d["F_Paste"][k].shape, 0.3, 0.3)); out += [("paste", "F_Paste: paste of R1607"), ("paste", "R1607.")]
    under = Point(97.25, 6.0)                                                                         # the plotted y goes up
    d["F_Silkscreen"] = [t for t in d["F_Silkscreen"] if not (t.kind == "region" and t.shape.contains(under))]; out.append(("shell", "VBUS5 runs bare under the shell of J1500"))      # one socket's ink forgotten
    lost, named = Point(5.5, 139.0), Point(189.5, 144.5)
    d["F_Cu"] = [t if not t.shape.intersects(named) or t.kind != "stroke" else t._replace(net="OUT1") for t in d["F_Cu"] if t.kind != "stroke" or not t.shape.buffer(0.01).contains(lost)]
    out += [("marks", "0 pieces, 0.00 mm2 of 0.79"), ("marks", "has the name of OUT1")]              # one without copper, one under a net's name
    out.append(("parts", "%s has pads and is not placed" % cpl[7]["Designator"]))
    d["In4_Cu"] = [t for t in d["In4_Cu"] if t.kind != "region"]; out.append(("balance", "In1_Cu has"))
    return d, cpl[:7] + cpl[8:], ["*_DP", "NOBODY_*"], out + [("classes", "NOBODY_*")]


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("-")]
    path = a[0] if a else os.path.join(RELEASE, "BenchPower_revA_gerbers.zip")
    d = read(path)
    want, names = circuit()
    cpl = list(csv.DictReader(io.StringIO(open(os.path.join(RELEASE, "BenchPower_revA_cpl_jlcpcb_upload.csv"), encoding="utf-8-sig").read())))
    if "--planted" in sys.argv:
        d, cpl, pats, expect = plant(d, want, cpl)
        r, _ = check(d, want, names, cpl, pats)
        lost = [(k, text) for k, text in expect if not any(text in b for b in r[k][0])]
        print("%d faults planted, %d found" % (len(expect), len(expect) - len(lost)))
        for k, text in lost:
            print("NOT FOUND by %s: %s; it said %s" % (k, text, r[k][0][:6]))
        return 1 if lost else 0
    r, ret = check(d, want, names, cpl)
    for k, (bad, n) in r.items():
        print("%-8s %s  [%s]" % (k, "ok" if not bad else "%d FAULTS" % len(bad), n))
        for b in bad[:12] + (["... and %d more" % (len(bad) - 12)] if len(bad) > 12 else []):
            print("         " + b)
    print("returns  the farthest ground hole from a hole of a fast pair: " + ", ".join("%.2f mm %s %s" % x for x in ret[-5:]) + "  [%d holes]" % len(ret))
    return 1 if any(b for b, _ in r.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
