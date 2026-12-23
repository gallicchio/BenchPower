#!/usr/bin/env python3
"""Make the board from the netlist, the floorplan, the planned copper and the kept routes.

    python3 gen/board.py              hardware/BenchPower.kicad_pcb, whole
    python3 gen/board.py --planned    build/route/planned.kicad_pcb: placed, planes, pours and planned copper, no routes
    python3 gen/board.py --router SIDE STAGE...     build/route/in.kicad_pcb: the same with the routes of those stages, all
                                      locked, no fills on the signal layers, and keep-outs that hold the router to one
                                      side of the isolation barrier (pc or bench): what tools/route.py hands the router

Runs inside KiCad's own Python (it relaunches itself there through tools/kienv.py). Board coordinates are millimetres
from the board's top left corner, x right, y down; ORIGIN puts that corner on KiCad's page. After GPiBridge's gen/board.py.
"""
import json, math, os, sys, zlib
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(HERE, "place"), os.path.join(ROOT, "tools")]

if "--inside" not in sys.argv:
    import subprocess, kienv
    r = subprocess.run(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], cwd=ROOT, text=True, capture_output=True, env=dict(os.environ, PYTHONHASHSEED="0"))
    sys.stdout.write("\n".join(x for x in r.stdout.splitlines() if "Font '" not in x) + ("\n" if r.stdout else ""))
    sys.stderr.write("\n".join(x for x in r.stderr.splitlines() if "Font '" not in x))
    sys.exit(r.returncode)

import pcbnew                                                                                              # noqa: E402
import board_info as BI, copper, floorplan as FP, kienv, project, stack                                   # noqa: E402
from sexp import parse, kids, kid, val                                                                     # noqa: E402
ORIGIN = (50.0, 30.0)
mm = lambda v: pcbnew.FromMM(float(v))                                                                     # noqa: E731


def P(x, y):
    return pcbnew.VECTOR2I(mm(ORIGIN[0] + x), mm(ORIGIN[1] + y))


def B(v):
    return pcbnew.ToMM(v.x) - ORIGIN[0], pcbnew.ToMM(v.y) - ORIGIN[1]


def seed(what):
    """KiCad's identifiers from a seed named for what comes next, so that a rebuild of an unchanged part writes the same lines."""
    pcbnew.KIID.SeedGenerator(zlib.crc32(("benchpower:" + what).encode()) or 1)


def read_netlist(path):
    doc = parse(open(path, encoding="utf-8").read())[0]
    comps = {}
    for c in kids(kid(doc, "components"), "comp"):
        fl = kid(c, "fields")
        comps[val(kid(c, "ref"))] = dict(value=val(kid(c, "value")), footprint=val(kid(c, "footprint")),
                                         fields={val(kid(f, "name")): val(f, 2) for f in (kids(fl, "field") if fl else []) if len(f) > 2},
                                         path=(val(kid(kid(c, "sheetpath"), "tstamps")) or "/") + (val(kid(c, "tstamps")) or ""))
    nets = {val(kid(n, "name")): [(val(kid(x, "ref")), val(kid(x, "pin"))) for x in kids(n, "node")] for n in kids(kid(doc, "nets"), "net")}
    return comps, nets


def setup(board):
    board.SetCopperLayerCount(len(stack.COPPER))
    ds = board.GetDesignSettings()
    ds.SetBoardThickness(mm(1.6))
    ds.m_MinClearance = mm(0.1); ds.m_HoleClearance = mm(0.2); ds.m_HoleToHoleMin = mm(0.25); ds.m_CopperEdgeClearance = mm(0.3)
    ds.m_TrackMinWidth = mm(0.12); ds.m_ViasMinSize = mm(0.35); ds.m_MinThroughDrill = mm(0.2)
    ds.SetAuxOrigin(P(0, FP.H)); ds.SetGridOrigin(P(0, FP.H))


def outline(board):
    w, h, r = FP.W, FP.H, FP.RADIUS
    def add(shape):
        s = pcbnew.PCB_SHAPE(board); s.SetShape(shape); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1)); return s
    for a, b in [((r, 0), (w - r, 0)), ((w, r), (w, h - r)), ((w - r, h), (r, h)), ((0, h - r), (0, r))]:
        s = add(pcbnew.SHAPE_T_SEGMENT); s.SetStart(P(*a)); s.SetEnd(P(*b)); board.Add(s)
    for cx, cy, a0 in ((r, r, 180), (w - r, r, 270), (w - r, h - r, 0), (r, h - r, 90)):
        s = add(pcbnew.SHAPE_T_ARC); s.SetCenter(P(cx, cy)); a = math.radians(a0)
        s.SetStart(P(cx + r * math.cos(a), cy + r * math.sin(a))); s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T), True); board.Add(s)


def load(fpid):
    lib, name = fpid.split(":", 1)
    folder = os.path.join(BI.HW, "lib", lib + ".pretty") if lib == BI.NAME else os.path.join(kienv.share(), "footprints", lib + ".pretty")
    fp = pcbnew.FootprintLoad(folder, name)
    if fp is None:
        raise SystemExit("footprint %s not found" % fpid)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


def place(board, comps, nets, where):
    info = {}
    for name in nets:
        info[name] = pcbnew.NETINFO_ITEM(board, name); board.Add(info[name])
    pin = {(r, p): n for n, nodes in nets.items() for r, p in nodes}
    fps = {}
    for ref, c in sorted(comps.items()):
        seed(ref)
        fp = load(c["footprint"])
        fp.SetReference(ref); fp.SetValue(c["value"]); fp.SetPath(pcbnew.KIID_PATH(c["path"]))
        for k, v in c["fields"].items():
            if k in ("LCSC", "MPN"):
                fp.SetField(k, v); f = fp.GetField(k); f.SetVisible(False); f.SetLayer(pcbnew.F_Fab)
        board.Add(fp)
        x, y, rot = where[ref]
        fp.SetOrientationDegrees(rot); fp.SetPosition(P(x, y))
        for pad in fp.Pads():
            n = pin.get((ref, pad.GetNumber()))
            if n:
                pad.SetNet(info[n])
        fps[ref] = fp
    for k, (x, y) in enumerate(FP.HOLES):
        seed("hole%d" % k)
        fp = load("MountingHole:MountingHole_3.2mm_M3")
        fp.SetReference("H%d" % (k + 1)); fp.Reference().SetLayer(pcbnew.F_Fab); fp.SetValue("M3"); fp.SetPosition(P(x, y)); fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_BOARD_ONLY)
        board.Add(fp)
    return fps, info


class Copper:
    """What gen/copper.py draws with: tracks, vias and zones in board millimetres."""
    def __init__(self, board, info):
        self.b, self.info, self.n, self.lock = board, info, {"track": 0, "via": 0, "zone": 0}, False
        self.layer = {n: board.GetLayerID(n) for n in stack.COPPER}
        self.laid = {}                                                         # 2 mm cells of the tracks laid, for whoever places a via after them

    def track(self, net, layer, a, b, w):
        if math.hypot(a[0] - b[0], a[1] - b[1]) < 1e-4:
            return
        for i in range(int(min(a[0], b[0]) // 2) - 1, int(max(a[0], b[0]) // 2) + 2):
            for j in range(int(min(a[1], b[1]) // 2) - 1, int(max(a[1], b[1]) // 2) + 2):
                self.laid.setdefault((i, j), []).append((net, a, b, w))
        t = pcbnew.PCB_TRACK(self.b); t.SetLayer(self.layer[layer]); t.SetStart(P(*a)); t.SetEnd(P(*b)); t.SetWidth(mm(w)); t.SetNet(self.info[net]); t.SetLocked(self.lock); self.b.Add(t); self.n["track"] += 1

    def via(self, net, x, y, size=stack.VIA):
        v = pcbnew.PCB_VIA(self.b); v.SetPosition(P(x, y)); v.SetWidth(mm(size[0])); v.SetDrill(mm(size[1])); v.SetNet(self.info[net]); v.SetLocked(self.lock); self.b.Add(v); self.n["via"] += 1

    def zone(self, net, layers, pts, prio, clearance=0.2, width=0.2, connect="solid", name="", islands=False):
        z = pcbnew.ZONE(self.b)
        ls = pcbnew.LSET()
        for n in layers:
            ls.AddLayer(self.layer[n])
        z.SetLayerSet(ls); z.SetNet(self.info[net]); z.SetAssignedPriority(prio); z.SetLocalClearance(mm(clearance)); z.SetMinThickness(mm(width)); z.SetZoneName(name)
        z.SetPadConnection({"solid": pcbnew.ZONE_CONNECTION_FULL, "tht": pcbnew.ZONE_CONNECTION_THT_THERMAL}[connect])
        z.SetThermalReliefGap(mm(0.3)); z.SetThermalReliefSpokeWidth(mm(1.0))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_NEVER if islands else pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        whole = pcbnew.SHAPE_POLY_SET()
        for poly in (pts if isinstance(pts[0], list) else [pts]):                         # several polygons: their union
            ch = pcbnew.SHAPE_LINE_CHAIN()
            for x, y in poly:
                ch.Append(P(x, y))
            ch.SetClosed(True)
            one = pcbnew.SHAPE_POLY_SET(); one.AddOutline(ch); whole.BooleanAdd(one)
        z.Outline().Append(whole); self.b.Add(z); self.n["zone"] += 1
        return z


    def bare(self, layers, pts, name):
        """No pour here, on these layers; tracks, vias and pads as they like."""
        z = pcbnew.ZONE(self.b); z.SetIsRuleArea(True); z.SetZoneName(name)
        z.SetDoNotAllowTracks(False); z.SetDoNotAllowVias(False); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False); z.SetDoNotAllowZoneFills(True)
        ls = pcbnew.LSET()
        for n in layers:
            ls.AddLayer(self.layer[n])
        z.SetLayerSet(ls)
        ch = pcbnew.SHAPE_LINE_CHAIN()
        for q in pts:
            ch.Append(P(*q))
        ch.SetClosed(True); z.Outline().AddOutline(ch); self.b.Add(z)


def keepout(board, name, x0, y0, x1, y1, layer=None):
    """No tracks; no vias either, unless it is for one layer."""
    z = pcbnew.ZONE(board); z.SetIsRuleArea(True); z.SetZoneName(name)
    z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(layer is None); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False); z.SetDoNotAllowZoneFills(False)
    ls = pcbnew.LSET()
    if layer:
        ls.AddLayer(board.GetLayerID(layer))
    z.SetLayerSet(ls if layer else pcbnew.LSET.AllCuMask(len(stack.COPPER)))
    ch = pcbnew.SHAPE_LINE_CHAIN()
    for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        ch.Append(P(*p))
    ch.SetClosed(True); z.Outline().AddOutline(ch); board.Add(z)


def pads_of(fps):
    """Every pad: (reference, number, net, x, y, width, height on the board, drill, through-hole)."""
    out = []
    for ref, fp in fps.items():
        for p in fp.Pads():
            if not p.IsOnCopperLayer():                                       # a paste window, not copper
                continue
            b = p.GetBoundingBox(); x, y = B(b.GetCenter())
            out.append((ref, p.GetNumber(), p.GetNetname(), x, y, pcbnew.ToMM(b.GetWidth()), pcbnew.ToMM(b.GetHeight()), pcbnew.ToMM(p.GetDrillSize().x), p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)))
    return out


def main():
    planned, router = "--planned" in sys.argv, sys.argv[sys.argv.index("--router") + 1:] if "--router" in sys.argv else None
    comps, nets = read_netlist(BI.NETLIST)
    import solve, tiles
    where = FP.positions(tiles.tiles(solve.circuit()), FP.answers())
    lost = sorted(set(comps) ^ set(where))
    if lost:
        raise SystemExit("in the netlist or the floorplan but not both: " + " ".join(lost))
    board = pcbnew.CreateEmptyBoard()
    setup(board); seed("outline"); outline(board)
    fps, info = place(board, comps, nets, where)
    seed("copper")
    cu = Copper(board, info)
    cu.lock = router is not None
    copper.planned(cu, pads_of(fps), where, fills=router is None)
    if not planned:
        copper.routes(cu, router[1:] if router else None)
    if router:
        for k, (layer, r) in enumerate(copper.guards()):
            keepout(board, "pour %d" % k, *r, layer=layer)
        (x0, y0), (x1, y1) = copper.PC_AREA[0], copper.PC_AREA[2]
        if router[0] == "pc":
            for k, r in enumerate(((0, 0, FP.W, y0), (0, y1, FP.W, FP.H), (x1, y0, FP.W, y1))):
                keepout(board, "bench side %d" % k, *r)
        else:
            keepout(board, "PC side", copper.PC_HOLE[0][0], copper.PC_HOLE[0][1], copper.PC_HOLE[2][0], copper.PC_HOLE[2][1])
    if not router:
        import silk
        seed("silkscreen")
        s, shown = silk.draw(board, P, B, fps, where, BI.DATE)
        print("   silkscreen: %d labels, %d of %d references beside their parts" % (s.n, shown, len(fps)) + "".join("\n   SILK: " + p for p in s.problems))
    board.BuildConnectivity()
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    path = os.path.join(ROOT, "build", "route", "in.kicad_pcb" if router else "planned.kicad_pcb") if planned or router else BI.PCB
    os.makedirs(os.path.dirname(path), exist_ok=True)
    board.Save(path)
    project.write(path, barrier=router is None)
    print("board: %d parts, %d tracks, %d vias, %d zones -> %s" % (len(fps), cu.n["track"], cu.n["via"], cu.n["zone"], os.path.relpath(path, ROOT)))
    return 1 if not router and s.problems else 0


if __name__ == "__main__":
    sys.exit(main())
