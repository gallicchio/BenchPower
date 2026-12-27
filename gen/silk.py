"""The silkscreen: what every connector is for and what it stands, a name beside every header pin, the parts' references where there is room
beside their own part, and on the back a short manual.

Every text is placed only where it is free: not on a pad, a hole, another text or a part's body. A row of like connectors has its names all
in the same place relative to the connector: the search looks for one offset that is free at every one of them. What cannot be placed is
reported, and gen/board.py fails on it; a reference that finds no place goes to the fabrication layer instead. JLCPCB prints no line
under 0.15 mm and nothing legible under 0.8 mm, so nothing here is smaller. After gps-gh-adapters' gen/silk.py (Jason's guide, silkscreen/).
"""
import math, os, re
import pcbnew
import floorplan as FP, pin_marks

STROKE, TEXT_H, EDGE, PAD_GAP, GAP = 0.15, 0.8, 0.25, 0.15, 0.1
TOP, BOT = pcbnew.F_SilkS, pcbnew.B_SilkS
URL = "https://github.com/gallicchio/BenchPower"
SMALL = re.compile(r"^(R|C|L|FB)_\d")                                                    # library passives: their two dashes say nothing


def mm(v):
    return pcbnew.FromMM(float(v))


class Silk:
    def __init__(self, board, P, B):
        self.board, self.P, self.B = board, P, B
        self.cells = {TOP: {}, BOT: {}}                                                  # a 2 mm grid of the boxes that are taken
        self.problems, self.n = [], 0

    # ---- what is taken
    def box(self, bb, grow=0.0):
        x0, y0 = self.B(pcbnew.VECTOR2I(bb.GetX(), bb.GetY())); x1, y1 = self.B(pcbnew.VECTOR2I(bb.GetRight(), bb.GetBottom()))
        return x0 - grow, y0 - grow, x1 + grow, y1 + grow

    def take(self, layer, r, what):
        for i in range(int(r[0] // 2), int(r[2] // 2) + 1):
            for j in range(int(r[1] // 2), int(r[3] // 2) + 1):
                self.cells[layer].setdefault((i, j), []).append((*r, what))

    def why(self, layer, r):
        """What stands in the way of the rectangle, or None."""
        if r[0] < EDGE or r[1] < EDGE or r[2] > FP.W - EDGE or r[3] > FP.H - EDGE:
            return "the edge"
        for i in range(int(r[0] // 2), int(r[2] // 2) + 1):
            for j in range(int(r[1] // 2), int(r[3] // 2) + 1):
                for b in self.cells[layer].get((i, j), ()):
                    if r[0] < b[2] and b[0] < r[2] and r[1] < b[3] and b[1] < r[3]:
                        return b[4]
        return None

    def obstacles(self, fps):
        for ref, fp in fps.items():
            for pad in fp.Pads():
                r = self.box(pad.GetBoundingBox(), PAD_GAP)
                if pad.IsOnLayer(pcbnew.F_Mask) or pad.GetDrillSize().x:
                    self.take(TOP, r, ref + " pad")
                if pad.GetDrillSize().x and pad.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
                    self.take(BOT, r, ref + " pad")
            bb = None
            for it in fp.GraphicalItems():
                if it.GetLayer() == pcbnew.F_Fab and it.GetClass() == "PCB_SHAPE":
                    b = it.GetBoundingBox()
                    bb = b if bb is None else (bb.Merge(b), bb)[1]
            if bb is not None:
                self.take(TOP, self.box(bb), ref + " body")
            name = fp.GetFPIDAsString().split(":")[-1]
            for it in list(fp.GraphicalItems()):
                if it.GetLayer() not in (TOP, BOT) or it.GetClass() == "PCB_TEXT":
                    continue
                if SMALL.match(name):
                    fp.Remove(it); continue
                if not it.IsSolidFill() and pcbnew.ToMM(it.GetWidth()) < STROKE:
                    it.SetWidth(mm(STROKE))
                self.take(it.GetLayer(), self.box(it.GetBoundingBox(), 0.3 if ref[0] in "DU" else GAP), ref + " outline")       # a cathode's bar, a pin 1

    # ---- texts
    def make(self, text, x, y, h, bottom=False, angle=0, justify="center", stroke=None):
        t = pcbnew.PCB_TEXT(self.board); t.SetText(text); t.SetLayer(BOT if bottom else TOP); t.SetBold(False); t.SetItalic(False)
        t.SetTextSize(pcbnew.VECTOR2I(mm(h), mm(h))); t.SetTextThickness(mm(stroke or max(STROKE, 0.15 * h)))
        t.SetHorizJustify({"left": pcbnew.GR_TEXT_H_ALIGN_LEFT, "right": pcbnew.GR_TEXT_H_ALIGN_RIGHT, "center": pcbnew.GR_TEXT_H_ALIGN_CENTER}[justify])
        t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER); t.SetMirrored(bottom); t.SetTextAngleDegrees(angle); t.SetPosition(self.P(x, y))
        return t

    def extent(self, t):
        return self.box(t.GetEffectiveTextShape().BBox())

    def commit(self, t, what):
        r = self.extent(t)
        self.board.Add(t); self.take(t.GetLayer(), (r[0] - GAP, r[1] - GAP, r[2] + GAP, r[3] + GAP), what); self.n += 1
        return r

    def label(self, text, x, y, h=TEXT_H, bottom=False, angle=0, justify="center"):
        t = self.make(text, x, y, h, bottom, angle, justify)
        w = self.why(BOT if bottom else TOP, self.extent(t))
        if w:
            self.problems.append("%r at (%.1f, %.1f): over %s" % (text, x, y, w)); return None
        return self.commit(t, "label " + text)

    def line(self, x0, x1, y, w=0.2, level=True):
        """A level line from x0 to x1 at y (or an upright one from y0 to y1 at x), broken where something stands."""
        n, runs = int((x1 - x0) / 0.25), []
        turn = (lambda a, b, c, d: (a, b, c, d)) if level else (lambda a, b, c, d: (b, a, d, c))
        for k in range(n):
            a = x0 + 0.25 * k
            if self.why(TOP, turn(a, y - w / 2, a + 0.25, y + w / 2)) is None:
                if runs and abs(runs[-1][1] - a) < 1e-6:
                    runs[-1][1] = a + 0.25
                else:
                    runs.append([a, a + 0.25])
        for a, b in runs:
            if b - a >= 1.0:
                g = pcbnew.PCB_SHAPE(self.board, pcbnew.SHAPE_T_SEGMENT); g.SetLayer(TOP); g.SetWidth(mm(w)); g.SetStart(self.P(*turn(a + w / 2, y, 0, 0)[:2])); g.SetEnd(self.P(*turn(b - w / 2, y, 0, 0)[:2])); self.board.Add(g)
                self.take(TOP, turn(a, y - w / 2 - GAP, b, y + w / 2 + GAP), "a line")

    def row(self, texts, anchors, window, h=TEXT_H, angle=0, prefer=(0, 0), step=0.25, bottom=False, sizes=()):
        """One text for each anchor, all at the same offset from it: the free offset nearest to `prefer` inside window (x0, y0, x1, y1)."""
        x0, y0, x1, y1 = window
        spots = [(x0 + step * i, y0 + step * j) for i in range(int((x1 - x0) / step) + 1) for j in range(int((y1 - y0) / step) + 1)]
        spots.sort(key=lambda s: math.hypot(s[0] - prefer[0], s[1] - prefer[1]))
        for size in (h, *sizes):
            ts = [self.make(t, *a, size, bottom, angle) for t, a in zip(texts, anchors)]
            ex = [self.extent(t) for t in ts]
            for dx, dy in spots:
                if all(self.why(BOT if bottom else TOP, (e[0] + dx, e[1] + dy, e[2] + dx, e[3] + dy)) is None for e in ex):
                    for t, a, s in zip(ts, anchors, texts):
                        t.SetPosition(self.P(a[0] + dx, a[1] + dy)); self.commit(t, "label " + s)
                    return dx, dy, size
        near = [self.why(TOP, (e[0] + prefer[0], e[1] + prefer[1], e[2] + prefer[0], e[3] + prefer[1])) for e in ex]
        self.problems.append("no one place beside every one of %s (at the preferred one: %s)" % (", ".join(map(repr, texts)), near))
        return None


def references(s, fps):
    """Each part's reference beside the part, if there is room and no other part is nearer; the rest to the fabrication layer."""
    shown = 0
    boxes = {}
    for ref, fp in fps.items():
        bb = fp.GetCourtyard(pcbnew.F_CrtYd).BBox(); boxes[ref] = s.box(bb)
    def rank(ref):
        return (0 if ref[0] in "UQJYXS" else 1 if ref[0] in "DL" else 2, len(ref), ref)
    grid = {}
    for ref, b in boxes.items():
        for i in range(int(b[0] // 4), int(b[2] // 4) + 1):
            for j in range(int(b[1] // 4), int(b[3] // 4) + 1):
                grid.setdefault((i, j), set()).add(ref)
    def gap(a, b):
        return math.hypot(max(a[0] - b[2], b[0] - a[2], 0), max(a[1] - b[3], b[1] - a[3], 0))
    for ref in sorted(fps, key=rank):
        t = fps[ref].Reference()
        t.SetLayer(pcbnew.F_Fab); t.SetVisible(True); t.SetTextSize(pcbnew.VECTOR2I(mm(0.5), mm(0.5))); t.SetTextThickness(mm(0.08))
        t.SetPosition(fps[ref].GetPosition())
        if ref[0] in "HJ":
            continue
        x0, y0, x1, y1 = boxes[ref]; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        done = False
        for ang in (0, 90):
            m = s.make(ref, 0, 0, TEXT_H, angle=ang); e = s.extent(m); w, h = e[2] - e[0], e[3] - e[1]
            ox, oy = (e[0] + e[2]) / 2, (e[1] + e[3]) / 2
            for x, y in ((cx, y0 - h / 2 - 0.1), (cx, y1 + h / 2 + 0.1), (x0 - w / 2 - 0.1, cy), (x1 + w / 2 + 0.1, cy), (x0 + w / 2, y0 - h / 2 - 0.1), (x1 - w / 2, y0 - h / 2 - 0.1), (x0 + w / 2, y1 + h / 2 + 0.1), (x1 - w / 2, y1 + h / 2 + 0.1)):
                r = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
                if s.why(TOP, r):
                    continue
                own = gap(r, boxes[ref])
                near = {o for i in range(int((r[0] - 1) // 4), int((r[2] + 1) // 4) + 1) for j in range(int((r[1] - 1) // 4), int((r[3] + 1) // 4) + 1) for o in grid.get((i, j), ())}
                if any(o != ref and gap(r, boxes[o]) < own + 0.15 for o in near):
                    continue
                t.SetLayer(TOP); t.SetTextSize(pcbnew.VECTOR2I(mm(TEXT_H), mm(TEXT_H))); t.SetTextThickness(mm(STROKE)); t.SetKeepUpright(False)
                t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER); t.SetTextAngleDegrees(ang); t.SetPosition(s.P(x - ox, y - oy))
                s.take(TOP, (r[0] - GAP, r[1] - GAP, r[2] + GAP, r[3] + GAP), "reference " + ref)
                shown += 1; done = True
                break
            if done:
                break
    return shown


def under_shells(board, P, B, fps, s):
    """Ink under each USB-C socket. Its grounded steel shell lies on the mask, and under its front edge run the port's own power (20 V at USB 5 to 8), whose two pairs of pins
    are joined there, and D-. Mask alone is paint: the ink is a second layer. In the socket's frame: from the pads' openings to 0.4 mm past the copper, clear of the two pegs."""
    n = 0
    for ref, fp in fps.items():
        if "TYPE-C-31-M-12" not in fp.GetFPIDAsString():
            continue
        a = math.radians(fp.GetOrientationDegrees()); cx, cy = B(fp.GetPosition())
        at = lambda x, y: P(cx + x * math.cos(a) + y * math.sin(a), cy - x * math.sin(a) + y * math.cos(a))      # noqa: E731, B023
        ink = pcbnew.SHAPE_POLY_SET(); ink.NewOutline()
        for x, y in ((-3.0, -3.16), (3.0, -3.16), (3.0, -2.2), (-3.0, -2.2)):
            ink.Append(at(x, y))
        for p in fp.Pads():
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                hole = pcbnew.SHAPE_POLY_SET(); hole.NewOutline(); r = pcbnew.ToMM(p.GetDrillSize().x) / 2 + 0.15; q = B(p.GetPosition())
                for k in range(32):
                    hole.Append(P(q[0] + r * math.cos(k * math.pi / 16), q[1] + r * math.sin(k * math.pi / 16)))
                ink.BooleanSubtract(hole)
        ink.Fracture()
        g = pcbnew.PCB_SHAPE(board); g.SetShape(pcbnew.SHAPE_T_POLY); g.SetPolyShape(ink); g.SetLayer(TOP); g.SetFilled(True); g.SetWidth(0)
        board.Add(g); s.take(TOP, s.box(g.GetBoundingBox()), ref + " ink"); n += 1
    assert n == 5, "%d USB-C sockets" % n


def draw(board, P, B, fps, where, date):
    s = Silk(board, P, B)
    for fp in fps.values():                                                              # off the silkscreen until each has found its place
        fp.Reference().SetLayer(pcbnew.F_Fab); fp.Value().SetLayer(pcbnew.F_Fab)
    s.obstacles(fps)
    for f in board.GetFootprints():                                                      # the mounting holes are no parts of the circuit; a screw's head covers 6 mm
        if f.GetReference() not in fps:
            for layer in (TOP, BOT):
                s.take(layer, s.box(f.Pads()[0].GetBoundingBox(), 1.5), f.GetReference() + " screw")
    for x, y in FP.FIDUCIALS:
        s.take(TOP, (x - 1.3, y - 1.3, x + 1.3, y + 1.3), "a fiducial")
    under_shells(board, P, B, fps, s)
    _, dots, none = pin_marks.add(board, pcbnew)
    for ref, x, y, _ in dots:
        s.take(TOP, (x - 50 - 0.4, y - 30 - 0.4, x - 50 + 0.4, y - 30 + 0.4), ref + " pin 1")
    s.problems += ["no room for a mark at pin 1 of " + r for r in none]
    at = lambda ref: where[ref][:2]                                                      # noqa: E731
    pin = {(r, p.GetNumber()): B(p.GetPosition()) for r in fps if r[0] == "J" for p in fps[r].Pads()}

    # the pins of every header first: nothing may take their places
    for ref, first in (("J600", 1), ("J601", 9)):
        s.row([str(first + k) for k in range(8)], [pin[ref, str(2 * k + 1)] for k in range(8)], (-3.2, -0.2, -1.6, 0.2), 1.0, prefer=(-2.0, 0))
        s.row(["G"] * 8, [pin[ref, str(2 * k + 2)] for k in range(8)], (1.6, -0.2, 3.2, 0.2), 1.0, prefer=(2.0, 0))
    s.row([str(k + 1) for k in range(8)], [pin["J700", str(2 * k + 1)] for k in range(8)], (-3.2, -0.2, -1.6, 0.2), 1.0, prefer=(-2.0, 0))
    s.row([str(k + 1) for k in range(8)], [pin["J700", str(2 * k + 2)] for k in range(8)], (1.6, -0.2, 3.2, 0.2), 1.0, prefer=(2.0, 0))
    def pins(rows, names, window, prefer):
        """The pins' names of several like connectors, one offset for all: rows of references, names from pin 1."""
        s.row([n for _ in rows for n in names], [pin[r, str(k + 1)] for r in rows for k in range(len(names))], window, prefer=prefer, step=0.1)
    swd, uart, qw = ["J350", "J400", "J300"], ["J351", "J401"], ["J720", "J721"]
    pins(swd, ["CLK", "G", "IO"], (1.4, -0.1, 4.5, 0.1), (2.0, 0))
    pins(uart, ["TX", "G", "RX"], (1.4, -0.1, 4.5, 0.1), (2.0, 0))
    pins(["J301"], ["RX", "G", "TX"], (1.4, -0.1, 4.5, 0.1), (2.0, 0))
    pins(qw, ["G", "3V3", "SDA", "SCL"], (1.4, -0.1, 4.8, 0.1), (2.2, 0))
    for sign, p in (("+", "1"), ("-", "2")):
        s.row([sign] * 4, [pin["J3%d01" % n, p] for n in range(1, 5)], (-8.5, -1.5, -3.5, 1.5), 1.6, prefer=(-6.2, 0))
        for n in range(1, 5):                                                             # so that no name ends in a sign
            x, y = pin["J3%d01" % n, p]; s.take(TOP, (x - 10, y - 1.2, x - 4, y + 1.2), "the terminal's sign")
    s.label("+", *[a + b for a, b in zip(pin["J200", "2"], (0, 8.6))], 2.0) if s.why(TOP, (pin["J200", "2"][0] - 1, pin["J200", "2"][1] + 7.6, pin["J200", "2"][0] + 1, pin["J200", "2"][1] + 9.6)) is None else None

    # the connectors' names and what they stand
    P4 = range(1, 5)
    s.row(["USB %d" % n for n in P4], [at("J1%d00" % n) for n in P4], (-8, -14, 14, 2), 1.5, prefer=(3.5, -4), sizes=(1.3, 1.1, 1.0))
    s.row(["USB %d" % (n + 4) for n in P4], [at("J1%d00" % (n + 4)) for n in P4], (-8, -16, 8, -4), 1.5, prefer=(0, -6), sizes=(1.3, 1.1, 1.0))
    s.row(["5V 2A"] * 4, [at("J1%d00" % n) for n in P4], (-8, -14, 14, 2), 1.0, prefer=(3.5, -2.5), sizes=(0.8,))
    s.row(["5V 3A / SUP%d 20V" % n for n in P4], [at("J1%d00" % (n + 4)) for n in P4], (-9, -16, 9, -4), 1.0, prefer=(0, -5), sizes=(0.8,))
    s.row(["OUT %d" % n for n in range(1, 9)], [at("J2%d00" % n) for n in range(1, 9)], (-7, 3, 7, 14), 1.5, prefer=(0, 5.5), sizes=(1.3, 1.1, 1.0))
    s.row(["12V 3A"] * 8, [at("J2%d00" % n) for n in range(1, 9)], (-7, 3, 7, 14), 1.0, prefer=(0, 7.5), sizes=(0.8,))
    # each supply's name beside its screw terminal, as the commands have it, and a line between one supply and the next
    s.row(["SUP%d" % n for n in P4], [pin["J3%d01" % n, "1"] for n in P4], (-14, -7, -7, 2), 1.8, prefer=(-10.3, -2.5), sizes=(1.5, 1.3))
    s.row(["0.8-20V 5A 60W"] * 4, [at("J3%d00" % n) for n in P4], (-24, -4, 4, 4.9), 1.0, prefer=(-12, 4), sizes=(0.8,))
    for n in range(1, 4):
        s.line(174.0, 199.4, 8.0 + 25.0 * n)
    x, y = at("J200")
    s.row(["12V IN 20A"], [(x, y)], (-16, 2, 16, 16), 1.8, prefer=(0, 8), sizes=(1.5, 1.2))
    s.row(["TO PC"], [at("J100")], (-2, -9, 12, 9), 1.5, prefer=(4, 6.5), sizes=(1.2,))
    s.row(["ISOLATED"], [at("U100")], (-9, -10, 9, 10), 1.2, prefer=(0, 7), sizes=(1.0,))
    s.row(["PROBE 1 3.3V", "PROBE 2 3.3V"], [at("J350"), at("J400")], (0, -7, 26, 14), 1.3, prefer=(6, 5), sizes=(1.1, 1.0))
    s.row(["SWD"] * 3, [at(r) for r in swd], (0, -6, 12, 6), 1.0, prefer=(4, -3), sizes=(0.8,))
    s.row(["UART"] * 3, [at(r) for r in uart + ["J301"]], (0, -6, 12, 6), 1.0, prefer=(4, -3), sizes=(0.8,))
    s.row(["CONTROLLER"], [at("J300")], (0, -8, 24, 14), 1.0, prefer=(8, 4), sizes=(0.8,))
    s.row(["QWIIC 1", "QWIIC 2"], [at("J720"), at("J721")], (-2, -5, 4, -3), 1.0, prefer=(1, -4), sizes=(0.9, 0.8), step=0.1)
    s.row(["VOLTS IN 1-8", "VOLTS IN 9-16"], [pin["J600", "1"], pin["J601", "1"]], (-9, -9, 9, 24), 1.2, prefer=(1.3, -3), sizes=(1.0,))
    s.row(["35V MAX"] * 2, [pin["J600", "1"], pin["J601", "1"]], (-9, -9, 9, 24), 1.0, prefer=(1.3, 20))
    s.row(["CONTACTS"], [pin["J700", "1"]], (-9, -9, 9, 24), 1.2, prefer=(1.3, -3), sizes=(1.0,))
    s.row(["60V 0.8A"], [pin["J700", "1"]], (-9, -9, 9, 24), 1.0, prefer=(1.3, 20))
    s.row(["ALL OFF"], [at("SW302")], (-9, -8, 9, 8), 1.5, prefer=(0, 4), sizes=(1.2, 1.0))
    x0, y0, x1, y1 = s.box(fps["SW302"].GetCourtyard(pcbnew.F_CrtYd).BBox(), 0.45)          # a frame round the one that matters
    for a, b, c, level in ((x0, x1, y0, True), (x0, x1, y1, True), (y0, y1, x0, False), (y0, y1, x1, False)):
        s.line(a, b, c, 0.3, level)
    s.row(["RESET"], [at("SW301")], (-7, -7, 7, 7), 1.0, prefer=(0, 4), sizes=(0.8,))
    s.row(["BOOT"], [at("SW300")], (-7, -7, 7, 7), 1.0, prefer=(0, 4), sizes=(0.8,))

    # the board's name, in the free ground left of the USB-A ports' hub
    s.row(["BenchPower"], [(38, 100)], (-12, -20, 14, 6), 3.0, prefer=(0, -12), sizes=(2.5, 2.0))
    s.row(["Jason Gallicchio and Claude"], [(38, 100)], (-14, -20, 16, 6), 1.1, prefer=(0, -8.5), sizes=(1.0, 0.8))
    s.row([date + "   rev A"], [(38, 100)], (-14, -20, 16, 6), 1.1, prefer=(0, -6.5), sizes=(1.0, 0.8))
    s.row([URL.split("//")[1]], [(38, 100)], (-16, -20, 18, 6), 1.0, prefer=(0, -4.5), sizes=(0.8,))
    shown = references(s, fps)
    back(s)
    return s, shown


BACK = [
    ("BenchPower", 3.0, ["An isolated USB hub and power unit, for bringing up boards with nobody in the room.", "It appears at the PC as a serial port. Send  *IDN?  and it says who it is."]),
    ("Cables", 1.6, ["12 V, up to 20 A, into the yellow XT60: its + is marked on the front.", "One USB cable from TO PC to a port of the PC itself, not to another hub.",
                     "Ground of everything here is one ground. The PC's is not joined to it.", "Barrel jacks: 5.5 x 2.1 mm, centre positive."]),
    ("What each gives", 1.6, ["USB 1-4: 5 V, up to 2 A.  USB 5-8: 5 V, up to 3 A, or a supply's voltage: 5 from SUP1, 6 from SUP2, 7 from SUP3, 8 from SUP4.",
                              "OUT 1-8: 12 V, up to 3 A each, 8 A in all.", "SUP1 to SUP4: 0.8 to 20 V, up to 5 A and 60 W each.", "Volts in: +-35 V against ground, 1 Mohm.", "Contacts: a floating pair each, 60 V, 0.8 A."]),
    ("Commands", 1.6, [":PORT 3 ON      :PORT 3 OFF      :PORT:CYCLe 3      :PORT:LIMit 3,0.5", ":OUTPut 1 ON      :OUTPut:LIMit 1,2.5",
                       ":SUPPly:VOLTage 2,3.3      :SUPPly:CURRent 2,0.25      :SUPPly 2 ON", ":MEASure? USB3      :MEASure:INput? 5      :CONTact 4 CLOSE", ":OFF      :SYSTem:ERRor?      *RST"]),
    ("Lights", 1.6, ["Green: on.  Dark: off.  Yellow: off, still live.", "Blue: a supply holding its current.", "Red: it switched itself off. Ask  :PORT? 3  why.", "White, blinking: found by  :LIGHt:FIND USB3"]),
    ("ALL OFF", 1.6, ["The button, one wire to every switch, works without the firmware.", "The outputs hold when the PC goes away, unless  :HOST:LOST DROP  was sent."]),
]


def back(s):
    """The manual, read from the back: one column behind the supplies, where no pin comes through. Mirrored, so that its left edge is right as
    seen from the front."""
    import textwrap
    x, y = 183.0, 19.0
    for title, h, lines in BACK:
        y += h * 0.8
        s.label(title, x, y, h, True, 0, "left"); y += h * 0.6 + 1.5
        for t in lines:
            for k, piece in enumerate(textwrap.wrap(t, 52, break_on_hyphens=False) if "      " not in t else t.split("      ")):
                s.label(piece, x - (1.5 if k and "      " not in t else 0), y, 1.2, True, 0, "left"); y += 2.0
            y += 0.4
        y += 1.4
    q = pcbnew.PCB_BARCODE(s.board); q.SetKind(pcbnew.BARCODE_T_QR_CODE); q.SetText(URL); q.SetLayer(TOP); q.SetWidth(mm(16)); q.SetHeight(mm(16)); q.SetErrorCorrection(pcbnew.BARCODE_ECC_T_M)
    q.SetShowText(False); q.SetIsKnockout(True); q.SetMargin(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
    vias = [s.B(t.GetPosition()) for t in s.board.GetTracks() if t.GetClass() == "PCB_VIA"]
    spots = [(14.0 + 0.5 * i, 12.0 + 0.5 * j) for j in range(240) for i in range(200)]
    for px, py in sorted(spots, key=lambda c: sum(abs(x - c[0]) < 9.9 and abs(y - c[1]) < 9.9 for x, y in vias)):          # over as few vias as can be
        if s.why(BOT, (px - 12.5, py - 10.2, px + 12.5, py + 14)) is None:
            q.SetPosition(s.P(px, py)); q.AssembleBarcode(); q.Flip(s.P(px, py), pcbnew.FLIP_DIRECTION_LEFT_RIGHT); s.board.Add(q); s.take(BOT, s.box(q.GetBoundingBox(), 0.3), "QR code")
            for k, t in enumerate((os.path.dirname(URL).split("//")[1] + "/", os.path.basename(URL))):
                s.label(t, px, py + 10.9 + 2.0 * k, 1.2, True)
            break
    else:
        s.problems.append("the back: no room for the QR code")
