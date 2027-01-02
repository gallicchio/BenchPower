#!/usr/bin/env python3
"""JLCPCB's "Confirm Production file" against what was uploaded, before anybody confirms it.

    python3 tools/production_file.py BenchPower_revA_gerbers_Y33.zip      numpy, shapely and matplotlib; about a minute; draws build/production/panel.png
    python3 tools/production_file.py --planted                            a made-up production file without a fault, and one with a fault for every check

The zip holds ok/ (their artwork, one file a layer, RS-274X in inches: tl l2 l3 l4 l5 bl copper, ts bs mask, to bo ink, drl holes, sk the holes to be
filled, ko the outline and the rails, vcut, qrt qrb the places of QR codes) and YG/ or yg/ (the upload, echoed, and 4te.json, the order's record in GBK, which
BenchPower's own zip of 2027-01-01 does not have).

    echo        every file of the echoed upload is ours, byte for byte
    record      layers, thickness, copper, finish, colour, fill, the stack-up's sum, the filled holes in their remark; the remark is printed to be read
    rails       no V-cut, rail or tab where a connector stands out over the edge (ASSEMBLY_NOTES.txt in the zip says which and how far); the panel is drawn
    F_Cu ...    each layer: what of ours is missing and what is new, past the allowance for etching
    holes       every hole of ours is there, at its place and size, and no other; every one of 0.20 and 0.25 mm is among the filled, the 63 under chips named
    tester      their copper, joined by their holes, against the circuit: no net open, no two joined
    pads        every pad and ring by its own size: which grew or shrank otherwise than its layer
    opening     no pad that stood free in its opening is partly under the mask now: JLCPCB may turn the balls' pads into mask-defined ones
    close       past the usual growth by 0.005 mm, without rubbing out thin rings: whatever no pad or ring explains (printed, not judged)
    least       the least gap between two nets on each layer, and from a mask opening to another net's copper, as it will be after etching

Exit 1 if anything is to be asked. Places are in the Gerbers' frame: millimetres from the board's bottom-left corner, y up. The artwork is larger than the
finished copper on purpose: etching takes it back. Made from BenchRF's tool of the same name, which was tried on that board's real file (2027-01-01, 18:45);
for other files: ai-pcb-design, guide/manufacturing/order-form-and-release.md.
"""
import collections, hashlib, io, json, math, multiprocessing, os, re, subprocess, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if "--bodies" in sys.argv:                                                   # in KiCad's python: [reference, x0, y0, x1, y1] of every connector's courtyard, Gerber frame
    import pcbnew
    mm, rows = pcbnew.ToMM, []
    for f in pcbnew.LoadBoard(sys.argv[-1]).GetFootprints():
        if re.match(r"J\d+$", f.GetReference()):
            b = f.GetCourtyard(pcbnew.F_CrtYd).BBox(); rows.append([f.GetReference(), mm(b.GetLeft()) - 50, 180 - mm(b.GetBottom()), mm(b.GetRight()) - 50, 180 - mm(b.GetTop())])
    print("BODIES" + json.dumps(rows)); sys.exit()
import plotted                                                               # finds a python with numpy and shapely by itself
from plotted import LAYERS, Joined, Near, Q, ROOT, Thing, where
import numpy as np, shapely
from shapely.affinity import translate
from shapely.geometry import LineString, Point, Polygon, box
UPLOAD, UPLOADED = os.path.join(ROOT, "mfg", "release", "BenchPower_revA_gerbers.zip"), "834e09fe1a34db80"        # as JLCPCB has it since 2026-12-28
THEIRS = dict(zip(LAYERS, ["tl", "l2", "l3", "l4", "l5", "bl"]), F_Mask="ts", B_Mask="bs", F_Silkscreen="to", B_Silkscreen="bo")
W, H, IN = 200.0, 150.0, 25.4
USUAL = lambda n: 0.001 if "Silk" in n else 0.013 if "Mask" in n else 0.0125 if n in ("F_Cu", "B_Cu") else 0.010      # noqa: E731   their growth a side, in two boards' files of 2027-01-01
LEAST = 0.02                                                                 # a difference is opened by this radius: slivers of other chords go
SAME = {"F_Cu": 0.024, "B_Cu": 0.024, "F_Mask": 0.03, "B_Mask": 0.03, "F_Silkscreen": 0.03, "B_Silkscreen": 0.03}      # the allowance looked past, a side; else 0.03


def artwork(text):
    """[(dark, shape, kind, width)] of one file of ok/, mm, in the panel's frame."""
    macros, tools, out = {}, {}, []
    assert "%FSLAX26Y26*%" in text and "%MOIN*%" in text, "another number format"
    text = re.sub(r"%AM([^*]+)\*(.*?)%", lambda m: macros.__setitem__(m[1], [p.strip() for p in m[2].replace("\n", "").split("*") if p.strip()]) or "", text, flags=re.S)
    x = y = 0.0
    tool, dark, mode, region, ring, last = None, True, 1, None, [], 1
    for m in re.finditer(r"%([^%]*)%|([^*%\n]+)\*", text):
        c = (m[1] if m[1] is not None else m[2]).strip()
        if m[1] is not None:
            for c in [c for c in c.replace("\n", "").split("*") if c]:
                k = re.fullmatch(r"ADD(\d+)([A-Za-z_]\w*),?(.*)", c)
                if k:
                    a = [float(v) * IN for v in k[3].split("X") if v]
                    if k[2] == "C":
                        assert len(a) == 1; s = Point(0, 0).buffer(a[0] / 2, Q)
                    elif k[2] == "R":
                        s = box(-a[0] / 2, -a[1] / 2, a[0] / 2, a[1] / 2)
                    elif k[2] == "O":
                        w, h = a; r = min(a) / 2
                        s = (LineString([(-(w / 2 - r), -(h / 2 - r)), (w / 2 - r, h / 2 - r)]) if w != h else Point(0, 0)).buffer(r, Q)
                    else:
                        s = shapely.affinity.scale(plotted.macro(macros[k[2]], []), IN, IN, origin=(0, 0))
                    tools[int(k[1])] = (k[2], a[0] if a else 0, s)
                elif c in ("LPD", "LPC"):
                    dark = c == "LPD"
                elif not c.startswith(("FS", "MO")):
                    raise ValueError(c)
            continue
        if c.startswith("G04") or c in ("G75", "G90", "M02"):
            continue
        if c == "G36":
            region, ring = [], []; continue
        if c == "G37":
            for r in region + [ring]:
                if len(r) > 2:
                    p = Polygon(r); out.append((dark, p if p.is_valid else p.buffer(0), "region", 0))
            region, ring = None, []; continue
        k = re.fullmatch(r"(?:G54)?D(\d+)", c)
        if k and int(k[1]) >= 10:
            tool = tools[int(k[1])]; continue
        g = re.fullmatch(r"(?:G0?([123]))?(?:X(-?\d+))?(?:Y(-?\d+))?(?:I(-?\d+))?(?:J(-?\d+))?(?:D0?([123]))?", c)
        assert g, c
        mode = int(g[1]) if g[1] else mode
        if not any(g.groups()[1:]):
            continue
        nx, ny = float(g[2]) * IN / 1e6 if g[2] else x, float(g[3]) * IN / 1e6 if g[3] else y
        d = last = int(g[6]) if g[6] else last
        if d == 1:
            pts = [(nx, ny)]
            if mode in (2, 3):
                cx, cy = x + float(g[4] or 0) * IN / 1e6, y + float(g[5] or 0) * IN / 1e6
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
                out.append((dark, LineString([(x, y)] + pts).buffer(tool[1] / 2, Q) if (nx, ny) != (x, y) or len(pts) > 1 else Point(x, y).buffer(tool[1] / 2, Q), "stroke", tool[1]))
        elif d == 2:
            if region is not None:
                region.append(ring); ring = [(nx, ny)]
        else:
            out.append((dark, translate(tool[2], nx, ny), "flash", tool[1] if tool[0] == "C" else 0))
        x, y = nx, ny
    return out


def put_together(things):
    """The picture that dark and clear shapes leave, in their order."""
    at, run, now = Polygon(), [], True
    for dark, s in things + [(None, None)]:
        if dark is not now and run:
            u = shapely.union_all(run)
            at, run = at.union(u) if now else at.difference(u), []
        now = dark
        if s is not None:
            run.append(s)
    return at


def widened(s, r):
    """A shape grown by r, in tiles: a pour of 300,000 corners in one piece takes minutes."""
    return shapely.union_all([t.buffer(r, 4) for t in plotted.tiles(s, 2000)])


def differ(a, b, past):
    """Pieces of a that lie farther than `past` outside b."""
    d = a.difference(widened(b, past))
    return [p for p in shapely.get_parts(d.buffer(-LEAST, 4).buffer(LEAST * 1.05, 4).intersection(d)) if p.area > 5e-4]


def layer(job):
    """(layer, ours, theirs inside the board, theirs outside it, missing, new, strokes by width, seconds)"""
    name, ours, theirs, shift = job
    art = artwork(theirs)
    mine = put_together([(k, t.shape) for k, t in plotted.gerber(ours)])
    full = translate(put_together([(k, s) for k, s, _, _ in art]), *shift)
    board = box(-0.1, -0.1, W + 0.1, H + 0.1)
    inside, outside = full.intersection(board), full.difference(board)
    past = SAME.get(name, 0.03)
    widths = collections.Counter()
    for dark, s, kind, w in art:
        if kind == "stroke" and dark and w > 0.1:
            widths[round(w, 4)] += max(0.0, (s.area - math.pi * w * w / 4) / w)
    return name, mine, inside, outside, differ(mine.intersection(box(0, 0, W, H)), inside, past), differ(inside, mine, past), widths      # our ink of the XT60 runs over the edge


def sizes_of(job):
    """(layer, {(what, its size, growth a side x and y): [places]}, pieces that nothing explains, pieces that fell short)"""
    name, ours, theirs, shift, mine, inside = job
    u = USUAL(name)
    art = [(translate(s, *shift), w) for dark, s, k, w in artwork(theirs) if k == "flash" and dark]
    tree = shapely.STRtree([s.centroid for s, _ in art]); out = collections.defaultdict(list); known = []
    side = lambda s: (s.bounds[2] - s.bounds[0], s.bounds[3] - s.bounds[1])                                  # noqa: E731
    things = [t for dark, t in plotted.gerber(ours) if dark]
    for t in things:
        if t.kind == "flash":
            a, near = side(t.shape), tree.query(t.shape.centroid.buffer(0.03), predicate="intersects")
            what = re.sub(r"\d+$", "", t.pad[0]) + " pad" if t.pad and t.pad[0] else "ring"
            if not len(near):
                out[what, (round(a[0], 2), round(a[1], 2)), None].append(where(t.shape)); known.append(t.shape); continue
            b = min((side(art[int(k)][0]) for k in near), key=lambda b: abs(b[0] - a[0]) + abs(b[1] - a[1]))
            g = (b[0] - a[0]) / 2, (b[1] - a[1]) / 2
            if max(abs(g[0] - u), abs(g[1] - u)) > 0.004:
                out[what, (round(a[0], 2), round(a[1], 2)), (round(g[0], 3), round(g[1], 3))].append(where(t.shape)); known.append(t.shape.buffer(max(0.0, *g) + 0.01))
    tree = shapely.STRtree(known) if known else None
    board = box(0.45, 0.45, W - 0.45, H - 0.45)
    alone = lambda d: [p for p in shapely.get_parts(d.intersection(board)) if p.area > 2e-4 and not (tree and shapely.union_all([known[int(k)].buffer(0.02) for k in tree.query(p, predicate="intersects")]).covers(p))]      # noqa: E731
    return name, dict(out), alone(inside.difference(widened(mine, u + 0.005))), alone(mine.difference(widened(inside, 0.004)))


def both(job):
    a = layer(job)
    return a, sizes_of((*job, a[1], a[2]))


def own_gaps(_):
    """The same least gaps of our own files, to hold theirs against."""
    d = plotted.read(UPLOAD); j = Joined(d)
    return least_gaps(j), {m: openings(j, shapely.union_all([t.shape for t in d[m]] if m in d else []), l) for m, l in (("F_Mask", "F_Cu"), ("B_Mask", "B_Cu"))}


def least_gaps(j):
    """{layer: (least gap between two nets' copper, where)}"""
    out = {}
    for l in LAYERS:
        P = j.tile[l]; a, b = j.trees[l].query(P, predicate="dwithin", distance=0.2); out[l] = (9.0, "")
        for i, k in zip(a, b):
            if i < k and j.group(l, i) != j.group(l, k):
                s = shapely.distance(P[i], P[k])
                if s < out[l][0]:
                    out[l] = (s, where(shapely.shortest_line(P[i], P[k])))
    return out


def openings(j, mask, l):
    """(least distance from an opening to copper that hangs on none of the nets it bares, where)"""
    out = (9.0, "")
    for m in shapely.get_parts(mask):
        if m.area > 300:
            continue                                                         # their line along the outline
        own = {j.group(l, k) for k in j.trees[l].query(m, predicate="intersects") if j.tile[l][k].intersection(m).area > 2e-3}
        for k in j.trees[l].query(m, predicate="dwithin", distance=0.2):
            if own and j.group(l, k) not in own:
                out = min(out, (shapely.distance(m, j.tile[l][k]), where(m)))
    return out


def bodies():
    import kienv
    r = subprocess.run(kienv.python() + [os.path.abspath(__file__), "--bodies", os.path.join(ROOT, "hardware", "BenchPower.kicad_pcb")], capture_output=True, text=True)
    return {b[0]: box(*b[1:]) for b in json.loads(re.search(r"BODIES(.*)", r.stdout)[1])}


def overhangs(text):
    """{(edge, connector): mm} of the note that was uploaded with the Gerbers."""
    return {(e, r): float(mm) for e, rest in re.findall(r"^ +(\w+) edge: (.*)$", text, re.M) for r, mm in re.findall(r"(J\d+) ([\d.]+) mm", rest)}


def strip(edge, a, b, d0, d1):
    """The ground from d0 to d1 outside an edge, between a and b along it."""
    return {"bottom": box(a, -d1, b, -d0), "top": box(a, H + d0, b, H + d1), "left": box(-d1, a, -d0, b), "right": box(W + d0, a, W + d1, b)}[edge]


def picture(ko, vcut, wide, over, body, holes, real):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    f, ax = plt.subplots(figsize=(15, 11.5))
    ax.add_patch(Rectangle((0, 0), W, H, fc="#eef3ee", ec="none"))
    hang = {r for _, r in over}
    for r, b in body.items():
        if r in hang:
            x0, y0, x1, y1 = b.bounds; ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="#b9c7dd", ec="#35507a", lw=0.8)); ax.text((x0 + x1) / 2, (y0 + y1) / 2, r, ha="center", va="center", fontsize=6, rotation=90 if x1 - x0 < 12 else 0)
    for things, colour, width in ((ko, "black", 1.2), (vcut, "#c0281c", 1.6)):
        for s, k, w in things:
            if k == "stroke" and s.intersects(box(-20, -20, W + 20, H + 20)):
                line = shapely.get_coordinates(s.exterior); ax.plot(line[:, 0], line[:, 1], color=colour, lw=width)
    for s, w in holes:
        ax.plot(s.centroid.x, s.centroid.y, "o", ms=3, color="#777777")
    ax.set_xlim(-20, W + 20); ax.set_ylim(-20, H + 20); ax.set_aspect("equal"); ax.set_xlabel("mm"); ax.set_ylabel("mm")
    ax.set_title(("JLCPCB's panel round BenchPower" if real else "MADE UP, not JLCPCB's file") + ". Black: outline; red: V-cuts; blue: connectors that stand over the edge. Rails: " + ", ".join("%s %.2f mm" % kv for kv in wide.items()), fontsize=9)
    os.makedirs(os.path.join(ROOT, "build", "production"), exist_ok=True)
    p = os.path.join(ROOT, "build", "production", "panel.png"); f.savefig(p, dpi=90, bbox_inches="tight"); plt.close(f)
    return p


def record(r, tell, out):
    want = {"layers": 6, "thickness": 1.6, "cu_outer": 1.0, "cu_inner": 0.5, "finished": "沉金", "color_sm": "绿", "color_ss": "白色", "via": "过孔塞树脂", "board_type": "FR-4"}
    bad = ["%s: %s, not %s" % (k, r.get(k), v) for k, v in want.items() if r.get(k) != v]
    L = r.get("camLaminatedConstructionDetailsList") or []
    cores = [s for s in L if s["materialType"] == 2]                         # a core is listed once for each of its two sides
    total = sum(s["topConductorThick"] + s["botConductorThick"] for s in L) - sum(s["botConductorThick"] for s in cores) + sum(s["dielectricThick"] for s in L) - sum(s["dielectricThick"] for s in cores) / 2
    bad += [] if not L or abs(total - 1.5544) < 0.002 else ["the stack-up adds up to %.4f mm; JLC06161H-7628 has 1.5544" % total]
    bad += [] if "63" in r["orderRemark"] and "U300" in r["orderRemark"] else ["their remark does not name the 63 holes under the chips"]
    tell("record", bad, ("stack-up %.4f mm" % total if L else "no stack-up in the record: read it on the order's page") + "; material %s" % r.get("tgBoardLevel"))
    out("         their remark: " + r["orderRemark"])


def compare(path, body, draw=True, out=print):
    """{check: [what is to be asked]} of one zip."""
    asked = {}

    def tell(name, bad, text):
        asked[name] = asked.get(name, []) + bad                              # pads and openings are told of layer by layer
        out("%-9s%s  [%s]" % (name, "ok" if not bad else "%d TO ASK" % len(bad), text))
        for b in bad[:14] + (["... and %d more" % (len(bad) - 14)] if len(bad) > 14 else []):
            out("         " + b)
    z, mine = zipfile.ZipFile(path), zipfile.ZipFile(UPLOAD)
    ok = {n[3:]: z.read(n).decode("latin-1") for n in z.namelist() if re.fullmatch(r"ok/\w+", n)}

    # ---- the echo and the record
    bad, seen = [], 0
    for n in [n for n in z.namelist() if re.fullmatch(r"(?i)yg/.*\.zip", n)]:
        e = zipfile.ZipFile(io.BytesIO(z.read(n))); got = {i.split("/")[-1]: e.read(i) for i in e.namelist() if not i.endswith("/")}; seen += 1
        bad += ["%s differs or is missing in %s" % (k, n) for k in mine.namelist() if got.get(k) != mine.read(k)] + ["%s is not ours" % k for k in set(got) - set(mine.namelist())]
    tell("echo", bad or ([] if seen else ["no echo in the zip"]), "%d files, in %d copies" % (len(mine.namelist()), seen))
    loose = {n.split("/")[-1]: z.read(n) for n in z.namelist() if re.fullmatch(r"(?i)yg/[^/]+\.(gbr|drl|txt|gbrjob)", n)}       # the first real file had the upload unpacked as well
    asked["echo"] += ["%s, unpacked beside it, differs" % k for k in mine.namelist() if loose and loose.get(k) != mine.read(k)]
    there = [n for n in z.namelist() if n.lower().endswith("4te.json")]
    if there:
        record(json.loads(z.read(there[0]).decode("gbk")), tell, out)
    else:
        out("record   NOT IN THE ZIP: layers, thickness, finish, stack-up and their remark have to be read on the order's page")

    # ---- the panel: the board's place in it is the shift that lays our holes on theirs
    lone = lambda n: [(s, k, w) for dark, s, k, w in artwork(ok[n])] if n in ok else []                      # noqa: E731
    ours_d = plotted.drill(mine.read("BenchPower-PTH.drl").decode())
    their_d = [(s, w) for s, k, w in lone("drl")]
    sample, votes = {(round(s.centroid.x, 2), round(s.centroid.y, 2)) for s, _ in their_d}, collections.Counter()
    for h in ours_d[:40]:
        votes.update({(round(x - h.centroid.x, 2), round(y - h.centroid.y, 2)) for x, y in sample})
    (sx, sy), n = max(votes.items(), key=lambda kv: sum(votes.get((round(kv[0][0] + a, 2), round(kv[0][1] + b, 2)), 0) for a in (-0.01, 0, 0.01) for b in (-0.01, 0, 0.01)))
    shift = (-sx, -sy)
    ko, vcut = [[(translate(s, *shift), k, w) for s, k, w in lone(n)] for n in ("ko", "vcut")]
    x0, y0, x1, y1 = shapely.union_all([s for s, k, w in ko if k != "flash"]).bounds
    half = min(w for s, k, w in ko if k != "flash") / 2
    wide = {"left": -x0 - half, "right": x1 - half - W, "bottom": -y0 - half, "top": y1 - half - H}
    over, lines, bad = overhangs(mine.read("ASSEMBLY_NOTES.txt").decode()), shapely.union_all([s for s, k, w in ko if k == "stroke"]), []
    cuts = shapely.union_all([s for s, k, w in vcut if k == "stroke"])
    for e, w in wide.items():
        here = {r: mm for (x, r), mm in over.items() if x == e}
        if w < 0.3 or not here:
            continue
        along = 1 if e in ("left", "right") else 0
        scored, near = [], []
        for c, mm in here.items():
            a, b = body[c].bounds[along] + 0.5, body[c].bounds[along + 2] - 0.5  # the courtyard is 0.5 mm wider than the body
            side = lambda g: sum(p.bounds[along + 2] - p.bounds[along] for p in shapely.get_parts(shapely.union_all([g])) if not p.is_empty)      # noqa: E731
            if side(cuts.intersection(strip(e, a, b, -0.3, 0.3))) > (b - a) / 2:
                scored.append((c, mm))
            elif side(lines.intersection(strip(e, a, b, -0.3, 0.3))) < (b - a) - 0.3:
                near.append("a tab stands at %s, %s edge: no routed edge along all of it" % (c, e))
            elif lines.intersects(strip(e, a, b, 0.35, mm + 0.3)):
                near.append("the %s rail stands in the way of %s, which reaches %.1f mm over the edge" % (e, c, mm))
        if scored:
            bad.append("a rail of %.2f mm on the %s edge, joined by a V-cut, under %d connectors that stand over it: %s" % (w, e, len(scored), ", ".join("%s %.1f mm" % k for k in scored)))
        bad += near
    bad += [] if max(wide.values()) > 0.3 else ["no rail on any edge: the assembly line needs two"]
    drawn = picture(ko, vcut, wide, over, body, [(translate(s, *shift), w) for s, w in their_d if w > 0.5], "made_up" not in os.path.basename(path)) if draw else "no picture"
    tell("rails", bad, "panel %.2f x %.2f mm; rails: %s; %s" % (x1 - x0 - 2 * half, y1 - y0 - 2 * half, ", ".join("%s %.2f" % kv for kv in wide.items()), os.path.relpath(drawn, ROOT) if draw else drawn))

    # ---- layer against layer
    need, _ = plotted.circuit()
    names = list(THEIRS)
    jobs = [(n, mine.read("BenchPower-%s.gbr" % n).decode(), ok[THEIRS[n]], shift) for n in names]
    with multiprocessing.Pool(min(10, max(2, (os.cpu_count() or 4) - 4))) as pool:
        ours_gaps, work, d_ours = pool.apply_async(own_gaps, (0,)), pool.map_async(both, sorted(jobs, key=lambda k: -len(k[1])), chunksize=1), plotted.read(UPLOAD)
        (a_gaps, a_open), work = ours_gaps.get(), work.get()
    got, fine = {a[0]: a[1:] for a, _ in work}, {b[0]: b[1:] for _, b in work}
    copper = {n: got[n][1] for n in LAYERS}
    for n in names:
        ours, inside, outside, missing, new, widths = got[n]
        sheet = n in LAYERS
        strips = [p for p in missing if sheet and min(p.bounds[1], H - p.bounds[3], p.bounds[0], W - p.bounds[2]) < 0.32 and min(p.bounds[3], H - p.bounds[1], p.bounds[2], W - p.bounds[0]) < 0.45]
        missing = [p for p in missing if p not in strips]
        kept, pads, free = [], missing, 0
        if sheet:                                                            # a lost ring round a hole that nothing on this layer hangs on: their usual step
            tree, own = shapely.STRtree(ours_d), shapely.STRtree([t.shape for t in d_ours[n] if t.kind != "flash"])
            lost = [p for p in missing if len(tree.query(p.convex_hull.buffer(0.01), predicate="intersects"))]
            pads = [p for p in missing if p not in lost]
            kept = [p for p in lost if len(own.query(p.convex_hull, predicate="intersects"))]
            free = len(lost) - len(kept)
        size = lambda p: "%.3f mm2 at %s, %.2f x %.2f mm" % (p.area, where(p), p.bounds[2] - p.bounds[0], p.bounds[3] - p.bounds[1])      # noqa: E731
        big = lambda v: sorted(v, key=lambda p: -p.area)                                                     # noqa: E731
        tiny = [p for p in new if sheet and p.area < 0.06]
        bad = ["a ring or more gone at the hole %s, %.3f mm2" % (where(p.convex_hull), p.area) for p in big(kept)]
        if "Mask" in n:                                                      # an opening may be wider, if it bares nothing
            side = "F_Cu" if n[0] == "F" else "B_Cu"
            bared = lambda p: copper[side].intersection(p).difference(ours.buffer(0.05)).area                # noqa: E731
            bad += ["missing: " + size(p) for p in big(pads)] + ["a new opening bares %.3f mm2 of copper at %s" % (bared(p), where(p)) for p in big(new) if bared(p) >= 0.05]
            tree = shapely.STRtree([t.shape for t in d_ours[side] if t.kind == "flash"]); flash = [t for t in d_ours[side] if t.kind == "flash"]
            joint = lambda x: {need.get(t.pad) or t.pad for t in (flash[int(k)] for k in tree.query(x, predicate="intersects")) if t.pad and t.pad[1] is not None and t.shape.intersection(x).area > 1e-3}      # noqa: E731
            bad += ["one opening over pads of two nets at %s" % where(x) for x in shapely.get_parts(inside) if x.area < 300 and len(joint(x)) > 1]
        elif "Silk" in n:                                                    # ink is cut out of the mask's openings
            side = got["F_Mask" if n[0] == "F" else "B_Mask"][1].buffer(0.12)
            bad += ["missing: " + size(p) for p in big(pads) if p.difference(side).area > 2e-2] + ["new: " + size(p) for p in big(new)]
        else:
            bad += ["missing: " + size(p) for p in big(pads)] + ["new: " + size(p) for p in big(new) if p not in tiny]
        text = "area %.1f mm2, ours %.1f: %.4f mm more on every side on average; %d shapes outside the board" % (inside.area, ours.area, (inside.area - ours.area) / ours.length if ours.length else 0, len(shapely.get_parts(outside)))
        text += "; drawn back from the edge: %.0f mm2" % sum(p.area for p in strips) if strips else ""
        text += "; %d rings gone at holes that nothing on this layer hangs on" % free if free else ""
        text += "; %d spots under 0.06 mm2 more" % len(tiny) if tiny else ""
        tell(n[:8], bad, text)

    # ---- the holes
    sizes, bad, used, plated = collections.Counter(), [], set(), []
    spots = [(translate(s, *shift), w) for s, w in their_d]
    tree = shapely.STRtree([s for s, _ in spots])
    for kind, hs in (("plated", ours_d), ("unplated", plotted.drill(mine.read("BenchPower-NPTH.drl").decode()))):
        for h in hs:
            b = h.bounds; size = min(b[2] - b[0], b[3] - b[1]); slot = abs((b[2] - b[0]) - (b[3] - b[1])) > 0.02
            near = [int(k) for k in tree.query(h, predicate="intersects")]
            if not near:
                bad.append("no hole at %s, %s, %.2f mm" % (where(h), kind, size)); continue
            used.update(near)
            u = shapely.union_all([spots[k][0] for k in near]); off = u.centroid.distance(h.centroid)
            if kind == "plated":
                plated.append(u)
            sizes["%s %.2f%s as %s" % (kind, size, " slot" if slot else "", "/".join(sorted({"%.3f" % spots[k][1] for k in near})))] += 1
            if off > 0.02:
                bad.append("the hole %s stands %.3f mm beside its place" % (where(h), off))
            if not slot and size < 0.3 and (len(near) != 1 or abs(spots[near[0]][1] - size) > 0.01):
                bad.append("the hole %s of %.2f mm is drilled %s" % (where(h), size, [round(spots[k][1], 3) for k in near]))
    bad += ["a hole that is not ours: %s, %.3f mm" % (where(s), w) for k, (s, w) in enumerate(spots) if k not in used and box(0, 0, W, H).intersects(s)]
    fill = [translate(s, *shift) for s, k, w in lone("sk") if k == "flash"]
    ft, small = shapely.STRtree(fill), [h for h in ours_d if h.area < math.pi * 0.14 ** 2]
    bare = [h for h in small if not any(fill[int(k)].centroid.distance(h.centroid) < 0.03 for k in ft.query(h, predicate="intersects"))]
    chips = [(re.sub(r"\D*$", "", t.pad[0]), t.shape) for t in d_ours["F_Cu"] if t.pad and t.pad[0] in ("U120", "U140", "U160", "U180", "U300", "U350", "U400") and t.shape.area > 8]
    under = lambda h: next((c for c, s in chips if s.contains(h.centroid)), "")                             # noqa: E731
    of_chips = [h for h in small if under(h)]
    bad += ["not among the filled: %s%s" % (where(h), ", under " + under(h) if under(h) else "") for h in sorted(bare, key=lambda h: not under(h))]
    bad += [] if len(of_chips) >= 63 else ["only %d holes found under the seven chips: this check looks at the wrong pads" % len(of_chips)]
    tell("holes", bad, "; ".join("%s: %d" % kv for kv in sorted(sizes.items())) + "; %d more outside the board" % (len(spots) - len(used)) + "; filled %d of %d, %d of them under the seven chips" % (len(small) - len(bare), len(small), len([h for h in of_chips if h not in bare])))

    # ---- what a tester would say of their copper
    d = {n: [Thing(p, "", None, "region") for p in shapely.get_parts(copper[n])] for n in LAYERS}; d["PTH"] = plated
    j = Joined(d)
    at, bad, owner = collections.defaultdict(lambda: collections.defaultdict(list)), [], {}
    for l in ("F_Cu", "B_Cu"):
        for t in d_ours[l]:
            if t.pad and t.pad[1] is not None and need.get(t.pad):
                groups = j.of(l, t.shape.buffer(-0.02))
                bad += [] if groups else ["%s.%s has no copper on %s" % (*t.pad, l)]
                for g in groups:
                    at[need[t.pad]][g].append("%s.%s" % t.pad)
    for n, groups in sorted(at.items()):
        if len(groups) > 1:
            bad.append("%s is in %d pieces: %s" % (n, len(groups), "; ".join(",".join(sorted(set(p))[:3]) for p in groups.values())))
        for g in groups:
            if owner.setdefault(g, n) != n:
                bad.append("%s and %s are joined" % (owner[g], n))
    tell("tester", sorted(set(bad)), "%d nets by %d pads" % (len(at), sum(len(p) for g in at.values() for p in g.values())))

    # ---- the sizes of pads, rings and openings, and what is left of the gaps
    for n in names:
        grown, new, short = fine[n]; rows = collections.defaultdict(list)
        for (what, size, g), at_ in grown.items():
            if g is not None or n not in LAYERS or what == "ring":
                rows[g].append((len(at_), what, size, at_[0]))
        text, bad = [], []
        for g, v in sorted(rows.items(), key=lambda kv: -sum(x[0] for x in kv[1])):
            v.sort(key=lambda x: -x[0])
            text.append("%d %s: %s" % (sum(x[0] for x in v), "gone" if g is None else "by %+.3f x %+.3f mm a side" % g, ", ".join("%d %s %.2f x %.2f at %s" % (c, w, *s, a) for c, w, s, a in v[:3]) + (" ..." if len(v) > 3 else "")))
        if "Mask" in n:                                                      # an opening smaller than its pad makes the pad mask-defined
            side = "F_Cu" if n[0] == "F" else "B_Cu"
            was, now = Near(plotted.tiles(got[n][0])), Near(plotted.tiles(widened(got[n][1], 0.001)))
            bare = lambda m, t: m.at(t.shape).intersection(t.shape).area / t.shape.area                     # noqa: E731
            hidden = collections.Counter(t.pad[0] for t in d_ours[side] if t.kind == "flash" and t.pad and t.pad[1] is not None and bare(was, t) > 0.98 and bare(now, t) < 0.99)
            bad = ["%d pads of %s are partly covered by mask now" % (c, k) for k, c in sorted(hidden.items())]
        shrunk = [(g, v) for g, v in rows.items() if n in ("F_Cu", "B_Cu") and g and min(g) < -0.005]
        bad += ["%d pads or rings came out smaller by %.3f mm a side and more: %s" % (sum(x[0] for x in v), -min(g), ", ".join("%s at %s" % (x[1], x[3]) for x in v[:3])) for g, v in shrunk]
        tell("pads" if n in LAYERS else "opening", bad, "%s, usual growth %.4f mm a side; otherwise: %s" % (n, USUAL(n), "; ".join(text[:5]) or "none"))
        big = lambda v: ", ".join("%s %.4f mm2" % (where(p), p.area) for p in sorted(v, key=lambda p: -p.area)[:5])      # noqa: E731
        out("close    %s: %d pieces past the usual growth that nothing explains (%.3f mm2)%s; %d short of ours (%.3f mm2)%s" % (
            n, len(new), sum(p.area for p in new), ", largest " + big(new) if new else "", len(short), sum(p.area for p in short), ", largest " + big(short) if short else ""))
        asked["close " + n] = len(new) + len(short)
    a, b = a_gaps, least_gaps(j)
    bad = ["%s: %.3f mm at %s" % (l, b[l][0] + 2 * USUAL(l), b[l][1]) for l in LAYERS if b[l][0] + 2 * USUAL(l) < 0.0895]
    text = "between nets, ours then theirs after etching: " + ", ".join("%s %.3f / %.3f at %s" % (l, a[l][0], b[l][0] + 2 * USUAL(l), b[l][1]) for l in LAYERS)
    for m, l in (("F_Mask", "F_Cu"), ("B_Mask", "B_Cu")):
        x, y = a_open[m], openings(j, got[m][1], l)
        text += "; %s opening to other copper %.3f / %.3f at %s" % (m, x[0], y[0] + USUAL(l), y[1])
        bad += ["%s: an opening %.3f mm from another net's copper at %s" % (m, y[0] + USUAL(l), y[1])] if y[0] + USUAL(l) < 0.05 else []
    tell("least", bad, text)
    return asked


# ---- a made-up production file ------------------------------------------------------------------------------------------
def write(things, at):
    """[(shape, dark, diameter of a round tool or None for an aperture of its own shape or "region")] in their format, moved by `at`."""
    n = lambda v: "%d" % round(v / IN * 1e6)                                                                # noqa: E731
    tools, macros, body = {}, [], []
    for s, dark, kind in things:
        s = translate(s, *at)
        if kind == "region":
            for ring, pol in [(s.exterior, "D")] + [(i, "C") for i in s.interiors]:
                c = list(ring.coords); body.append("%%LP%s*%%\nG36*\nX%sY%sD02*\n%s\nG37*\n" % (pol, n(c[0][0]), n(c[0][1]), "\n".join("X%sY%sD01*" % (n(x), n(y)) for x, y in c[1:])))
            continue
        c = s.centroid
        if isinstance(kind, float):
            key = "C,%.6f" % (kind / IN)
        else:
            ring = [(x - c.x, y - c.y) for x, y in s.exterior.coords]; key = "4,1,%d,%s,0" % (len(ring) - 1, ",".join("%.6f,%.6f" % (x / IN, y / IN) for x, y in ring))
        if key not in tools:
            tools[key] = 10 + len(tools)
            macros.append("%%ADD%d%s*%%\n" % (tools[key], key) if key[0] == "C" else "%%AMA%dTS*\n%s*%%\n%%ADD%dA%dTS*%%\n" % (tools[key], key, tools[key], tools[key]))
        line = list(s.coords) if s.geom_type == "LineString" else None
        body.append("%%LP%s*%%\nG54D%d*\n" % ("D" if dark else "C", tools[key]) + ("X%sY%sD02*\nG01X%sY%sD01*\n" % (n(line[0][0]), n(line[0][1]), n(line[1][0]), n(line[1][1])) if line else "X%sY%sD03*\n" % (n(c.x), n(c.y))))
    return "G04 made up*\n%FSLAX26Y26*%\n%MOIN*%\n" + "".join(macros) + "G75*\nG90*\n" + "".join(body) + "M02*\n"


def plate(job):
    """One layer as JLCPCB would draw it: ours, grown by the usual; `spoil` changes the shapes first."""
    name, text, at, fault = job
    u, things = USUAL(name), plotted.gerber(text)
    flash = [t for k, t in things if k and t.kind == "flash"] if all(k for k, _ in things) else []
    rest = put_together([(k, t.shape) for k, t in things if not (flash and t.kind == "flash")])
    out = []
    hit = lambda t: fault and name == "F_Mask" and t.shape.centroid.within(fault)                           # noqa: E731
    if fault and name == "In2_Cu":
        rest = rest.difference(fault)
    if fault and name == "F_Cu":
        rest = rest.union(fault)
    if fault and name == "F_Silkscreen":
        rest = rest.difference(fault)
    layers, left = [], [p for p in shapely.get_parts(rest.buffer(u, 4)) if p.geom_type == "Polygon" and p.area > 1e-5]
    tree = shapely.STRtree([Polygon(p.exterior) for p in left])
    depth = collections.defaultdict(list)
    for k, p in enumerate(left):
        depth[len(tree.query(p.representative_point(), predicate="within"))].append(p)
    for k in sorted(depth):                                                  # islands stand in the holes of what lies round them: from outside inwards
        out += [(Polygon(p.exterior), True, "region") for p in depth[k]]
        out += [(Polygon(i), False, "hole") for p in depth[k] for i in p.interiors]
    done = [(s, True, "region") if d else (s, False, "region") for s, d, _ in out]
    text = write([], at).replace("M02*\n", "")
    n = lambda v: "%d" % round(v / IN * 1e6)                                                                # noqa: E731
    for s, d, _ in done:
        c = [(x + at[0], y + at[1]) for x, y in s.exterior.coords]
        text += "%%LP%s*%%\nG36*\nX%sY%sD02*\n%s\nG37*\n" % ("D" if d else "C", n(c[0][0]), n(c[0][1]), "\n".join("X%sY%sD01*" % (n(x), n(y)) for x, y in c[1:]))
    marks = [(t.shape.buffer(-0.08 if hit(t) else u, 8), True, None) for t in flash]
    more = write([m for m in marks if not m[0].is_empty and m[0].geom_type == "Polygon" and not m[0].interiors], at)
    head, tail = more.split("G75*\nG90*\n")
    return name, head + "G75*\nG90*\n" + text.split("G75*\nG90*\n")[1] + tail


def made_up(path, faults):
    """A production file of our own making: rails on the two short edges behind a routed gap, or with a fault for every check."""
    mine = zipfile.ZipFile(UPLOAD); at = (7.0, 0.0) if not faults else (0.0, 5.0)
    d = plotted.read(UPLOAD)
    ball = next(t.shape for t in d["F_Cu"] if t.pad == ("U1102", "A1"))
    trace = max((t.shape for t in d["In2_Cu"] if t.kind == "stroke" and t.net), key=lambda s: -abs(s.area - 1.0)).centroid
    pads = lambda r, *k: [t.shape for t in d["F_Cu"] if t.pad and t.pad[0] == r and t.pad[1] in k]           # noqa: E731
    joint, (c, e) = shapely.shortest_line(*pads("U1102", "A1", "B1")), pads("U1202", "A1", "B1")
    near = shapely.shortest_line(c, e); near = LineString([near.coords[0], near.interpolate(near.length - 0.085).coords[0]])      # etching takes 0.0125 mm a side: 0.06 is left
    copper = shapely.union_all([joint.buffer(0.05), near.buffer(0.05, cap_style="flat"), shapely.shortest_line(*pads("R300", "1", "2")).buffer(0.3)])
    spoil = {"F_Mask": ball.centroid.buffer(2.2), "In2_Cu": trace.buffer(0.6), "F_Cu": copper, "F_Silkscreen": box(60, 60, 75, 75)} if faults else {}
    with multiprocessing.Pool(10) as pool:
        art = dict(pool.map(plate, [(n, mine.read("BenchPower-%s.gbr" % n).decode(), at, spoil.get(n)) for n in THEIRS], chunksize=1))
    holes = plotted.drill(mine.read("BenchPower-PTH.drl").decode()); bare = plotted.drill(mine.read("BenchPower-NPTH.drl").decode())
    drl, sk = [], []
    pad = max((t.shape for t in d["F_Cu"] if t.pad and t.pad[0] == "U300"), key=lambda s: s.area)
    lost = next(h for h in holes if pad.contains(h.centroid))
    for k, h in enumerate(holes + bare):
        x0, y0, x1, y1 = h.bounds; w = min(x1 - x0, y1 - y0); big = w > 0.3
        if abs((x1 - x0) - (y1 - y0)) > 0.02:
            r = w / 2; drl.append((LineString([(x0 + r, y0 + r), (x1 - r, y1 - r)]), True, w + 0.1)); continue
        drl.append((translate(h, 0.05 if faults and k == 200 else 0, 0), True, w + 0.1 if big else w))
        if not big and not (faults and h is lost):
            sk.append((h, True, 0.35))
    seg = lambda *p: [(LineString([p[i], p[i + 1]]), True, 0.15) for i in range(len(p) - 1)]                 # noqa: E731
    if faults:
        ko = seg((0, 0), (W, 0), (W, -5), (0, -5), (0, 0)) + seg((0, H), (W, H), (W, H + 5), (0, H + 5), (0, H)) + seg((0, 0), (0, H)) + seg((W, 0), (W, H))
        cut = seg((-15, 0), (W + 15, 0)) + seg((-15, H), (W + 15, H))
    else:                                                                    # tabs where no connector stands: 20 to 26 and 105 to 110 mm on the left, 8 to 14 and 30 to 36 on the right
        ko, cut = seg((-2, 0), (-7, 0), (-7, H), (-2, H)) + seg((W + 2, 0), (W + 7, 0), (W + 7, H), (W + 2, H)) + seg((0, 0), (W, 0)) + seg((0, H), (W, H)), []
        for x, g, tabs in ((0, -2, ((9, 12), (118, 124))), (W, W + 2, ((12, 18), (30, 36)))):
            y = 0
            for t0, t1 in tabs + ((H, H),):
                ko += seg((x, y), (x, t0)) + seg((g, y), (g, t0)) + (seg((x, t0), (g, t0)) if t0 < H else []); y = t1
                ko += seg((x, t1), (g, t1)) if t1 < H else []
    rec = {"layers": 6, "thickness": 1.2 if faults else 1.6, "cu_outer": 1.0, "cu_inner": 0.5, "finished": "沉金", "color_sm": "绿", "color_ss": "白色", "via": "过孔塞树脂", "board_type": "FR-4", "tgBoardLevel": "TG155",
           "orderRemark": "made up: 63, U300", "camLaminatedConstructionDetailsList": [{"materialType": 0, "topConductorThick": 0.0, "botConductorThick": 0.0, "dielectricThick": 1.5544}]}
    echo = io.BytesIO()
    with zipfile.ZipFile(echo, "w", zipfile.ZIP_DEFLATED) as e:
        for n in mine.namelist():
            e.writestr(n, mine.read(n) + (b" " if faults and n.endswith("job.gbrjob") else b""))
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        for n, t in art.items():
            z.writestr("ok/" + THEIRS[n], t)
        for n, t in (("drl", drl), ("sk", sk), ("ko", ko), ("vcut", cut)):
            z.writestr("ok/" + n, write(t, at))
        z.writestr("YG/made_up.zip", echo.getvalue()); z.writestr("YG/4te.json", json.dumps(rec, ensure_ascii=False).encode("gbk"))


def main():
    assert hashlib.sha256(open(UPLOAD, "rb").read()).hexdigest().startswith(UPLOADED), UPLOAD + " is not the file that JLCPCB has: take build/submitted_2026-12-28/"
    body = bodies()
    if "--planted" not in sys.argv:
        asked = compare([a for a in sys.argv[1:] if a[0] != "-"][0], body)
        n = sum(len(v) for v in asked.values() if isinstance(v, list))
        print("production_file: %s" % ("nothing to ask; look at the panel's picture before confirming" if not n else "%d things to ask: do not confirm it yet" % n))
        return 1 if n else 0
    where_to = os.path.join(ROOT, "build", "production"); os.makedirs(where_to, exist_ok=True)
    if "--made-up" in sys.argv:
        what = sys.argv[-1]; p = os.path.join(where_to, "made_up_%s.zip" % what); made_up(p, what == "faulty")
        lines = []; res = compare(p, body, draw=False, out=lines.append)
        open(os.path.join(where_to, what + ".txt"), "w").write("\n".join(lines) + "\n"); json.dump(res, open(os.path.join(where_to, what + ".json"), "w"))
        return 0
    runs = [subprocess.Popen([sys.executable, os.path.abspath(__file__), "--planted", "--made-up", what]) for what in ("clean", "faulty")]
    if any([r.wait() for r in runs]):
        return 1
    res = {what: json.load(open(os.path.join(where_to, what + ".json"))) for what in ("clean", "faulty")}
    wrong = ["the clean file is asked about: %s: %s" % (k, v[0]) for k, v in res["clean"].items() if isinstance(v, list) and v]
    wrong += ["the clean file: %s, %d unexplained pieces" % (k, v) for k, v in res["clean"].items() if isinstance(v, int) and v > 20]
    must = ["echo", "record", "rails", "F_Cu", "In2_Cu", "F_Silksc", "holes", "tester", "opening", "least"]
    print("\n".join(wrong))
    seen = [k for k in must if res["faulty"].get(k)]
    print("production_file: planted faults seen: %d of %d%s; asked of the clean file: %d" % (len(seen), len(must), "" if len(seen) == len(must) else ", not " + ", ".join(k for k in must if k not in seen), len(wrong)))
    return 1 if wrong or len(seen) < len(must) else 0


if __name__ == "__main__":
    sys.exit(main())
