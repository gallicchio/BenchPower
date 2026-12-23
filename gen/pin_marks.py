"""Which way round each part goes, on the silkscreen: the audit, and a dot beside pin 1 (a diode's cathode) where the
footprint's own mark does not survive.

Used by tools/silk_marks.py (the audit, a release gate), by tools/post_fixups.py on a routed board (silkscreen needs
no routing) and by gen/board.py when a board is made. Plain Python: it runs inside KiCad's own interpreter.

What can go on turned round. A part whose pads look the same after a turn of 90, 180 or 270 degrees about their middle
(a QFN, a TSSOP, a SOT-23-6, a four-pad oscillator, a diode) fits its pads either way, and only a mark tells the
assembler's preview, or an eye on the finished board, which way is right. A part whose pads do not (a SOT-23, a
SOT-353, the FMC connector with its two different pegs) cannot be put down turned without missing its pads. A part
whose pads carry the same nets after the turn (a vertical SMA: four ground legs round a pin) is the same either way.
Two-pad parts count only when they are diodes.

What counts as a mark. The footprint's own silkscreen (KiCad's library draws a triangle or a longer line at pin 1, a
closed end at a diode's cathode), less every solder-mask opening on that face with 0.05 mm round it (the board house
removes silkscreen from pads), compared with the same silkscreen turned by each of the pads' own symmetries: what is
left where the turned drawing has nothing is the mark. It must be at least 0.03 mm2 (a 0.2 mm dot) for every such
turn, and nearer pin 1 than pin 1's images. "Seen when fitted" is the part of it outside every part's courtyard.

The dot. 0.5 mm across, at the nearest place to pin 1 where it covers no mask opening, stays 0.1 mm from them and
0.3 mm from any other dot, and where no other marked part's pad is nearer to it than its own pin 1; outside every
courtyard if there is room within 2 mm, otherwise inside its own part's courtyard, otherwise under a body (then it
serves the bare board and the assembler's preview only, and the audit says so).
"""
import math

A_MIN = 0.03          # mm2: the least a mark may be
A_SMALL = 0.10        # mm2: a mark under this (the library's 0.3 mm triangle or dot at a 2 mm package) gets a dot as well
DOT_R = 0.25          # mm
DOT_W = 0.011         # mm: the dots' stroke width, which nothing else on the silkscreen has (how an earlier run's are found)
CLIP = 0.05           # mm round a mask opening that takes silkscreen with it
REACH = 2.0           # mm from pin 1 that a dot may stand


def _sides(pcbnew):
    return {"F": (pcbnew.F_Cu, pcbnew.F_Mask, pcbnew.F_CrtYd, pcbnew.F_SilkS, pcbnew.F_Fab),
            "B": (pcbnew.B_Cu, pcbnew.B_Mask, pcbnew.B_CrtYd, pcbnew.B_SilkS, pcbnew.B_Fab)}


def _simplify(ps):
    try:
        ps.Simplify()
    except TypeError:
        ps.Simplify(0)
    return ps


def _area(ps):
    return ps.Area() / 1e12


def _inflate(ps, pcbnew, d):
    strat = getattr(pcbnew, "CORNER_STRATEGY_ROUND_ALL_CORNERS", None)
    if strat is None:
        strat = getattr(pcbnew, "ROUND_ALL_CORNERS", 0)
    ps.Inflate(pcbnew.FromMM(d), strat, pcbnew.FromMM(0.005))
    return ps


def _disc(pcbnew, x, y, r, n=24):
    ps = pcbnew.SHAPE_POLY_SET()
    ps.NewOutline()
    for k in range(n):
        a = 2 * math.pi * k / n
        ps.Append(pcbnew.FromMM(x + r * math.cos(a)), pcbnew.FromMM(y + r * math.sin(a)))
    return ps


def _rect(pcbnew, b):
    ps = pcbnew.SHAPE_POLY_SET()
    ps.NewOutline()
    for x, y in ((b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3])):
        ps.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    return ps


def _box(bb, mm):
    return [mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())]


def _hit(a, b, g=0.0):
    return a[2] + g > b[0] and a[0] - g < b[2] and a[3] + g > b[1] and a[1] - g < b[3]


def is_dot(g, pcbnew):
    return (g.GetClass() == "PCB_SHAPE" and g.GetShape() == pcbnew.SHAPE_T_CIRCLE
            and abs(pcbnew.ToMM(g.GetWidth()) - DOT_W) < 1e-4)


class Survey:
    def __init__(self, board, pcbnew):
        self.b, self.k = board, pcbnew
        self.mm = pcbnew.ToMM
        self.S = _sides(pcbnew)
        self.err = pcbnew.FromMM(0.005)
        self.fps = {}
        self.pads = {"F": [], "B": []}          # (box, pad, ref) with a mask opening on that face
        self.yards = {"F": [], "B": []}         # (box, ref, poly)
        for fp in board.GetFootprints():
            ref = fp.GetReference()
            side = "B" if fp.GetLayer() == pcbnew.B_Cu else "F"
            self.fps[ref] = (fp, side)
            for s, (cu, mask, crt, silk, fab) in self.S.items():
                for pad in fp.Pads():
                    if pad.IsOnLayer(mask):
                        bb = _box(pad.GetBoundingBox(), self.mm)
                        try:
                            ex = self.mm(pad.GetSolderMaskExpansion(mask))
                        except TypeError:
                            ex = self.mm(pad.GetSolderMaskExpansion())
                        if ex > 0:
                            bb = [bb[0] - ex, bb[1] - ex, bb[2] + ex, bb[3] + ex]
                        self.pads[s].append((bb, pad, ref))
            fp.BuildCourtyardCaches()
            cy = fp.GetCourtyard(self.S[side][2])
            if cy.OutlineCount():
                self.yards[side].append((_box(cy.BBox(), self.mm), ref, pcbnew.SHAPE_POLY_SET(cy)))
        self.texts = {"F": [], "B": []}         # (box, whose, the text item) of every visible silkscreen text
        for fp in board.GetFootprints():
            for t in [fp.Reference(), fp.Value()] + [g for g in fp.GraphicalItems() if g.GetClass() == "PCB_TEXT"]:
                for s, (cu, mask, crt, silk, fab) in self.S.items():
                    if t.GetLayer() == silk and t.IsVisible():
                        self.texts[s].append((_box(t.GetBoundingBox(), self.mm), fp.GetReference(), t))
        for d in board.GetDrawings():
            if d.GetClass() == "PCB_TEXT":
                for s, (cu, mask, crt, silk, fab) in self.S.items():
                    if d.GetLayer() == silk:
                        self.texts[s].append((_box(d.GetBoundingBox(), self.mm), None, d))
        self.rows = {}
        self.marked = {"F": [], "B": []}        # (x, y, ref, pad name) of every pad of a part that needs a mark
        for ref in sorted(self.fps):
            r = self.classify(ref)
            if r:
                self.rows[ref] = r
        for ref, r in self.rows.items():
            if r["needs"]:
                fp, side = self.fps[ref]
                for pad in fp.Pads():
                    q = pad.GetPosition()
                    self.marked[side].append((self.mm(q.x), self.mm(q.y), ref, pad.GetNumber()))
        for ref, r in self.rows.items():
            if r["needs"]:
                self.measure(ref, r)

    # ---- which parts need a mark ----
    def classify(self, ref):
        fp, side = self.fps[ref]
        pcbnew, mm = self.k, self.mm
        pads = [p for p in fp.Pads()]
        names = sorted({p.GetNumber() for p in pads if p.GetNumber()})
        if len(names) < 2:
            return None
        name = str(fp.GetFPID().GetLibItemName())
        diode = name.startswith(("D_", "LED_", "CP_")) or (ref.startswith("D") and len(names) == 2)
        if len(names) == 2 and not diode:
            return None
        P = []
        for p in pads:
            bb = _box(p.GetBoundingBox(), mm)
            P.append(((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2, bb[2] - bb[0], bb[3] - bb[1], p.GetNetname(), p.GetNumber()))
        x0, x1 = min(q[0] - q[2] / 2 for q in P), max(q[0] + q[2] / 2 for q in P)
        y0, y1 = min(q[1] - q[3] / 2 for q in P), max(q[1] + q[3] / 2 for q in P)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        turns, same = [], True
        for ang in (90, 180, 270):
            c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
            ok, nets = True, True
            for (x, y, w, h, net, num) in P:
                xr, yr = cx + (x - cx) * c - (y - cy) * s, cy + (x - cx) * s + (y - cy) * c
                wr, hr = (h, w) if ang != 180 else (w, h)
                m = [q for q in P if abs(q[0] - xr) < 0.04 and abs(q[1] - yr) < 0.04 and abs(q[2] - wr) < 0.04 and abs(q[3] - hr) < 0.04]
                if not m:
                    ok = False
                    break
                if m[0][4] != net:
                    nets = False
            if ok:
                turns.append(ang)
                same = same and nets
        one = "1" if "1" in names else ("A1" if "A1" in names else ("K" if "K" in names else names[0]))
        p1 = [q for q in P if q[5] == one]
        r = dict(ref=ref, side=side, footprint=name, value=fp.GetValue(), centre=(cx, cy), turns=turns, pin1=one,
                 p1=(sum(q[0] for q in p1) / len(p1), sum(q[1] for q in p1) / len(p1)), diode=diode, pads=len(names))
        if not turns:
            r["needs"], r["why"] = False, "its pads fit one way only"
        elif same and not diode:
            r["needs"], r["why"] = False, "wired the same either way"
        else:
            r["needs"], r["why"] = True, ""
        return r

    # ---- the geometry ----
    def silk(self, fp, side):
        layer = self.S[side][3]
        ps = self.k.SHAPE_POLY_SET()
        for g in fp.GraphicalItems():
            if g.GetClass() == "PCB_SHAPE" and g.GetLayer() == layer:
                g.TransformShapeToPolygon(ps, layer, 0, self.err, self.k.ERROR_INSIDE)
        return _simplify(ps)

    def plus(self, fp, side):
        """The middle of a "+": two lines of the silkscreen that halve each other."""
        layer = self.S[side][3]
        lines = [(g.GetStart(), g.GetEnd()) for g in fp.GraphicalItems() if g.GetClass() == "PCB_SHAPE" and g.GetLayer() == layer and g.GetShape() == self.k.SHAPE_T_SEGMENT]
        for i, (a, b) in enumerate(lines):
            for c, d in lines[:i]:
                if abs(a.x + b.x - c.x - d.x) + abs(a.y + b.y - c.y - d.y) < 4000 and (b.x - a.x) * (d.x - c.x) + (b.y - a.y) * (d.y - c.y) == 0:
                    return (self.mm((a.x + b.x) // 2), self.mm((a.y + b.y) // 2))
        return None

    def openings(self, side, box, grow=CLIP):
        cu = self.S[side][0]
        mask = self.S[side][1]
        ps = self.k.SHAPE_POLY_SET()
        for (bb, pad, ref) in self.pads[side]:
            if _hit(bb, box, grow + 0.1):
                try:
                    ex = pad.GetSolderMaskExpansion(mask)
                except TypeError:
                    ex = pad.GetSolderMaskExpansion()
                pad.TransformShapeToPolygon(ps, cu, ex + self.k.FromMM(grow), self.err, self.k.ERROR_OUTSIDE)
        return _simplify(ps)

    def bodies(self, side, box, but=None):
        """The courtyards on this face that touch `box`, as one shape (every part's, or all but one's)."""
        ps = self.k.SHAPE_POLY_SET()
        for (bb, ref, poly) in self.yards[side]:
            if ref != but and _hit(bb, box, 0.1):
                ps.BooleanAdd(poly)
        return ps

    def measure(self, ref, r):
        fp, side = self.fps[ref]
        pcbnew, mm = self.k, self.mm
        s0 = self.silk(fp, side)
        r["silk"] = _area(s0)
        if s0.IsEmpty():
            r.update(mark=0.0, seen=0.0, at=None, verdict="NONE")
            return
        box = _box(s0.BBox(), mm)
        vis = pcbnew.SHAPE_POLY_SET(s0)
        op = self.openings(side, box)
        if not op.IsEmpty():
            vis.BooleanSubtract(op)
        cx, cy = r["centre"]
        c = pcbnew.VECTOR2I(pcbnew.FromMM(cx), pcbnew.FromMM(cy))
        worst, seen_worst, where = None, None, None
        hide = self.bodies(side, box, but=ref)
        body = self.body(ref)
        if body is not None:
            hide.BooleanAdd(_rect(pcbnew, body))
        piece = None
        can = self.plus(fp, side) if r["footprint"].startswith("CP_") else None
        for ang in r["turns"]:
            t = pcbnew.SHAPE_POLY_SET(s0)
            t.Rotate(pcbnew.EDA_ANGLE(ang, pcbnew.DEGREES_T), c)
            _inflate(t, pcbnew, 0.06)
            m = pcbnew.SHAPE_POLY_SET(vis)
            m.BooleanSubtract(t)
            a = _area(m)
            seen = pcbnew.SHAPE_POLY_SET(m)
            if not hide.IsEmpty():
                seen.BooleanSubtract(hide)
            sa = _area(seen)
            if worst is None or a < worst:
                worst = a
                if not m.IsEmpty():
                    bb = _box(m.BBox(), mm)
                    where = ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2) if a >= A_MIN else None
                    # the mark's own middle: the largest piece's, not the box of scattered slivers
                    best = None
                    for i in range(m.OutlineCount()):
                        o = m.Outline(i)
                        ob = _box(o.BBox(), mm)
                        oa = abs(o.Area()) / 1e12
                        if best is None or oa > best[0]:
                            best = (oa, ((ob[0] + ob[2]) / 2, (ob[1] + ob[3]) / 2), o)
                    if best and a >= A_MIN:
                        where = best[1]
                        piece = pcbnew.SHAPE_POLY_SET()
                        piece.AddOutline(best[2])
            if seen_worst is None or sa < seen_worst:
                seen_worst = sa
        r["mark"], r["seen"], r["at"] = worst or 0.0, seen_worst or 0.0, where
        if can:                                                       # a can's sign is its "+": its outline's square corners, the larger mark, are at the other end
            where = r["at"] = can
        if r["mark"] < A_MIN or where is None:
            r["verdict"] = "NONE"
            return
        # is it at pin 1 (the cathode), not at one of pin 1's images?
        px, py = r["p1"]
        d1 = math.hypot(where[0] - px, where[1] - py)
        others = []
        for ang in r["turns"]:
            cs, sn = math.cos(math.radians(ang)), math.sin(math.radians(ang))
            others.append(math.hypot(where[0] - (cx + (px - cx) * cs - (py - cy) * sn), where[1] - (cy + (px - cx) * sn + (py - cy) * cs)))
        r["verdict"] = "mark" if d1 <= min(others) + 0.05 else "ELSEWHERE"
        r["d1"] = d1
        # what is printed over it: another part's text, or another part's own drawing
        mb = _box(piece.BBox(), mm)
        over = []
        for (tb, whose, t) in self.texts[side]:
            if _hit(tb, mb, 0.05):
                tp = pcbnew.SHAPE_POLY_SET()                                  # the strokes, not the box round them
                t.TransformShapeToPolygon(tp, self.S[side][3], pcbnew.FromMM(0.05), self.err, pcbnew.ERROR_OUTSIDE)
                tp.BooleanIntersection(piece)
                if _area(tp) > 0.002:
                    over.append((whose or "the board's text", t))
        r["over"] = over
        r["keep"] = [mb]
        crossed = []
        for (bb, rf, poly) in self.yards[side]:
            if rf != ref and _hit(bb, mb, 0.6):
                o = self.silk(self.fps[rf][0], side)
                o.BooleanIntersection(piece)
                if _area(o) > 0.005:
                    crossed.append(rf)
        r["crossed"] = crossed

    def body(self, ref):
        """The part's body as its fabrication drawing has it: (x0, y0, x1, y1) or None."""
        fp, side = self.fps[ref]
        fab = None
        for g in fp.GraphicalItems():
            if g.GetClass() == "PCB_SHAPE" and g.GetLayer() == self.S[side][4]:
                bb = _box(g.GetBoundingBox(), self.mm)
                fab = bb if fab is None else [min(fab[0], bb[0]), min(fab[1], bb[1]), max(fab[2], bb[2]), max(fab[3], bb[3])]
        return fab

    # ---- adding dots ----
    def place_dot(self, ref):
        """The best place for a dot beside this part's pin 1: (x, y, tier) or None. Tier 0 is outside every courtyard,
        1 inside its own part's courtyard but off its body, 2 under a body."""
        r = self.rows[ref]
        fp, side = self.fps[ref]
        pcbnew, mm = self.k, self.mm
        px, py = r["p1"]
        box = [px - REACH - 1, py - REACH - 1, px + REACH + 1, py + REACH + 1]
        op = self.openings(side, box, grow=0.1)
        others = self.bodies(side, box, but=ref)
        own = self.k.SHAPE_POLY_SET()
        for (bb, rf, poly) in self.yards[side]:
            if rf == ref:
                own.BooleanAdd(poly)
        fab = self.body(ref)
        body = _rect(pcbnew, fab) if fab else None
        edge = _box(self.b.GetBoardEdgesBoundingBox(), mm)
        near = [q for q in self.marked[side] if abs(q[0] - px) < REACH + 3 and abs(q[1] - py) < REACH + 3]
        best = None
        n = int(REACH / 0.1)
        for i in range(-n, n + 1):
            for j in range(-n, n + 1):
                x, y = px + i * 0.1, py + j * 0.1
                d = math.hypot(x - px, y - py)
                if d > REACH or d < 0.2:
                    continue
                if x - DOT_R < edge[0] + 0.3 or x + DOT_R > edge[2] - 0.3 or y - DOT_R < edge[1] + 0.3 or y + DOT_R > edge[3] - 0.3:
                    continue
                if any(math.hypot(x - a, y - b_) < 2 * DOT_R + 0.3 for (a, b_) in self.dots[side]):
                    continue
                db = [x - DOT_R, y - DOT_R, x + DOT_R, y + DOT_R]
                if any(whose is None and _hit(tb, db, 0.15) for (tb, whose, t) in self.texts[side]):
                    continue                                   # a connector's label
                # no other marked part's pad nearer than this part's pin 1
                dn = min((math.hypot(x - q[0], y - q[1]), q[2] == ref and q[3] == r["pin1"]) for q in near)
                if not dn[1]:
                    continue
                dot = _disc(pcbnew, x, y, DOT_R)
                t = pcbnew.SHAPE_POLY_SET(dot)
                t.BooleanIntersection(op)
                if not t.IsEmpty():
                    continue
                tier = 0
                t = pcbnew.SHAPE_POLY_SET(dot)
                t.BooleanIntersection(others)
                if not t.IsEmpty():
                    tier = 3
                else:
                    t = pcbnew.SHAPE_POLY_SET(dot)
                    t.BooleanIntersection(own)
                    if not t.IsEmpty():
                        tier = 1
                        if body is not None:
                            t = pcbnew.SHAPE_POLY_SET(dot)
                            t.BooleanIntersection(body)
                            if not t.IsEmpty():
                                tier = 2
                key = (tier, d)
                if best is None or key < best[0]:
                    best = (key, x, y)
        if best is None:
            return None
        return best[1], best[2], best[0][0]


def remove_dots(board, pcbnew):
    n = 0
    for fp in board.GetFootprints():
        for g in list(fp.GraphicalItems()):
            if is_dot(g, pcbnew):
                fp.Delete(g)           # the footprint's own Delete: board.Delete on a footprint's child segfaults
                n += 1                 # in KiCad 10's Python, and Remove corrupts the board once the wrapper is collected
    return n


def add(board, pcbnew, also_hidden=True):
    """A dot at pin 1 of every part that needs a mark and has none left on the silkscreen (and, with also_hidden, of
    every part whose mark is there but under a courtyard, where a dot fits outside every courtyard). Returns the
    survey after it and the list of (ref, x, y, tier) added."""
    remove_dots(board, pcbnew)
    sv = Survey(board, pcbnew)
    sv.dots = {"F": [], "B": []}
    added, none = [], []
    for ref, r in sorted(sv.rows.items()):
        if not r["needs"]:
            continue
        missing = r["verdict"] != "mark" or any(w.startswith("the board") for w, t in r.get("over", ()))
        hidden = r["verdict"] == "mark" and r["seen"] < A_SMALL
        if not (missing or (also_hidden and hidden)):
            continue
        q = sv.place_dot(ref)
        if q is None or (not missing and q[2] > 1):
            if missing:
                none.append(ref)
            continue
        x, y, tier = q
        fp, side = sv.fps[ref]
        g = pcbnew.PCB_SHAPE(fp)
        g.SetShape(pcbnew.SHAPE_T_CIRCLE)
        g.SetLayer(sv.S[side][3])
        g.SetCenter(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
        g.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(x + DOT_R), pcbnew.FromMM(y)))
        g.SetWidth(pcbnew.FromMM(DOT_W))
        g.SetFilled(True)
        fp.Add(g)
        sv.dots[side].append((x, y))
        added.append((ref, x, y, tier))
    return Survey(board, pcbnew), added, none


# ---------------------------------------------------------------------------------------------------------------
# The reference designators: each beside its own part where it covers nothing, or not printed.
TEXT_SIZES = ((1.0, 0.15), (0.8, 0.13))      # height and stroke, mm: the board house's 1 mm, then 0.8
TEXT_GAP = 0.15                              # from the part's courtyard


class _Grid:
    """Boxes by 2 mm cell, for 'does this box touch any of them'."""
    def __init__(self):
        self.c = {}

    def add(self, b, tag=None):
        for i in range(int(math.floor(b[0] / 2)), int(math.floor(b[2] / 2)) + 1):
            for j in range(int(math.floor(b[1] / 2)), int(math.floor(b[3] / 2)) + 1):
                self.c.setdefault((i, j), []).append((b, tag))

    def hit(self, b, grow=0.0, but=None):
        for i in range(int(math.floor((b[0] - grow) / 2)), int(math.floor((b[2] + grow) / 2)) + 1):
            for j in range(int(math.floor((b[1] - grow) / 2)), int(math.floor((b[3] + grow) / 2)) + 1):
                for (q, tag) in self.c.get((i, j), ()):
                    if (but is None or tag != but) and _hit(q, b, grow):
                        return True
        return False


def _seg_box(x1, y1, x2, y2, b, grow):
    """Does the segment pass within `grow` of the box? (Liang-Barsky on the grown box.)"""
    x0, y0, X1, Y1 = b[0] - grow, b[1] - grow, b[2] + grow, b[3] + grow
    dx, dy = x2 - x1, y2 - y1
    t0, t1 = 0.0, 1.0
    for p_, q_ in ((-dx, x1 - x0), (dx, X1 - x1), (-dy, y1 - y0), (dy, Y1 - y1)):
        if p_ == 0:
            if q_ < 0:
                return False
        else:
            t = q_ / p_
            if p_ < 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
    return t0 <= t1


def tidy_texts(board, pcbnew, keep_hidden=()):
    """Every part's reference on the silkscreen put beside its own part where it covers no mask opening, no pin-1 mark
    or dot, no other part's courtyard, no other text and no connector's label; a reference with no such place is not
    printed. The parts that can be fitted turned round choose first, then the other chips, then the rest. Returns
    (shown, hidden) as lists of references."""
    sv = Survey(board, pcbnew)
    mm, MM = pcbnew.ToMM, pcbnew.FromMM
    edge = _box(board.GetBoardEdgesBoundingBox(), mm)
    shown, hidden = [], []
    for side, (cu, mask, crt, silk, fab) in sv.S.items():
        pads, yards, keep, texts = _Grid(), _Grid(), _Grid(), _Grid()
        for (bb, pad, ref) in sv.pads[side]:
            pads.add(bb)
        for (bb, ref, poly) in sv.yards[side]:
            yards.add(bb, ref)
        segs = []
        for ref, (fp, s_) in sv.fps.items():
            if s_ != side:
                continue
            for g in fp.GraphicalItems():         # every filled silkscreen shape is a mark: a triangle, a dot
                if g.GetClass() == "PCB_SHAPE" and g.GetLayer() == silk and (g.IsFilled() if hasattr(g, "IsFilled") else False):
                    keep.add(_box(g.GetBoundingBox(), mm))
            for kb in sv.rows.get(ref, {}).get("keep", ()):
                keep.add(kb)
        for d in board.GetDrawings():
            if d.GetLayer() != silk:
                continue
            if d.GetClass() == "PCB_TEXT":
                texts.add(_box(d.GetBoundingBox(), mm))
            elif d.GetClass() == "PCB_SHAPE":
                if d.GetShape() == pcbnew.SHAPE_T_SEGMENT:
                    a, e = d.GetStart(), d.GetEnd()
                    segs.append((mm(a.x), mm(a.y), mm(e.x), mm(e.y)))
                else:
                    keep.add(_box(d.GetBoundingBox(), mm))

        def free(b, own):
            if b[0] < edge[0] + 0.3 or b[2] > edge[2] - 0.3 or b[1] < edge[1] + 0.3 or b[3] > edge[3] - 0.3:
                return False
            if pads.hit(b, 0.1) or keep.hit(b, 0.15) or texts.hit(b, 0.12) or yards.hit(b, 0.0, but=own):
                return False
            return not any(_seg_box(x1, y1, x2, y2, b, 0.15) for (x1, y1, x2, y2) in segs
                           if min(x1, x2) - 0.2 < b[2] and max(x1, x2) + 0.2 > b[0] and min(y1, y2) - 0.2 < b[3] and max(y1, y2) + 0.2 > b[1])

        def rank(ref):
            r = sv.rows.get(ref)
            if r is not None and r["needs"]:
                return 0
            if r is not None:
                return 1
            return 2 if not ref.startswith(("R", "C")) else 3
        own_box = {ref: bb for (bb, ref, poly) in sv.yards[side]}
        for ref in sorted((r for r, (fp, s_) in sv.fps.items() if s_ == side), key=lambda r: (rank(r), r)):
            fp = sv.fps[ref][0]
            t = fp.Reference()
            if t.GetLayer() != silk:
                continue
            if ref in keep_hidden or ref.startswith("H"):
                t.SetVisible(False)
                continue
            cb = own_box.get(ref)
            if cb is None:
                pb = [_box(p.GetBoundingBox(), mm) for p in fp.Pads()]
                if not pb:
                    t.SetVisible(False)
                    hidden.append(ref)
                    continue
                cb = [min(b[0] for b in pb), min(b[1] for b in pb), max(b[2] for b in pb), max(b[3] for b in pb)]
            cx, cy = (cb[0] + cb[2]) / 2, (cb[1] + cb[3]) / 2
            t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
            t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
            t.SetVisible(True)
            done = False
            for (h, w) in TEXT_SIZES:
                t.SetTextSize(pcbnew.VECTOR2I(MM(h), MM(h)))
                t.SetTextThickness(MM(w))
                for ang in (0, 90):
                    t.SetTextAngle(pcbnew.EDA_ANGLE(ang, pcbnew.DEGREES_T))
                    t.SetPosition(pcbnew.VECTOR2I(MM(cx), MM(cy)))
                    bb = _box(t.GetBoundingBox(), mm)
                    tw, th = bb[2] - bb[0], bb[3] - bb[1]
                    ox, oy = (bb[0] + bb[2]) / 2 - cx, (bb[1] + bb[3]) / 2 - cy       # the box's middle from the anchor
                    cands = []
                    reach_x, reach_y = (cb[2] - cb[0]) / 2 + tw / 2, (cb[3] - cb[1]) / 2 + th / 2
                    for gap in ((TEXT_GAP,) if rank(ref) > 1 else (TEXT_GAP, 0.7, 1.3, 1.9, 2.5)):
                        for k in range(0, int(max(reach_x, reach_y) / 0.4) + 1):
                            for sg in ((0,) if k == 0 else (1, -1)):
                                d = sg * k * 0.4
                                if abs(d) <= reach_x:
                                    cands.append((abs(d) + 3 * gap, cx + d, cb[1] - gap - th / 2))        # above
                                    cands.append((abs(d) + 3 * gap, cx + d, cb[3] + gap + th / 2))        # below
                                if abs(d) <= reach_y:
                                    cands.append((abs(d) + 3 * gap, cb[0] - gap - tw / 2, cy + d))        # left
                                    cands.append((abs(d) + 3 * gap, cb[2] + gap + tw / 2, cy + d))        # right
                    for (_, x, y) in sorted(cands, key=lambda c: c[0]):
                        b = [x - tw / 2, y - th / 2, x + tw / 2, y + th / 2]
                        if free(b, ref):
                            t.SetPosition(pcbnew.VECTOR2I(MM(x - ox), MM(y - oy)))
                            texts.add(b)
                            done = True
                            break
                    if done:
                        break
                if done:
                    break
            if done:
                shown.append(ref)
            else:
                t.SetTextSize(pcbnew.VECTOR2I(MM(1.0), MM(1.0)))
                t.SetTextThickness(MM(0.15))
                t.SetTextAngle(pcbnew.EDA_ANGLE(0, pcbnew.DEGREES_T))
                t.SetPosition(pcbnew.VECTOR2I(MM(cx), MM(cy)))
                t.SetVisible(False)
                hidden.append(ref)
    return shown, hidden


def silkscreen(board, pcbnew, keep_hidden=()):
    """The whole pass, after the connectors' labels are on: dots where the pin-1 marks need them, then every
    reference beside its part or not printed. Returns a line for the log."""
    sv, added, none = add(board, pcbnew)
    shown, hidden = tidy_texts(board, pcbnew, keep_hidden=keep_hidden)
    return ("silkscreen: %d parts fit their pads turned round; %d dots added at pin 1 (%d with no room); "
            "%d references printed beside their parts, %d not printed (no place clear of pads, marks and other text)"
            % (sum(1 for r in sv.rows.values() if r["needs"]), len(added), len(none), len(shown), len(hidden)))
