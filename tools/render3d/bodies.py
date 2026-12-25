"""The parts KiCad has no 3D model of, built to their data sheets' drawings, for the README's pictures. Runs in FreeCAD:

    RENDER_OUT=build/render3d/bodies freecadcmd tools/render3d/bodies.py

One STL a material: <body>.<material>.stl. A body's frame is its footprint's: x right, y UP, z off the board, pin 1 where the footprint has it, millimetres.
Sizes with a comment are the drawing's; the rest (how deep a cavity is, how a wall is rounded) is taken off the drawing by eye.
"""
import math, os
import FreeCAD, Mesh, MeshPart, Part
V = FreeCAD.Vector
OUT = os.environ["RENDER_OUT"]


def box(x0, y0, z0, x1, y1, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def rod(axis, at, a0, a1, r):
    """A cylinder of radius r along axis from a0 to a1; `at` is its place in the other two, in order."""
    p, d = {"x": (V(a0, at[0], at[1]), V(1, 0, 0)), "y": (V(at[0], a0, at[1]), V(0, 1, 0)), "z": (V(at[0], at[1], a0), V(0, 0, 1))}[axis]
    return Part.makeCylinder(r, a1 - a0, p, d)


def prism(axis, pts, a0, a1):
    """A polygon in the plane across `axis`, drawn out from a0 to a1."""
    put = {"x": lambda a, p: V(a, p[0], p[1]), "y": lambda a, p: V(p[0], a, p[1]), "z": lambda a, p: V(p[0], p[1], a)}[axis]
    f = Part.Face(Part.makePolygon([put(a0, p) for p in pts + pts[:1]]))
    return f.extrude(put(a1, (0, 0)) - put(a0, (0, 0)))


def edges(shape, axis, where):
    """The straight edges along `axis` whose middle passes `where`."""
    k = "xyz".index(axis); r = []
    for e in shape.Edges:
        if len(e.Vertexes) == 2 and isinstance(e.Curve, (Part.Line, Part.LineSegment)):
            d = e.Vertexes[1].Point - e.Vertexes[0].Point
            if abs(d[k]) > 0.999 * d.Length and where(e.CenterOfMass):
                r.append(e)
    return r


def pin(x, y, w, d, z0, z1, tip=0.6):
    """A straight pin through the board, its end chamfered."""
    s = box(x - w / 2, y - d / 2, z0 + tip, x + w / 2, y + d / 2, z1)
    a, b = box(x - w / 2, y - d / 2, z0 + tip, x + w / 2, y + d / 2, z0 + tip + 0.01).Faces, 0.45
    lo = Part.Face(Part.makePolygon([V(x + i * w * b / 2, y + j * d * b / 2, z0) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))]))
    hi = Part.Face(Part.makePolygon([V(x + i * w / 2, y + j * d / 2, z0 + tip) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))]))
    return s.fuse(Part.makeLoft([lo.OuterWire, hi.OuterWire], True))


def xt60():
    """Amass XT60PW-M, 2025 drawing: 15.5 wide, 18.2 deep, 8.4 high; the pins 7.2 apart, 4.15 from the side and 1.8 from the back; pegs 6.0 before them, 13.5 apart."""
    b = box(-4.15, -1.8, 0, 11.35, 16.4, 8.4)
    b = b.makeFillet(3.9, edges(b, "z", lambda c: c.y < 0))
    b = b.makeFillet(0.5, edges(b, "y", lambda c: True))
    # the mouth, its two corners at the minus side cut off, so that a plug goes in one way
    b = b.cut(prism("y", [(-3.25, 3.0), (-3.25, 5.4), (-1.1, 7.5), (10.45, 7.5), (10.45, 0.9), (-1.1, 0.9)], 6.9, 17))
    b = b.cut(box(-5, 5.9, -1, -3.75, 7.1, 9)).cut(box(10.95, 5.9, -1, 12, 7.1, 9))                      # the notches in both sides
    g = box(-0.9, 2.2, 8.1, 8.1, 4.4, 9); b = b.cut(g.makeFillet(0.9, edges(g, "z", lambda c: True)))        # the grip on the top
    for x in (-1.6, 7.6):
        b = b.cut(box(x, 4.9, 8.15, x + 1.2, 5.7, 9))
    m = Part.makeCompound([])
    for x in (0, 7.2):
        p = rod("y", (x, 4.2), 5, 15.2, 1.75); p = p.makeFillet(0.6, [e for e in p.Edges if e.CenterOfMass.y > 15 and not isinstance(e.Curve, Part.Line)])
        p = p.cut(box(x - 0.2, 9, 0, x + 0.2, 16, 9)).cut(box(x - 3, 9, 4.0, x + 3, 16, 4.4))              # split crosswise
        m.add(p); m.add(rod("z", (x, 0), -3.0, 0.5, 1.4))
    for x in (-3.15, 10.35):
        m.add(box(x - 0.35, 5.1, -3.5, x + 0.35, 6.9, 0.3))
    return dict(yellow=b, gold=m)


def terminal():
    """Kefa KF2EDGR-5.08-2P: 5.08 a pole, 12.2 deep, 8.4 high, the pins 1.0 square, 1.3 from the back and 4.1 long. Its ends are open."""
    x0, x1, y0, y1 = -2.54, 7.62, -10.9, 1.3
    b = box(x0, y0, 0, x1, y1, 7.7).fuse(prism("x", [(y0, 7.0), (y0, 8.0), (y0 + 0.4, 8.4), (y0 + 2.7, 8.4), (y0 + 2.7, 7.0)], x0, x1))
    b = b.cut(box(x0 - 1, y0 - 1, 1.6, x1 + 1, -1.5, 5.6))
    for x in (0, 5.08):
        b = b.cut(rod("y", (x, 4.0), y0 - 1, -1.5, 2.75).common(box(x - 3, y0 - 1, 1.6, x + 3, 0, 9)))
        b = b.cut(prism("y", [(x - 1.1, 8.5), (x - 0.8, 7.75), (x + 0.8, 7.75), (x + 1.1, 8.5)], y0 - 1, y0 + 2.8))
        b = b.cut(box(x - 0.9, y0 - 1, -0.1, x + 0.9, y0 + 1.6, 1.7))
        b = b.fuse(rod("y", (x, 3.7), -3.0, -1.4, 1.3))
    m = Part.makeCompound([])
    for x in (0, 5.08):
        p = box(x - 0.5, -9.0, 3.2, x + 0.5, -1.5, 4.2)
        m.add(p.makeChamfer(0.3, [e for e in p.Edges if e.CenterOfMass.y < -8.9])); m.add(pin(x, 0, 1.0, 1.0, -4.1, 0.2))
    return dict(green=b.removeSplitter(), tin=m)


def jack():
    """XKB DC-005-5A-2.0: 14.0 long, 9.0 wide, 11.0 high, the axis 6.5 up; the front plate 3.4 thick; a hole of 6.2, a pin of 2.0."""
    f = box(-10.65, -4.5, 0, -7.25, 4.5, 11.0); f = f.makeFillet(0.35, f.Edges)
    b = f.fuse(box(-7.4, -4.35, 0, 2.9, 4.35, 6.5)).fuse(rod("x", (0, 6.5), -7.4, 2.9, 4.35))
    b = b.cut(rod("x", (0, 6.5), -11, -1.7, 3.1))
    c = Part.makeCone(3.55, 3.1, 0.45, V(-10.66, 0, 6.5), V(1, 0, 0)); b = b.cut(c)
    b = b.cut(box(-6.6, -5, 5.9, 1.2, -4.0, 7.1))
    p = rod("x", (0, 6.5), -9.6, -1.0, 1.0); p = p.makeFillet(0.45, [e for e in p.Edges if e.CenterOfMass.x < -9.5 and not isinstance(e.Curve, Part.Line)])
    m = Part.makeCompound([p, box(2.9, -2.6, 1.2, 3.25, 2.6, 9.3), rod("x", (0, 6.5), 3.2, 3.6, 1.3),
                           pin(3.05, 0, 0.35, 2.5, -3.6, 1.4), pin(-2.95, 0, 0.35, 2.5, -3.6, 0.1), pin(-0.05, -4.65, 2.5, 0.35, -3.6, 4.6),
                           rod("x", (-4.15, 6.5), -6.4, 1.0, 0.45)])
    return dict(black=b.removeSplitter(), tin=m)


def led():
    """Worldsemi WS2812B-2020: 2.2 x 2.0, 0.84 high, its board 0.28 thick; the body clear over three dice and a chip."""
    m = Part.makeCompound([box(i * 0.75 - 0.35, j * 0.55 - 0.35, 0.0, i * 0.75 + 0.35, j * 0.55 + 0.35, 0.285) for i in (-1, 1) for j in (-1, 1)])
    return dict(white=box(-1.1, -1.0, 0.01, 1.1, 1.0, 0.28), lens=box(-0.8, -1.0, 0.28, 0.8, 1.0, 0.84), tin=m,
                chip=Part.makeCompound([box(-0.45, 0.1, 0.841, 0.25, 0.5, 0.846)] + [box(x - 0.09, -0.5, 0.841, x + 0.09, -0.3, 0.846) for x in (-0.35, 0, 0.35)]))


def quad(n, pitch, w, h=0.9, lead=0.2):
    """A quad flat body, n contacts a side."""
    m = [box(-0.5 * w - 0.01, -(n - 1) * pitch / 2 + k * pitch - lead / 2, 0.0, 0.5 * w + 0.01, -(n - 1) * pitch / 2 + k * pitch + lead / 2, 0.2) for k in range(n)]
    m += [box(-(n - 1) * pitch / 2 + k * pitch - lead / 2, -0.5 * w - 0.01, 0.0, -(n - 1) * pitch / 2 + k * pitch + lead / 2, 0.5 * w + 0.01, 0.2) for k in range(n)]
    d = chip(w, w, h, 0.35); d["tin"] = Part.makeCompound(m); return d


def chip(w, l, h, r=0.18, mat="chip"):
    """A flat body and its dot by pin 1, the upper left corner."""
    b = box(-w / 2, -l / 2, 0.02, w / 2, l / 2, h); b = b.makeFillet(0.04, edges(b, "x", lambda c: c.z > h - 0.01) + edges(b, "y", lambda c: c.z > h - 0.01))
    return {mat: b, "mark": rod("z", (-w / 2 + 0.25 + r, l / 2 - 0.25 - r), h, h + 0.006, r)}


def fuse():
    """A 2410 fuse: 6.1 x 2.6, 2.6 high; a ceramic tube between two caps."""
    caps = [box(-3.05, -1.35, 0, -1.7, 1.35, 2.65), box(1.7, -1.35, 0, 3.05, 1.35, 2.65)]
    return dict(ceramic=box(-1.8, -1.25, 0.1, 1.8, 1.25, 2.55), tin=Part.makeCompound([c.makeFillet(0.25, c.Edges) for c in caps]))


def coil():
    b = box(-1.0, -0.8, 0.02, 1.0, 0.8, 1.0)
    return dict(ferrite=b.makeFillet(0.08, b.Edges), mark=box(-0.75, -0.5, 1.0, -0.6, 0.5, 1.004))


BODIES = {"XT60PW-M": xt60, "KF2EDGR-2": terminal, "DC-005": jack, "WS2812B-2020": led, "QFN-60_7x7": lambda: quad(15, 0.4, 7.0), "Fuse_2410": fuse, "AOTA-2016": coil,
          "RPM0026A": lambda: chip(4.0, 3.5, 1.0), "RPA0010A": lambda: chip(3.0, 3.0, 1.0), "RPW0010A": lambda: chip(2.0, 2.0, 0.8, 0.12), "WSON-12": lambda: chip(3.0, 3.0, 0.8),
          "YFP0012": lambda: chip(1.6, 1.2, 0.5, 0.08, "silicon")}

os.makedirs(OUT, exist_ok=True)
for name, make in BODIES.items():
    for mat, shape in make().items():
        MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.02, AngularDeflection=0.2, Relative=False).write(os.path.join(OUT, "%s.%s.stl" % (name, mat)))
    print("BODY", name, flush=True)
