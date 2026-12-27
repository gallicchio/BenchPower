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
import board_info as BI, copper, floorplan as FP, kienv, models3d, project, stack                                   # noqa: E402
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
    ds.m_NetSettings.GetDefaultNetclass().SetClearance(mm(project.CLASSES[0][2]))          # or the pours are filled with KiCad's 0.2, and otherwise when someone fills them again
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
    if name in models3d.MODEL:                                                 # a plain body where KiCad has none
        m = pcbnew.FP_3DMODEL(); m.m_Filename = models3d.MODEL[name]
        fp.Models().clear(); fp.Models().push_back(m)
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
        for pad in fp.Pads():
            pad.SetLocalClearance(mm(0.5))                                     # the 12 V plane stood 0.2 mm from the hole's wall, which is all that JLCPCB asks, and a steel screw goes in
        board.Add(fp)
    return fps, info


def fiducials(board, cu):
    """Dots without a net and without a part; the pour stays out of the opening."""
    for k, (x, y) in enumerate(FP.FIDUCIALS):
        for layer, d in ((pcbnew.F_Cu, 1.0), (pcbnew.F_Mask, 2.0)):
            s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_CIRCLE); s.SetLayer(layer); s.SetCenter(P(x, y)); s.SetEnd(P(x + d / 2, y)); s.SetFilled(True); s.SetWidth(0); board.Add(s)
        cu.bare(["F.Cu"], [(x + 1.3 * math.cos(a * math.pi / 12), y + 1.3 * math.sin(a * math.pi / 12)) for a in range(24)], "fiducial %d" % (k + 1), empty=True)


class Copper:
    """What gen/copper.py draws with: tracks, vias and zones in board millimetres."""
    def __init__(self, board, info):
        self.b, self.info, self.n, self.lock = board, info, {"track": 0, "via": 0, "zone": 0}, False
        self.layer = {n: board.GetLayerID(n) for n in stack.COPPER}
        self.marked = None                                                     # a list: what is laid is kept in it too
        self.given = []                                                        # every track and via with the net it was laid for
        self.laid = {}                                                         # 2 mm cells of the tracks laid, for whoever places a via after them

    def track(self, net, layer, a, b, w):
        if math.hypot(a[0] - b[0], a[1] - b[1]) < 1e-4:
            return
        for i in range(int(min(a[0], b[0]) // 2) - 1, int(max(a[0], b[0]) // 2) + 2):
            for j in range(int(min(a[1], b[1]) // 2) - 1, int(max(a[1], b[1]) // 2) + 2):
                self.laid.setdefault((i, j), []).append((net, a, b, w))
        t = pcbnew.PCB_TRACK(self.b); t.SetLayer(self.layer[layer]); t.SetStart(P(*a)); t.SetEnd(P(*b)); t.SetWidth(mm(w)); t.SetNet(self.info[net]); t.SetLocked(self.lock); self.b.Add(t); self.n["track"] += 1; self.given.append((t, net))
        if self.marked is not None:
            self.marked.append(t)

    def via(self, net, x, y, size=stack.VIA):
        v = pcbnew.PCB_VIA(self.b); v.SetPosition(P(x, y)); v.SetWidth(mm(size[0])); v.SetDrill(mm(size[1])); v.SetNet(self.info[net]); v.SetLocked(self.lock); self.b.Add(v); self.n["via"] += 1; self.given.append((v, net))
        if self.marked is not None:
            self.marked.append(v)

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


    def bare(self, layers, pts, name, empty=False):
        """No pour here, on these layers; tracks, vias and pads as they like, unless the place is to be empty."""
        z = pcbnew.ZONE(self.b); z.SetIsRuleArea(True); z.SetZoneName(name)
        z.SetDoNotAllowTracks(empty); z.SetDoNotAllowVias(empty); z.SetDoNotAllowPads(empty); z.SetDoNotAllowFootprints(False); z.SetDoNotAllowZoneFills(True)
        ls = pcbnew.LSET()
        for n in layers:
            ls.AddLayer(self.layer[n])
        z.SetLayerSet(ls)
        ch = pcbnew.SHAPE_LINE_CHAIN()
        for q in pts:
            ch.Append(P(*q))
        ch.SetClosed(True); z.Outline().AddOutline(ch); self.b.Add(z)


def keepout(board, name, x0, y0, x1, y1, layer=None, vias=True):
    """No tracks, on one layer or all; no vias either, unless told otherwise."""
    z = pcbnew.ZONE(board); z.SetIsRuleArea(True); z.SetZoneName(name)
    z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(vias); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False); z.SetDoNotAllowZoneFills(False)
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


def renamed(cu):
    """KiCad gives copper that touches another net's that net's name, and its DRC then finds nothing: a 5 V via became a data line's that way, and the pours, filled
    afterwards, kept their distance from it. No short, then, but a via that is missing where it was meant to be. So whatever has another net than it was laid for is an error."""
    return sorted({"%s's copper at (%.2f, %.2f) touches %s's" % (net, *B(t.GetPosition()), t.GetNetname()) for t, net in cu.given if t.GetNetname() != net})


def planted_short():
    """A track of one net over another's via, on a board of its own: renamed() must find it."""
    b = pcbnew.BOARD(); b.SetCopperLayerCount(len(stack.COPPER))
    info = {}
    for n in ("A", "B"):
        info[n] = pcbnew.NETINFO_ITEM(b, n); b.Add(info[n])
    for i, n in enumerate(stack.COPPER):
        b.SetLayerName(b.GetEnabledLayers().CuStack()[i], n)
    cu = Copper(b, info)
    cu.via("B", 10, 10); cu.track("A", "In2.Cu", (5, 10.1), (15, 10.1), 0.15); cu.track("A", "In2.Cu", (15, 10.1), (15, 15), 0.15); cu.track("B", "F.Cu", (5, 20), (15, 20), 0.15)
    b.BuildConnectivity()
    return renamed(cu)


def join_islands(board, v):
    """The router's tracks leave pieces of the ground pours that no via or plated pad joins to the planes: a via in each, where one fits.
    Returns how many got one, and those that found no room."""
    near = lambda q, p, d: q.Collide(p, int(d * 1e6))                                                            # noqa: E731
    done, crowded = 0, []
    for net in ("GND", "PC_GND"):
        joins = [(t.GetPosition(), 0.0) for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == net]
        vias = [p for p, _ in joins]
        joins += [(p.GetPosition(), pcbnew.ToMM(min(p.GetSizeX(), p.GetSizeY())) / 2 + 0.05) for f in board.GetFootprints() for p in f.Pads()
                  if p.GetNetname() == net and (p.GetDrillSize().x or any(p.HitTest(q) for q in vias if abs(q.x - p.GetPosition().x) < 2e6 and abs(q.y - p.GetPosition().y) < 2e6))]
        fills = {l: [z.GetFilledPolysList(l) for z in board.Zones() if not z.GetIsRuleArea() and z.GetNetname() == net and z.IsOnLayer(l)] for l in (pcbnew.F_Cu, pcbnew.B_Cu)}
        others = [z.GetFilledPolysList(l) for l in (pcbnew.F_Cu, pcbnew.B_Cu) for z in board.Zones() if not z.GetIsRuleArea() and z.GetNetname() != net and z.IsOnLayer(l)]
        for l, polys in fills.items():
            for ps in polys:
                for i in range(ps.OutlineCount()):
                    q = pcbnew.SHAPE_POLY_SET(ps.Outline(i)); b = q.BBox()
                    if any(b.GetX() - 2e6 < p.x < b.GetRight() + 2e6 and b.GetY() - 2e6 < p.y < b.GetBottom() + 2e6 and near(q, p, d) for p, d in joins):
                        continue
                    (x0, y0), (x1, y1) = B(b.GetPosition()), B(b.GetEnd())
                    n, m = int((x1 - x0) / 0.1), int((y1 - y0) / 0.1)
                    spots = sorted(((abs(i - n / 2) + abs(j - m / 2), x0 + 0.1 * i, y0 + 0.1 * j) for i in range(n + 1) for j in range(m + 1)))
                    for size in (stack.VIA, stack.VIA_FINE):
                        got = next((1 for _, x, y in spots if q.Contains(P(x, y)) and not any(near(o, P(x, y), size[0] / 2 + 0.2) for o in others) and v.put(net, x, y, size)), 0)
                        if got:
                            break
                    done += got
                    if not got:
                        crowded.append("%s (%.1f, %.1f)" % (board.GetLayerName(l), (x0 + x1) / 2, (y0 + y1) / 2))
    return done, crowded


def stitch(board, v, least=6.0):
    """A ground via wherever the ground of both outsides is farther than this from one: an empty corner's pour hung on nothing for 23 mm, a quarter wave at 1.6 GHz (estimate),
    on a bench with receivers. Only where both outsides are ground all round the via, so it cuts no other net's pour."""
    fills = [[z.GetFilledPolysList(l) for z in board.Zones() if not z.GetIsRuleArea() and z.GetNetname() == "GND" and z.IsOnLayer(l)] for l in (pcbnew.F_Cu, pcbnew.B_Cu)]
    near = {}
    def hold(x, y):
        near.setdefault((int(x // least), int(y // least)), []).append((x, y))
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND":
            hold(*B(t.GetPosition()))
    for f in board.GetFootprints():
        for p in f.Pads():
            if p.GetNetname() == "GND" and p.GetDrillSize().x:
                hold(*B(p.GetPosition()))
    n, r = 0, [(1.0 * math.cos(k * math.pi / 4), 1.0 * math.sin(k * math.pi / 4)) for k in range(8)] + [(0, 0)]
    for j in range(int(FP.H)):
        for i in range(int(FP.W)):
            x, y = 0.75 + i, 0.75 + j
            if x > FP.W - 1.5 or y > FP.H - 1.5 or x < 1.5 or y < 1.5 or any(math.hypot(x - a, y - b) < 5 for a, b in FP.HOLES):
                continue
            c = (int(x // least), int(y // least))
            if any(math.hypot(x - a, y - b) < least for u in (-1, 0, 1) for w in (-1, 0, 1) for a, b in near.get((c[0] + u, c[1] + w), ())):
                continue
            if all(any(ps.Contains(P(x + dx, y + dy)) for ps in side) for dx, dy in r for side in fills) and v.put("GND", x, y, stack.VIA):
                hold(x, y); n += 1
    return n


def stackup_text():
    """The stack-up as KiCad stores it in (setup ...): without it the Gerber job file gives the factory KiCad's default dielectrics, 0.274 mm each
    (found on BenchRF by a design review, 2026-12-23)."""
    rows = ['(layer "F.SilkS" (type "Top Silk Screen"))', '(layer "F.Paste" (type "Top Solder Paste"))', '(layer "F.Mask" (type "Top Solder Mask") (thickness %g))' % stack.MASK]
    for name, kind, t in stack.LAYERS:
        rows.append('(layer "%s" (type "copper") (thickness %g))' % (name, t) if kind == "copper" else
                    '(layer "%s" (type "%s") (thickness %g) (material "FR4") (epsilon_r %g) (loss_tangent 0.02))' % (name, kind, t, stack.ER[kind]))
    rows += ['(layer "B.Mask" (type "Bottom Solder Mask") (thickness %g))' % stack.MASK, '(layer "B.Paste" (type "Bottom Solder Paste"))',
             '(layer "B.SilkS" (type "Bottom Silk Screen"))', '(copper_finish "%s")' % stack.FINISH, '(dielectric_constraints yes)']
    return "\t\t(stackup\n" + "".join("\t\t\t%s\n" % r for r in rows) + "\t\t)\n"


def write_stackup(path):
    """Into the saved file: pcbnew's Python has no way to set it."""
    t, at = open(path, encoding="utf-8").read(), "\n\t(setup\n"
    assert t.count(at) == 1 and "(stackup" not in t
    open(path, "w", encoding="utf-8").write(t.replace(at, at + stackup_text()))


def main():
    planned, router = "--planned" in sys.argv, sys.argv[sys.argv.index("--router") + 1:] if "--router" in sys.argv else None
    import draw                                                                 # a schematic that differs from the model makes no board, and nothing for the router
    c = draw.blocks.build(draw.model.Circuit(BI.NAME)); draw.prepare(c)
    differ = draw.compare(c, draw.kicad_nets(BI.NETLIST))
    if differ:
        raise SystemExit("KiCad's netlist is not the model's (gen/draw.py lists it all): " + "; ".join(differ[:4]))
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
    dots = [("fiducial", "", "fiducial", x, y, 2.4, 2.4, 0, False) for x, y in FP.FIDUCIALS]      # to whoever places a via, a pad of no net
    v = copper.planned(cu, pads_of(fps) + dots, where, fills=router is None)
    fiducials(board, cu)
    if not planned:
        copper.routes(cu, router[1:] if router else None)
    if router:
        for n in range(1, 5):                                                  # what senses a supply's current is a net of its own to the router, or it starts a track there
            own = pcbnew.NETINFO_ITEM(board, "SUP%d_SENSE" % n); board.Add(own)
            pins = [board.FindFootprintByReference(r).FindPadByNumber(q) for r, q in (("U3%d01" % n, "8"), ("U3%d01" % n, "9"), ("U3%d00" % n, "13"))]
            for t in [t for t in copper.SENSED if t.GetNetname() == "SUP%d" % n] + pins:
                t.SetNet(own)
        for k, (layer, r, vias) in enumerate(copper.guards()):
            keepout(board, "pour %d" % k, *r, layer=layer, vias=vias)
        json.dump(copper.guards(), open(os.path.join(ROOT, "build", "route", "guards.json"), "w"))                 # for tools/route.py mend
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
    if not router and not planned:
        v.at += [(t.GetNetname(), *B(t.GetPosition()), pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)), pcbnew.ToMM(t.GetDrillValue())) for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
        n, crowded = join_islands(board, v)
        print("   pieces of ground pour joined by a via of their own: %d; no room in %d" % (n, len(crowded)) + "".join("\n      " + c for c in crowded))
        print("   ground vias where the outer ground was farther than 6 mm from one: %d" % stitch(board, v))
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    if not planted_short():                                                    # either net may win, so one line or two
        raise SystemExit("the check for shorts does not find a planted one")
    if renamed(cu) and not router:
        raise SystemExit("SHORTS:\n   " + "\n   ".join(renamed(cu)))
    path = os.path.join(ROOT, "build", "route", "in.kicad_pcb" if router else "planned.kicad_pcb") if planned or router else BI.PCB
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tb = board.GetTitleBlock()
    tb.SetTitle(BI.NAME); tb.SetRevision(BI.REV); tb.SetDate(BI.DATE)
    board.Save(path)
    write_stackup(path)
    project.write(path, barrier=router is None)
    print("board: %d parts, %d tracks, %d vias, %d zones -> %s" % (len(fps), cu.n["track"], cu.n["via"], cu.n["zone"], os.path.relpath(path, ROOT)))
    return 1 if not router and s.problems else 0


if __name__ == "__main__":
    sys.exit(main())
