#!/usr/bin/env python3
"""One window of the board as laid, in three dimensions, for openEMS: all copper of all six layers, every plated hole, and a port at each end of the nets named.

    w = Window(board, "J5", (x0, y0, x1, y1), ports={1: ("U1503", "A2"), 2: ("U1503", "A3"), 3: ("J1500", "A6"), 4: ("J1500", "A7")}, caps={"D1503": 0.3e-12})
    w.run({1: 1, 2: -1}, "odd_a")        # what each port is driven with; the others only listen, behind their 50 ohm

**The box is metal on all six sides.** Nothing here radiates on purpose, the lines end in ports inside the window, and a metal wall never makes the solver unstable.
The walls stand where only planes and pours reach them. **A port** is 50 ohm from a pad straight down to the plane under it, where the chip's or the plug's current
returns. **Dielectrics** have JLCPCB's constants (gen/stack.py) and a loss of 0.02 at 1 GHz; the copper's own loss is left out here and put in by chain.py.
A capacitor (a clamp diode) stands at its pad on the line, straight down to the plane.

Coordinates are the board's: mm, x right, y down. z up, 0 at the top of the laminate.
"""
import hashlib, json, math, os, shutil, sys, time
import numpy as np
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("gen", "tools", "sim/em_lib")]
import stack                                                                                               # noqa: E402
RAW = os.path.join(ROOT, "build", "field", "raw")
CODE = "1"                                                                                                 # in every hash: raise it when the model changes
ER_MASK, TAND, F_TAND = 3.8, 0.02, 1e9
MASK_ON, MASK_BESIDE = 0.015, 0.03
BODY = 0.2                                                                                                 # mm from the copper to a ceramic capacitor's lowest plates, where fast current runs (estimate)
ORDER = stack.COPPER


def heights():
    """layer -> (bottom, top) of its copper; inner layers are sheets in their middle. And the dielectrics: (bottom, top, epsilon)."""
    z, cu, di = stack.LAYERS[0][2], {}, []
    for name, kind, t in stack.LAYERS:
        if kind == "copper":
            cu[name] = (z - t, z) if name in ("F.Cu", "B.Cu") else (z - t / 2, z - t / 2)
        else:
            di.append([z - t, z, stack.ER[kind]])
        z -= t
    for a, b in zip(di, di[1:]):                                                                           # an inner sheet has no thickness: the dielectrics meet in it
        m = (a[0] + b[1]) / 2
        a[0] = b[1] = m
    return cu, di


CU, DI = heights()


def polys(g):
    return [] if g.is_empty else [g] if g.geom_type == "Polygon" else [q for h in g.geoms for q in polys(h)] if hasattr(g, "geoms") else []


def simple(g):
    """A shape as polygons without holes: each hole is cut open by a line through its middle."""
    out, todo = [], polys(g)
    while todo:
        q = todo.pop()
        if not q.interiors:
            out.append(q); continue
        c = q.interiors[0].centroid
        a, b, d, e = q.bounds
        for h in ((box(a - 1, b - 1, c.x, e + 1), box(c.x, b - 1, d + 1, e + 1)) if d - a > e - b else (box(a - 1, b - 1, d + 1, c.y), box(a - 1, c.y, d + 1, e + 1))):
            todo += polys(q.intersection(h))
    return out


class Window:
    def __init__(self, B, name, rect, ports, caps=None, fine=0.06, coarse=0.30, floor=None, air=2.5, extra=(), trim=0.0):
        """floor: the layer below which nothing is modelled (its whole face is metal): only where that plane is whole under the lines. extra: nets that are
        meshed finely too. trim: how far from the walls, which are metal, all copper but ground ends."""
        self.trim = trim
        self.B, self.name, self.rect, self.ports, self.caps = B, name, tuple(rect), ports, caps or {}
        self.fine, self.coarse, self.floor, self.air = fine, coarse, floor, air
        self.W = B.window(*rect)
        self.pads = {}
        for p in self.W.pads:
            k = (p["ref"], p["num"])
            if p["num"] and (k not in self.pads or p["shape"].area > self.pads[k]["shape"].area):
                self.pads[k] = p
        self.nets = {self.pads[s[:2]]["net"] for s in ports.values()} | set(extra)
        self.layers = [l for l in ORDER if floor is None or ORDER.index(l) <= ORDER.index(floor)]
        if floor:
            for v in self.W.vias:
                assert v["net"] not in self.nets, "a line of %s goes through the floor" % name

    # ---- the copper
    def shapes(self):
        """[(layer, polygon without holes, net)] inside the window; what touches on one net is one shape."""
        r, got = box(*self.rect), {}
        for l in self.layers:
            if l == self.floor:
                continue
            for net, g in self.W.copper[l].items():
                got[l, net] = g.intersection(r.buffer(-self.trim, join_style=2) if self.trim and net != "GND" else r)
        return [(l, q, net) for (l, net), g in sorted(got.items()) for q in simple(g.simplify(0.004)) if q.area > 1e-4]

    def barrels(self):
        x0, y0, x1, y1 = self.rect
        return sorted({(round(d["x"], 4), round(d["y"], 4), d["d"] / 2, d["net"]) for d in self.W.drills if d["plated"] and x0 + 0.1 < d["x"] < x1 - 0.1 and y0 + 0.1 < d["y"] < y1 - 0.1})

    def under(self, pad):
        """(x, y, layer): where in a pad a port or a clamp stands, and the plane under it: the point nearest the pad's middle over the nearest plane that is whole there.
        A pad with its own hole in it has none under its middle."""
        cx, cy = pad["xy"]
        a, b, c, d = pad["shape"].bounds
        spots = sorted(((x, y) for x in np.arange(a + 0.1, c - 0.099, 0.05) for y in np.arange(b + 0.1, d - 0.099, 0.05)), key=lambda q: math.dist(q, (cx, cy))) or [(cx, cy)]
        spots = [(cx, cy)] + spots
        if len(pad["layers"]) > 1:                                      # a pin through the board has no plane under it: the last point of its track that has one; the pin hangs on behind
            for t in self.B.items["tracks"]:
                if t[1] == pad["net"] and t[0] == "F.Cu":
                    n = max(1, int(math.dist(t[2:4], t[4:6]) / 0.05))
                    spots += [(t[2] + (t[4] - t[2]) * k / n, t[3] + (t[5] - t[3]) * k / n) for k in range(n + 1)]
            spots = sorted((s for s in spots if math.dist(s, (cx, cy)) > 0.9), key=lambda q: math.dist(q, (cx, cy)))
        near = self.W.copper["F.Cu"].get(pad["net"])
        if len(pad["layers"]) == 1 and near is not None:                # last of all, a pad among its own vias: the same copper beside it
            more = [(cx + i * 0.05, cy + j * 0.05) for i in range(-20, 21) for j in range(-20, 21)]
            spots += sorted((s for s in more if near.contains(box(s[0] - 0.08, s[1] - 0.08, s[0] + 0.08, s[1] + 0.08))), key=lambda q: math.dist(q, (cx, cy)))
        for l in ORDER[1:]:
            planes = None if l == self.floor else unary_union([g for n, g in self.W.copper[l].items() if n not in self.nets or n == "GND"])
            for x, y in spots:
                if planes is None or planes.contains(box(x - 0.1, y - 0.1, x + 0.1, y + 0.1)):
                    return x, y, l
            if l == self.floor:
                break
        raise ValueError("%s: no plane under %s.%s" % (self.name, pad["ref"], pad["num"]))

    # ---- the mesh
    def wanted(self):
        """Where each axis is to be fine, and the lines that copper edges ask for."""
        f, (X, Y), (LX, LY) = self.fine, ([], []), ([], [])
        x0, y0, x1, y1 = self.rect
        r = box(*self.rect)
        e = [k * v for k in (-1, 1) for v in (f / 6, -5 * f / 6)]
        for l, net, xa, ya, xb, yb, w in self.B.items["tracks"]:
            if net not in self.nets or l not in self.layers or not LineString([(xa, ya), (xb, yb)]).intersects(r):
                continue
            h = w / 2 + 0.12
            if abs(xa - xb) < 1e-6:
                X.append((xa - h, xa + h)); LX += [(xa - w / 2 + f / 6), (xa - w / 2 - 5 * f / 6), (xa + w / 2 - f / 6), (xa + w / 2 + 5 * f / 6)] if math.dist((xa, ya), (xb, yb)) > 1 else []
            elif abs(ya - yb) < 1e-6:
                Y.append((ya - h, ya + h)); LY += [(ya - w / 2 + f / 6), (ya - w / 2 - 5 * f / 6), (ya + w / 2 - f / 6), (ya + w / 2 + 5 * f / 6)] if math.dist((xa, ya), (xb, yb)) > 1 else []
            else:
                X.append((min(xa, xb) - h, max(xa, xb) + h)); Y.append((min(ya, yb) - h, max(ya, yb) + h))
        for p in self.W.pads:
            if p["net"] in self.nets:
                a, b, c, d = p["shape"].bounds
                X.append((a - 0.1, c + 0.1)); Y.append((b - 0.1, d + 0.1))
        for v in self.W.vias:
            if v["net"] in self.nets:
                X.append((v["x"] - 0.4, v["x"] + 0.4)); Y.append((v["y"] - 0.4, v["y"] + 0.4))
        return X, Y, LX, LY

    @staticmethod
    def grade(lo, hi, fine_at, lines, fine, coarse, slope=0.25):
        """Mesh lines from lo to hi: `fine` inside the intervals, growing by `slope` a millimetre away from them, through the lines asked for (none nearer than 0.6 fine)."""
        iv = []
        for a, b in sorted(fine_at):
            if iv and a <= iv[-1][1] + 0.1:
                iv[-1][1] = max(iv[-1][1], b)
            else:
                iv.append([a, b])
        h = lambda x: min([coarse] + [fine + slope * max(a - x, x - b, 0) for a, b in iv])                 # noqa: E731
        keep = [lo]
        for x in sorted(lines):
            if lo + 0.6 * fine < x < hi - 0.6 * fine and x - keep[-1] > 0.6 * fine:
                keep.append(x)
        keep.append(hi)
        out = [lo]
        for a, b in zip(keep, keep[1:]):
            pts, x = [a], a
            while x < b - 1e-9:
                s = h(x); s = min(s, h(min(x + s, b))) if s > fine else s
                x += s; pts.append(x)
            pts = np.array(pts)
            if len(pts) > 2 and pts[-1] - b > (pts[-1] - pts[-2]) / 2:                                     # spread what is over (or missing) over the interval
                pts = pts[:-1]
            pts = a + (pts - a) * (b - a) / (pts[-1] - a)
            out += list(pts[1:])
        return np.array(out)

    def mesh(self):
        X, Y, LX, LY = self.wanted()
        x0, y0, x1, y1 = self.rect
        xs, ys = self.grade(x0, x1, X, LX, self.fine, self.coarse), self.grade(y0, y1, Y, LY, self.fine, self.coarse)
        z = [CU["F.Cu"][1] + self.air]
        top = CU["F.Cu"][1]
        s = 0.045
        while z[-1] - top > 0.25:                                                                          # the air: coarser upwards
            z.append(z[-1] - max(s, min(0.3, 0.3 * (z[-1] - top))))
        z += [top + 0.12, top + 0.05, top, 0.0]
        for a, b, _ in DI:
            if self.floor and a < CU[self.floor][0] - 1e-6:
                break
            n = 4 if b - a < 0.3 else 5
            z += list(np.linspace(b, a, n + 1)[1:])
        if not self.floor:
            b = CU["B.Cu"][0]
            z += [b, b - 0.05, b - 0.12]
            while b - z[-1] < self.air:
                z.append(z[-1] - max(s, min(0.3, 0.3 * (b - z[-1]))))
        zs = np.unique(np.round(z, 5))
        return xs, ys, zs

    def meets(self):
        """[(layer, net, net, x, y)]: where copper of two nets shares a node of the mesh, so that the solver takes them for one. A solve with one of these is worthless
        if it lies on a net that matters."""
        import shapely
        xs, ys, _ = self.mesh()
        mx, my = (xs[1:] + xs[:-1]) / 2, (ys[1:] + ys[:-1]) / 2
        ax, ay = np.meshgrid(mx, ys, indexing="ij"), np.meshgrid(xs, my, indexing="ij")
        by, out = {}, []
        for l, q, net in self.shapes():
            by.setdefault(l, {}).setdefault(net, []).append(q)
        for x, y, r, net in self.barrels():
            for l in self.layers:
                if l != self.floor:
                    by.setdefault(l, {}).setdefault(net, []).append(Point(x, y).buffer(max(r, 0.6 * self.fine)))
        for l, nets in by.items():
            owner = np.full((len(xs), len(ys)), -1)
            names = sorted(nets)
            for i, net in enumerate(names):
                g = unary_union(nets[net]); shapely.prepare(g)
                a, b = shapely.contains_xy(g, *ax), shapely.contains_xy(g, *ay)
                at = np.zeros(owner.shape, bool)
                at[:-1] |= a; at[1:] |= a; at[:, :-1] |= b; at[:, 1:] |= b
                for j in np.unique(owner[at & (owner >= 0)]):
                    p = np.argwhere(at & (owner == j))[0]
                    out.append((l, names[j], net, round(float(xs[p[0]]), 2), round(float(ys[p[1]]), 2)))
                owner[at] = i
        return out

    def key(self, drive):
        x0, y0 = self.rect[:2]
        q = lambda v: round(v, 3)                                                                          # noqa: E731
        s = sorted((l, net in self.nets, tuple((q(x - x0), q(y - y0)) for x, y in g.exterior.coords)) for l, g, net in self.shapes())
        w = [CODE, [q(v - o) for v, o in zip(self.rect[2:], self.rect[:2])], self.floor, self.fine, self.coarse, self.air, s, [(q(x - x0), q(y - y0), r) for x, y, r, _ in self.barrels()],
             sorted((n, q(self.pads[p[:2]]["xy"][0] - x0), q(self.pads[p[:2]]["xy"][1] - y0)) + p[2:] for n, p in self.ports.items()), sorted(self.caps.values()), sorted(drive.items()), DI]
        return hashlib.sha1(json.dumps(w).encode()).hexdigest()[:10]

    def file(self, drive, label):
        return os.path.join(RAW, "%s_%s_%s.npz" % (self.name, label, self.key(drive)))

    # ---- the solve
    def build(self, CSX, FDTD, drive):
        x0, y0, x1, y1 = self.rect
        xs, ys, zs = self.mesh()
        g = CSX.GetGrid(); g.SetDeltaUnit(1e-3)
        for a, v in (("x", xs), ("y", ys), ("z", zs)):
            g.SetLines(a, v)
        loss = lambda er: 2 * math.pi * F_TAND * 8.854e-12 * er * TAND                                     # noqa: E731
        for k, (a, b, er) in enumerate(DI):
            if self.floor and a < CU[self.floor][0] - 1e-6:
                break
            CSX.AddMaterial("d%d" % k, epsilon=er, kappa=loss(er)).AddBox([x0, y0, a], [x1, y1, b], priority=1)
        mask = CSX.AddMaterial("mask", epsilon=ER_MASK, kappa=loss(ER_MASK))
        mask.AddBox([x0, y0, 0], [x1, y1, CU["F.Cu"][1]], priority=2)                                      # it fills the gaps beside the copper; what lies on top is thinner than a cell
        if not self.floor:
            mask.AddBox([x0, y0, CU["B.Cu"][0]], [x1, y1, CU["B.Cu"][1]], priority=2)
        pec = CSX.AddMetal("PEC")
        for l, q, net in self.shapes():
            a, b = CU[l]
            pts = np.array(q.exterior.coords)[:-1].T
            if a == b:
                pec.AddPolygon([list(pts[0]), list(pts[1])], norm_dir="z", elevation=a, priority=10)
            else:
                pec.AddLinPoly([list(pts[0]), list(pts[1])], norm_dir="z", elevation=a, length=b - a, priority=10)
        bottom = zs[0] if self.floor else CU["B.Cu"][0]
        for x, y, r, net in self.barrels():
            pec.AddCylinder([x, y, bottom], [x, y, CU["F.Cu"][1]], radius=max(r, 0.6 * self.fine), priority=12)
        near = lambda v, a: float(v[np.argmin(np.abs(v - a))])                                             # noqa: E731
        spot = lambda x, y: ([near(xs, x - 0.08), near(ys, y - 0.08)], [near(xs, x + 0.08), near(ys, y + 0.08)])                       # noqa: E731
        got = {}
        for n, s in sorted(self.ports.items()):
            p = self.pads[s[:2]]
            assert "F.Cu" in p["layers"], "a port of %s is on the back" % self.name
            if len(s) == 3:                                             # (part, pad, other pad): a capacitor as it stands there: its ends on the pads, a plate BODY above the
                a, b = p["shape"].bounds, self.pads[s[0], s[2]]["shape"].bounds         # copper, and the port across a gap in the middle of the plate. Pour passes under it
                k = 0 if abs(a[0] - b[0]) > abs(a[1] - b[1]) else 1
                up = a[k] < b[k]
                e = (a[k + 2], b[k]) if up else (a[k], b[k + 2])                         # the pads' inner edges
                mid, half, g, t = p["xy"][1 - k], min(a[3 - k] - a[1 - k], b[3 - k] - b[1 - k]) / 2 - 0.05, (xs, ys), 1 if up else -1
                w0, w1, h = near(g[1 - k], mid - half), near(g[1 - k], mid + half), near(zs, CU["F.Cu"][1] + BODY)
                c0, c1 = near(g[k], sum(e) / 2 - t * 0.09), near(g[k], sum(e) / 2 + t * 0.09)
                pt = lambda along, across, z: [along, across, z] if k == 0 else [across, along, z]                                          # noqa: E731
                for out, edge, gap in ((-t, e[0], c0), (t, e[1], c1)):
                    pec.AddBox(pt(near(g[k], edge + out * 0.25), w0, CU["F.Cu"][1]), pt(near(g[k], edge), w1, h), priority=20)                # an end, on its pad
                    pec.AddBox(pt(near(g[k], edge + out * 0.25), w0, h), pt(gap, w1, h), priority=20)                                         # the plate
                got[n] = FDTD.AddLumpedPort(n, 50.0, pt(c0, w0, h), pt(c1, w1, h), "xy"[k], excite=drive.get(n, 0), priority=50)
                # openEMS measures the current through the port's own cross-section, which here has no height: a probe all around it
                around = CSX.AddProbe("around_%d" % n, 1, weight=t, norm_dir=k)
                around.AddBox(pt((c0 + c1) / 2, w0 - 0.08, h - 0.06), pt((c0 + c1) / 2, w1 + 0.08, h + 0.06))
                got[n].I_filenames = ["around_%d" % n]
                continue
            x, y, l = self.under(p)
            a, b = spot(x, y)
            z = CU[l][1]
            got[n] = FDTD.AddLumpedPort(n, 50.0, a + [near(zs, z)], b + [0.0], "z", excite=drive.get(n, 0), priority=50)
        for k, (ref, c) in enumerate(sorted(self.caps.items())):
            p = next(self.pads[ref, m] for m in ("1", "2") if (ref, m) in self.pads and self.pads[ref, m]["net"] in self.nets)
            x, y, l = self.under(p)
            a, b = spot(x, y)
            CSX.AddLumpedElement("C_" + ref, ny=2, caps=True, C=c).AddBox(a + [near(zs, CU[l][1])], b + [0.0], priority=49)
        d = [np.diff(v) for v in (xs, ys, zs)]
        return got, dict(cells=len(xs) * len(ys) * len(zs), grid=[len(xs), len(ys), len(zs)], least=[round(float(v.min()), 4) for v in d], ratio=[round(float(max((v[1:] / v[:-1]).max(), (v[:-1] / v[1:]).max())), 2) for v in d])

    def run(self, drive, label, threads=10, f_max=4e9, end=1e-5, ns=3.0, dry=False):
        """ns: how long it is followed. The energy alone does not say when to stop: copper that nothing holds (a rail that ends at the walls does, a lone pad does not) keeps
        a little charge for ever. The tail at the driven port is written into the result."""
        from CSXCAD import ContinuousStructure
        from openEMS import openEMS
        os.makedirs(RAW, exist_ok=True)
        sim = os.path.join(os.path.dirname(RAW), "tmp", "%s_%s_%d" % (self.name, label, os.getpid()))
        shutil.rmtree(sim, ignore_errors=True); os.makedirs(sim)
        d = [float(np.diff(v).min()) * 1e-3 for v in self.mesh()]
        FDTD = openEMS(NrTS=int(ns * 1e-9 / (0.95 / (2.998e8 * math.sqrt(sum(1 / v ** 2 for v in d))))), EndCriteria=end)
        FDTD.SetGaussExcite(0, f_max)
        FDTD.SetBoundaryCond(["PEC"] * 6)
        CSX = ContinuousStructure(); FDTD.SetCSX(CSX)
        ports, info = self.build(CSX, FDTD, drive)
        if dry:
            shutil.rmtree(sim, ignore_errors=True)
            return info
        t = time.time()
        FDTD.Run(sim, cleanup=True, numThreads=threads, verbose=0)
        f = np.arange(0, f_max * 0.75 + 1, 1e7)
        out = dict(f=f)
        for n, p in ports.items():
            p.CalcPort(sim, f, ref_impedance=50)
            out["inc%d" % n], out["ref%d" % n] = p.uf_inc, p.uf_ref
        n = next(iter(drive))
        out["t"], out["u"] = np.asarray(ports[n].u_data.ui_time[0]), np.asarray(ports[n].ut_tot)
        info.update(seconds=round(time.time() - t), name=self.name, label=label, drive={str(k): v for k, v in drive.items()}, ports={str(k): v for k, v in self.ports.items()}, rect=self.rect,
                    ns=round(float(out["t"][-1]) * 1e9, 2), tail_db=round(float(20 * np.log10(np.abs(out["u"][out["t"] > 0.93 * out["t"][-1]]).max() / np.abs(out["u"]).max() + 1e-12)), 1))
        out["info"] = json.dumps(info)
        np.savez_compressed(self.file(drive, label), **out)
        shutil.rmtree(sim, ignore_errors=True)
        return info
