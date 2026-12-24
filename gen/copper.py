"""The copper laid by plan, before any router: planes, power pours, a filled via in every plane pad, the RP2354As'
regulator copper, the programmable supplies' lanes to the USB-C ports; and the routes kept from the router."""
import collections, json, math, os, re
import floorplan as FP, joints, stack
HERE = os.path.dirname(os.path.abspath(__file__))
E = 0.5                                                                      # planes end this far inside the board's edge
W, H = FP.W, FP.H
# the PC's side: its copper stays inside this, and everything else 5.1 mm outside what is really there
PC_AREA = [(0.5, 42.6), (18.9, 42.6), (18.9, 53.4), (0.5, 53.4)]
PC_HOLE = [(0.0, 37.45), (24.0, 37.45), (24.0, 58.55), (0.0, 58.55)]         # no plane of the bench's side in here
AREA_5V = [(13.5, 107.2), (181.5, 107.2), (181.5, H - E), (13.5, H - E)]
AREA_3V3 = [(E, 38.0), (119.0, 38.0), (119.0, 78.0), (139.2, 78.0), (139.2, 106.7), (13.0, 106.7), (13.0, H - E), (E, H - E)]     # with the strip of sockets at the left
# net -> its region on In3; the first to hold a point owns it
REGIONS = [("5V", AREA_5V), ("3V3", AREA_3V3), ("12V", [(E, E), (W - E, E), (W - E, H - E), (181.7, H - E), (181.7, 106.95), (119.2, 106.95), (119.2, 37.4), (E, 37.4)])]


def inside(x, y, poly):
    hit = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            hit = not hit
    return hit


def deep(x, y, poly, m=0.6):
    return all(inside(x + dx, y + dy, poly) for dx in (-m, m) for dy in (-m, m))


def plane_at(net, x, y):
    """Is there a plane of this net under this point?"""
    if net == "PC_GND":
        return deep(x, y, PC_AREA, 0.3)
    if deep(x, y, PC_HOLE, -0.6) or inside(x, y, PC_HOLE):
        return False
    if net == "GND":
        return True
    for n, poly in REGIONS:
        if inside(x, y, poly):
            return n == net and deep(x, y, poly)
    return False


def hull(pts):
    pts = sorted(set(pts))
    def half(ps):
        h = []
        for p in ps:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(p)
        return h
    a, b = half(pts), half(pts[::-1])
    return a[:-1] + b[:-1]


def area(p):
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(p, p[1:] + p[:1]))) / 2


def to_line(x, y, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0, min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(x - a[0] - t * dx, y - a[1] - t * dy)


# ---- vias in pads -------------------------------------------------------------------------------------------------------
class Vias:
    """Places vias and refuses one that would come too near another net's pad or another hole."""
    def __init__(self, cu, pads):
        self.cu, self.pads, self.at = cu, pads, []
        self.grid = collections.defaultdict(list)
        for p in pads:
            for i in range(int((p[3] - p[5] / 2 - 1) // 2), int((p[3] + p[5] / 2 + 1) // 2) + 1):
                for j in range(int((p[4] - p[6] / 2 - 1) // 2), int((p[4] + p[6] / 2 + 1) // 2) + 1):
                    self.grid[i, j].append(p)

    def free(self, net, x, y, size, gap=0.13):
        r = size[0] / 2
        for q in self.grid[int(x // 2), int(y // 2)]:
            dx, dy = max(0, abs(x - q[3]) - q[5] / 2), max(0, abs(y - q[4]) - q[6] / 2)
            if q[2] != net and math.hypot(dx, dy) < r + gap:
                return False
            if q[7] and math.hypot(x - q[3], y - q[4]) < (size[1] + q[7]) / 2 + 0.27:
                return False
        if any(n != net and to_line(x, y, a, b) < r + w / 2 + gap for n, a, b, w in self.cu.laid.get((int(x // 2), int(y // 2)), ())):
            return False
        return all(math.hypot(x - a, y - b) >= max((size[1] + d) / 2 + 0.27, (r + s / 2 + gap) if n != net else 0) for n, a, b, s, d in self.at if abs(a - x) < 2 and abs(b - y) < 2)

    def put(self, net, x, y, size, gap=0.13):
        if not self.free(net, x, y, size, gap):
            return False
        self.at.append((net, x, y, *size)); self.cu.via(net, round(x, 3), round(y, 3), size)
        return True


SHOVE = {"3V3", "5V", "12V", "GND", "PC_GND"}                                # nets with a plane


def pad_vias(v, pads):
    """One filled and capped via in every surface pad of a net whose plane runs under it; a grid of them in the big ones."""
    missed = []
    for ref, num, net, x, y, w, h, drill, tht in pads:
        if (ref, str(num)) in MEASURED or tht or net not in SHOVE or not plane_at(net, x, y) or min(w, h) < 0.24:
            continue
        size = stack.VIA if min(w, h) >= 0.45 else stack.VIA_FINE
        pitch = 0.85
        nx, ny = max(1, int((w - 0.25) // pitch)), max(1, int((h - 0.25) // pitch))
        nx, ny = min(nx, 4), min(ny, 4)
        ok = 0
        if min(w, h) < 0.45 and max(w, h) > 2.0 and net in ("5V", "12V"):     # a fuse's input bar carries 3 A: three fine ones in a row
            ok = sum(v.put(net, x + (t if w > h else 0), y + (0 if w > h else t), stack.VIA_FINE) for t in (-0.8, 0, 0.8))
            if ok:
                continue
        for i in range(nx):
            for j in range(ny):
                ok += v.put(net, x + (i - (nx - 1) / 2) * pitch, y + (j - (ny - 1) / 2) * pitch, size)
        if not ok:                                                            # crowded: the fine via, in the middle or towards either end
            long = (1, 0) if w >= h else (0, 1)
            ok = any(v.put(net, x + long[0] * t, y + long[1] * t, stack.VIA_FINE) for t in (0, -0.15, 0.15, -0.3, 0.3) if abs(t) <= max(w, h) / 2 - 0.1)
        if not ok:
            missed.append("%s.%s" % (ref, num))
    return missed


# ---- power pours --------------------------------------------------------------------------------------------------------
# nets that carry amperes, as patterns: a pour over the hull of their pads within one block, on these layers
OUTER = ["F.Cu"]
THICK = ["F.Cu", "In2.Cu", "B.Cu"]
POURS = [("VBSW#", OUTER), ("VBUS#", OUTER), ("P#_SW", OUTER), ("OUT#", OUTER), ("S#_SW1", OUTER), ("S#_SW2", OUTER), ("S#_VO", OUTER), ("S#_SN", OUTER), ("SW_5V", OUTER), ("5V_L", OUTER), ("SW_3V3", OUTER),
         ("12V_XT", THICK), ("12V_IN", THICK), ("12V_MID", THICK), ("12V_SW", THICK)]
# how far a pour reaches past its pads, where the current asks for more than 0.25 mm
WIDER = {"SW_#V": 0.8, "VBUS#": 0.5, "S#_VO": 0.5, "#V_L": 0.6}
# pins that only sense or drive: left out of the hull, joined by a track
THIN = {("U200", None), ("R202", None), ("C202", None), ("C201", None), ("C200", None), ("U201", None), ("U230", None), ("R233", None), ("C241", None), ("D202", None)} \
    | {("R3%d09" % n, None) for n in range(1, 5)}                               # the snubber: its own strip from the coil's pad, so that SW2's pour does not spread round the compensation


def power_pours(cu, pads):
    byn = collections.defaultdict(list)
    for p in pads:
        byn[p[2]].append(p)
    todo = []
    for pat, layers in POURS:
        rx = re.compile("^" + pat.replace("#", r"\d") + "$")
        for net in sorted(n for n in byn if rx.match(n)):
            ps = [p for p in byn[net] if ((p[0], None) not in THIN or net.endswith("_SN")) and not re.match(r"^(U1[0-4]01|U2\d01|U1[5-8]02|R\d\d\d\d)$", p[0] if min(p[5], p[6]) < 0.7 else "")]
            todo.append((net, layers, ps))
    for n in range(1, 5):                                                     # the supplies' outputs stay on their own tile
        ps = [p for p in byn["SUP%d" % n] if p[0][0] in "JRCD" and re.match(r"^\D+3%d\d\d$" % n, p[0])]
        todo.append(("SUP%d" % n, OUTER, ps))
        todo.append(("S%d_SW2" % n, OUTER, [p for p in byn["S%d_SW2" % n] if p[0] in ("R3%d09" % n, "L3%d00" % n)]))
        # the input's switching loop closes on the front: the upper MOSFET's drain and its capacitors' 12 V ends, not through the plane
        todo.append(("12V", OUTER, [p for p in byn["12V"] if p[0] in ("Q3%d00" % n, "C3%d00" % n, "C3%d01" % n, "C3%d04" % n)]))
    todo.append(("12V", OUTER, [p for p in byn["12V"] if p[0] in ("U220", "C261")]))      # and the 3.3 V converter's, for its 100 nF
    out = []
    for net, layers, ps in todo:
        m = WIDER.get(re.sub(r"\d", "#", net, count=1), 0.25)
        h = hull([(round(p[3] + sx * (p[5] / 2 + m), 3), round(p[4] + sy * (p[6] / 2 + m), 3)) for p in ps for sx in (-1, 1) for sy in (-1, 1)])
        out.append((area(h), net, layers, h))
    for k, (a, net, layers, h) in enumerate(sorted(out, reverse=True)):
        cu.zone(net, layers, h, 20 + k, clearance=0.15, width=0.25, name=net + " pour")


# ---- where all of the current passes ------------------------------------------------------------------------------------------
# net, layers, its polygons, and the box and pitch of the field of vias that joins the layers (board millimetres)
FIELDS = [("12V_XT", THICK, [(129.2, 5.8), (138.2, 5.8), (138.2, 15.0), (129.2, 15.0)], (129.7, 10.8, 137.8, 14.6), 0.9),
          ("12V_IN", THICK, [(127.7, 15.8), (138.2, 15.8), (138.2, 23.5), (127.7, 23.5)], (128.0, 16.2, 137.8, 22.0), 0.9),
          ("12V_MID", THICK, [(129.4, 24.0), (138.2, 24.0), (138.2, 36.1), (129.4, 36.1)], (129.8, 24.5, 137.8, 35.7), 0.9),
          ("12V_SW", ["F.Cu", "In2.Cu"], [(129.0, 36.8), (138.2, 36.8), (138.2, 41.4), (129.0, 41.4)], (129.4, 38.2, 137.8, 41.0), 0.8),
          ("12V", ["F.Cu", "In2.Cu"], [(126.8, 45.3), (138.4, 45.3), (138.4, 57.0), (126.8, 57.0)], (127.2, 45.7, 138.0, 56.6), 1.0),
          ("5V", ["F.Cu", "In2.Cu"], [(167.0, 127.7), (180.0, 127.7), (180.0, 137.0), (167.0, 137.0)], (167.4, 128.1, 179.6, 136.6), 1.0)]


# and by each USB-C port, whose data pair cuts its VBUS pour in two: the same on the back, with vias at both ends
for _n in range(5, 9):
    _x = 88.0 + 18.5 * (_n - 5)
    FIELDS += [("VBUS%d" % _n, ["B.Cu"], [(_x + 5.2, 122.3), (_x + 13.7, 122.3), (_x + 13.7, 141.6), (_x + 5.2, 141.6)], (_x + 7.3, 122.8, _x + 8.6, 128.4), 0.9)]
    FIELDS += [("VBUS%d" % _n, [], None, b, 0.9) for b in ((_x + 5.7, 136.6, _x + 8.5, 141.4), (_x + 10.1, 136.6, _x + 12.4, 141.4))]
FIELDS.append(("12V", ["F.Cu", "B.Cu"], [(181.6, 121.4), (186.0, 121.4), (186.0, 124.0), (185.3, 124.0), (185.3, 124.95), (186.0, 124.95), (186.0, 127.4), (181.6, 127.4)],
               (182.0, 121.8, 185.7, 127.0), 0.9))                               # the 5 V converter's input; the notch lets its ground through to C231


GAPS = [(129.4, 29.5, 131.0, 31.2)]                                           # no vias here: the ground of TH502, inside the 12 V input's field, gets out this way


def fields(cu, v):
    for k, (net, layers, poly, (x0, y0, x1, y1), pitch) in enumerate(FIELDS):
        if poly:
            cu.zone(net, layers, poly, 130 + k, clearance=0.2, width=0.25, name=net + " field")
        n = 0
        for j in range(int((y1 - y0) / pitch) + 1):
            for i in range(int((x1 - x0) / pitch) + 1):
                x, y = x0 + i * pitch, y0 + j * pitch
                n += not any(a < x < c and b < y < d for a, b, c, d in GAPS) and v.put(net, x, y, stack.VIA)
        print("   %s: %d vias in its field" % (net, n))


# ---- the RP2354As' regulators, Raspberry Pi's copper -----------------------------------------------------------------------
def regulators(cu, v, where, nets_of):
    d = json.load(open(os.path.join(HERE, "rpi_minimal", "regulator.json")))
    for ref, tag in (("U300", "M"), ("U350", "P1"), ("U400", "P2")):
        x0, y0, rot = where[ref]
        a = math.radians(rot)
        T = lambda p: (round(x0 + p[0] * math.cos(a) + p[1] * math.sin(a), 4), round(y0 - p[0] * math.sin(a) + p[1] * math.cos(a), 4))
        name = {"+3V3": "3V3", "GND": "GND", "+1V1": "1V1_" + tag, "/VREG_LX": "LX_" + tag, "/VREG_AVDD": "AV_" + tag}
        for z in d["zones"]:
            cu.zone(name[z["net"]], z["layers"], [T(p) for p in z["outline"]], 100 + z["priority"], clearance=z["clearance"], width=z["min_width"], name="regulator " + name[z["net"]])
        for t in d["tracks"]:
            if min(t["start"][0], t["end"][0]) > 0.3:                          # their 3.3 V stubs at the left go to a capacitor that stands elsewhere here
                cu.track(name[t["net"]], t["layer"], T(t["start"]), T(t["end"]), t["width"])
        for q in d["vias"]:
            if q["at"][0] > 0.3:
                v.at.append((name[q["net"]], *T(q["at"]), q["diameter"], q["drill"])); cu.via(name[q["net"]], *T(q["at"]), (q["diameter"], q["drill"]))
        for net, pts in ((tag + "_UDP", [(0.4, -3.438), (0.4, -4.0), (-1.15, -5.55), (-1.15, -6.92)]), (tag + "_UDM", [(0.8, -3.438), (0.775, -3.463), (0.775, -4.101), (-0.1, -4.976), (-0.1, -6.92)])):
            for p, q in zip(pts, pts[1:]):
                cu.track(net, "F.Cu", T(p), T(q), 0.15)
        cu.bare(["In1.Cu"], [T(p) for p in ((1.8, -4.0), (2.35, -4.0), (2.35, -6.05), (3.1, -6.05), (3.1, -8.1), (2.3, -8.1), (2.3, -6.65), (1.8, -6.1))], "no ground under LX_" + tag)      # RP2350 data sheet, figure 27


# ---- ground, where a converter's current goes into it ----------------------------------------------------------------------------
# More vias than pad_vias would give, each if there is room: in the chip's own coordinates, and two in every pad of a 22 uF capacitor.
CHIP_GROUND = {"U210": [(-0.21, -1.45), (-0.21, -0.92), (-0.21, -0.38), (-0.21, 0.15), (-0.7, -1.3), (-0.7, -0.75), (-0.7, -0.15)],
               "U3#00": [(-0.625, -0.5), (-0.625, 0.0), (-0.625, 0.5), (-0.625, 1.02)],
               "C3#15": [(1.55, -0.4), (1.55, 0.3), (2.1, -0.05)]}                       # the gate drivers' capacitor: TI asks for three or four vias here (SLVAER0C, and its forum's thread 1056397)


def chip_grounds(v, where, pads):
    for ref, spots in CHIP_GROUND.items():
        for r in [ref.replace("#", str(n)) for n in range(1, 5)] if "#" in ref else [ref]:
            x0, y0, rot = where[r]
            c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
            k = sum(v.put("GND", round(x0 + x * c + y * s, 4), round(y0 - x * s + y * c, 4), stack.VIA_FINE) for x, y in spots)
            print("   %s: %d vias more in its ground" % (r, k))
    for ref, num, net, x, y, w, h, drill, tht in pads:
        if ref[0] == "C" and net in ("GND", "12V", "5V", "3V3") and 1.1 < min(w, h) < 1.2 and 1.75 < max(w, h) < 1.85 and plane_at(net, x, y):
            for t in (-0.45, 0.45):
                v.put(net, x + (t if w > h else 0), y + (t if h > w else 0), stack.VIA)


# the supplies' second bootstrap and VCC capacitors to their pins, on the front inside what the router may not cross
SUPPLY_PINS = [("19", "S#_VCC", [(17.575, 20.75), (16.9, 20.75), (15.85, 21.8), (15.625, 21.9)], 0.3), ("20", "S#_B2", [(15.28, 20.55), (15.05, 20.85), (15.05, 21.988)], 0.2)]


def supply_pins(cu, pads):
    at = {(p[0], str(p[1])): (p[2], p[3], p[4]) for p in pads}
    size = _tiles()["supply"]["size"]
    for n, (_, xy, turn) in enumerate([(a, xy, turn) for name, a, xy, turn in FP.PLACED if name == "supply"], 1):
        for pin, net, way, w in SUPPLY_PINS:
            net = net.replace("#", str(n)); q = [FP.out(p, size, xy, turn) for p in way]
            assert at["U3%d00" % n, pin][0] == net and math.dist(q[-1], at["U3%d00" % n, pin][1:]) < 0.35, "U3%d00.%s has moved" % (n, pin)
            for a, b in zip(q, q[1:]):
                cu.track(net, "F.Cu", a, b, w)


def debug_ways_out(cu, v, pads):
    """The controller's SWCLK (pin 24) stands between SWDIO and a 1.1 V pin, 0.4 mm apart: two vias of theirs side by side close its way. So a
    fine via at the end of its own pad, and SWDIO's 0.6 mm farther out."""
    at = {str(p[1]): (p[2], p[3], p[4]) for p in pads if p[0] == "U300"}
    for pin, dx in (("24", 0.57), ("25", 1.15)):
        net, x, y = at[pin]
        assert net in ("SWCLK_M", "SWDIO_M") and x > 0
        cu.track(net, "F.Cu", (x, y), (x + dx, y), 0.15)
        if not v.put(net, x + dx, y, stack.VIA_FINE):
            raise SystemExit("no room for the via of U300.%s" % pin)


def boot_tie(cu, pads):
    """The 5 V converter's bootstrap pin to its capacitor, inside the pour of the switching node, which a router may not cut."""
    a, b = [[(p[3], p[4]) for p in pads if (p[0], str(p[1])) == q][0] for q in (("U210", "7"), ("C235", "1"))]
    assert math.dist(a, b) < 1.6, "the 5 V converter's bootstrap capacitor has moved away"
    k = (a[0], b[1] + abs(b[0] - a[0]))
    for p, q in ((a, k), (k, b)):
        cu.track("BST_5V", "F.Cu", p, q, 0.2)


# ---- what the monitors measure ---------------------------------------------------------------------------------------------
# In each tile's own coordinates: the lines from the INA226's IN+ (pin 10), IN- (pin 9) and VBUS (pin 8) to the inner edges of its shunt's pads,
# where no current runs. A router joins such a pin to the nearest copper of its net, a plane if there is one, and the monitor then reads the
# plane's drop as current. tools/check_board.py (sense) follows them on the finished board.
SENSE = {
    "usba": ("U1%d01", (1, 2, 3, 4), [("10", [(5.4, 12.0), (6.6, 12.0), (7.15, 12.45)]), ("9", [(5.4, 12.5), (6.25, 12.5), (7.45, 13.7), (7.45, 14.7)]), ("9", [(6.0, 12.5), (6.0, 13.0)])]),
    "usbc": ("U1%d02", (5, 6, 7, 8), [("10", [(5.8, 12.6), (7.0, 12.6), (7.55, 13.05)]), ("9", [(5.8, 13.1), (6.65, 13.1), (7.85, 14.3), (7.85, 15.3)]), ("9", [(6.4, 13.1), (6.4, 13.6)])]),
    "out12": ("U2%d01", (1, 2, 3, 4, 5, 6, 7, 8), [("10", [(6.6, 10.0), (7.8, 10.0), (8.3, 10.45)]), ("9", [(6.6, 10.5), (7.45, 10.5), (8.65, 11.7), (8.65, 12.7)]), ("9", [(7.2, 10.5), (7.2, 11.0)])]),
    "supply": ("U3%d01", (1, 2, 3, 4), [("10", [(9.9, 32.2), (11.2, 32.2), (11.9, 31.5), (11.9, 31.2)]), ("9", [(9.4, 32.65), (9.4, 33.75), (11.0, 33.75), (11.3, 33.5)]), ("9", [(9.4, 33.2), (8.9, 33.2)])]),
    "intake": ("U201", (0,), [("10", [(9.25, 24.2), (7.1, 24.2), (6.2, 25.1)]), ("9", [(9.25, 23.7), (7.3, 23.7), (6.2, 22.6), (6.2, 20.1)]), ("9", [(8.7, 23.7), (8.7, 23.2)])]),
    "buck5": ("U230", (0,), [("10", [(6.05, 13.6), (8.0, 13.6), (9.1, 12.5)]), ("9", [(6.05, 14.1), (8.0, 14.1), (9.1, 15.2), (9.1, 17.6)]), ("9", [(6.6, 14.1), (6.6, 14.6)])]),
}
# the TPS55288's ISP pin, in the middle of the output's pour (left there it would see 1.6 mohm of copper besides the 10 of the shunt, and a limit of
# 5 A act at 4.3): a patch without pour, a via, a way on In2.Cu, a via in the shunt's pad
ISP = [(15.12, 25.3), (15.15, 25.9), (15.0, 26.05), (15.0, 30.2), (13.95, 31.25), (12.4, 31.25)]
# its ISN pin to the same shunt, under the output's pour: a via beside the pin, a way on In2.Cu, one of the lane's vias in the shunt's pad
ISN = [(16.0, 25.085), (16.55, 25.085), (15.6, 26.035), (15.6, 31.2), (14.4, 32.4), (13.3, 32.4), (12.35, 33.35), (12.35, 33.4)]
MEASURED = {(t[0] % n if "%" in t[0] else t[0], pin) for t in SENSE.values() for n in t[1] for pin in ("8", "9", "10")}


SENSED = []                                                                    # the tracks and vias of senses()


def senses(cu, v, pads):
    cu.marked = SENSED
    try:
        _senses(cu, v, pads)
    finally:
        cu.marked = None


def _senses(cu, v, pads):
    net, at = {(p[0], str(p[1])): p[2] for p in pads}, {(p[0], str(p[1])): p[3:5] for p in pads}
    for tile, (ref, numbers, ways) in SENSE.items():
        placed = [(a, xy, turn) for name, a, xy, turn in FP.PLACED if name == tile]
        assert len(placed) == len(numbers), tile
        size = _tiles()[tile]["size"]
        for n, (_, xy, turn) in zip(numbers, placed):
            r = ref % n if "%" in ref else ref
            on = lambda q: FP.out(q, size, xy, turn)                       # noqa: E731, B023
            for pin, way in ways:
                assert math.dist(on(way[0]), at[r, pin]) < 0.8, "%s.%s has moved from its sense line" % (r, pin)
                for a, b in zip(way, way[1:]):
                    cu.track(net[r, pin], "F.Cu", on(a), on(b), 0.2)
            if tile == "supply":
                u = "U3%d00" % n
                assert net[u, "13"] == "SUP%d" % n
                cu.track(net[u, "13"], "F.Cu", on(ISN[0]), on(ISN[1]), 0.2)
                for a, b in zip(ISN[1:], ISN[2:]):
                    cu.track(net[u, "13"], "In2.Cu", on(a), on(b), 0.2)
                if not v.put(net[u, "13"], *on(ISN[1]), stack.VIA_FINE) or not any(math.dist(q[1:3], on(ISN[-1])) < 0.02 for q in v.at if q[0] == net[u, "13"]):
                    raise SystemExit("no room for %s's ISN line" % u)
                assert net[u, "12"] == "S%d_VO" % n and math.dist(on(ISP[0]), at[u, "12"]) < 0.1
                cu.track(net[u, "12"], "F.Cu", on(ISP[0]), on(ISP[1]), 0.2)
                for a, b in zip(ISP[1:], ISP[2:]):
                    cu.track(net[u, "12"], "In2.Cu", on(a), on(b), 0.2)
                if not all([v.put(net[u, "12"], *on(q), stack.VIA_FINE) for q in (ISP[1], ISP[-1])]):
                    raise SystemExit("no room for %s's ISP line" % u)
                cu.bare(["F.Cu"], [on(q) for q in ((14.86, 24.78), (15.42, 24.78), (15.42, 26.22), (14.86, 26.22))], "ISP of " + u)
                box = [on(q) for q in ((8.68, 31.6), (10.9, 31.6), (10.9, 34.0), (8.68, 34.0))]      # the output's pour kept off the monitor's pins
                cu.bare(["F.Cu"], box, "sense lines of " + r)


_TILES = {}


def _tiles():
    if not _TILES:
        import blocks, model, tiles
        _TILES.update(tiles.tiles(blocks.build(model.Circuit("x"))))
    return _TILES


# ---- the programmable supplies' lanes to the USB-C ports -------------------------------------------------------------------
LANE = 3.6


def lanes(cu, v, where):
    """5 A each on the back: from the sense resistor's end left, down beside or under the 12 V input, and to the port's second
    fuse. Nested, so that none crosses another; the second round the 12 V field and its hundred vias; clear of the vias under the hub at (129, 95)."""
    y1, y2 = where["R3106"][1], where["R3206"][1]
    route = {1: [(140.6, y1), (140.6, y2 - 4.1), (120.9, y2 - 4.1), (120.9, 100.7)], 2: [(140.6, y2), (140.6, y2 + 13.6), (124.9, y2 + 13.6), (124.9, 104.8)], 3: [(134.0, where["R3306"][1]), (134.0, 105.6)], 4: [(None, where["R3406"][1])]}
    for n in range(1, 5):
        net = "SUP%d" % n
        rx, ry, _ = where["R3%d06" % n]
        ux, uy, _ = where["U1%d01" % (n + 4)]
        sx = rx + 3.4
        SHUNTS.append((rx + 1.7, ry - 1.8, rx + 6.0, ry + 1.8))
        path = [(sx, ry)] + [(ux if x is None else x, y) for x, y in route[n]]
        path += [(ux, path[-1][1]), (ux, uy - 2.0)]
        a = LANE / 2
        boxes = []
        for p, q in zip(path, path[1:]):
            x0, x1, y0, y1 = min(p[0], q[0]) - a, max(p[0], q[0]) + a, min(p[1], q[1]) - a, max(p[1], q[1]) + a
            if p == path[0]:
                x1 = sx
            if q == path[-1]:
                y1 = uy - 1.9
            LANES.append((x0, y0, x1, y1))
            boxes.append([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
        if n == 1:                                                            # the longest, 200 mm: wider wherever the back is empty beside it
            x, y = path[3]
            boxes += [[(x - a - 1.6, y - a), (x, y - a), (x, y + 40), (x - a - 1.6, y + 40)], [(path[1][0], ry), (157.0, ry), (157.0, ry + a + 1.6), (path[1][0], ry + a + 1.6)]]
        cu.zone(net, ["B.Cu"], boxes, 12, clearance=0.25, width=0.3, name=net + " lane")
        # down at the sense resistor, up at the fuse
        FUSES.append((ux, uy))
        cu.zone(net, ["F.Cu"], [(ux - 1.3, uy - 7.3), (ux + 0.8, uy - 7.3), (ux + 0.8, uy - 5.3), (ux + 1.3, uy - 5.3), (ux + 1.3, uy - 2.3), (ux + 0.05, uy - 1.1), (ux - 0.4, uy - 1.1), (ux - 1.3, uy - 2.3)], 60, clearance=0.15, width=0.2, name=net + " into the fuse")
        k = sum(v.put(net, ux + dx, uy + dy, stack.VIA) for dx in (-0.85, 0, 0.85) for dy in (-4.9, -4.05, -3.2, -2.35))
        k2 = sum(v.put(net, rx + dx, ry + dy, stack.VIA) for dx in (1.05, 1.9, 2.75) for dy in (-1.3, -0.45, 0.45, 1.3) if (dx, dy) != (1.05, 1.3))      # there the monitor's lines pass
        print("   %s: %d vias at the port, %d at the supply" % (net, k, k2))


def ball_ties(cu, v, where):
    """The bus switches' inner balls: SEL2 (B2) to SEL1 (A1) and the unused fault pin (B3) to ground (A4), each on the
    diagonal between two balls: 0.12 mm wide, 0.108 mm from both. No via stands in a ball."""
    for ref, (x, y, rot) in where.items():
        m = re.match(r"^U1(\d)0(2|3)$", ref)
        if m and (m.group(2) == "2") == (int(m.group(1)) <= 4):
            k = 1 if rot == 0 else -1
            assert rot in (0, 180)
            cu.track("SWAP" + m.group(1), "F.Cu", (x - 0.6 * k, y - 0.4 * k), (x - 0.2 * k, y), 0.12)
            cu.track("GND", "F.Cu", (x + 0.6 * k, y - 0.4 * k), (x + 0.2 * k, y), 0.12)
            g = (x + 1.1 * k, y - 0.75 * k)
            cu.track("GND", "F.Cu", (x + 0.6 * k, y - 0.4 * k), g, 0.15)
            if not v.put("GND", *g, stack.VIA_FINE):
                print("   %s: no room for its ground via" % ref)


# ---- the USB pairs of the eight ports ----------------------------------------------------------------------------------------
def offset(line, d):
    """A polyline moved d to one side (towards -x where it runs down the board), its corners mitred."""
    def unit(p, q):
        n = math.hypot(q[0] - p[0], q[1] - p[1])
        return (q[0] - p[0]) / n, (q[1] - p[1]) / n
    out = []
    for i, p in enumerate(line):
        t0 = unit(line[i - 1], p) if i else unit(p, line[1])
        t1 = unit(p, line[i + 1]) if i < len(line) - 1 else t0
        nx, ny = -(t0[1] + t1[1]), t0[0] + t1[0]
        k = d / (1 + t0[0] * t1[0] + t0[1] * t1[1])
        out.append((p[0] + nx * k, p[1] + ny * k))
    return out


def port_pairs(cu, v, where, net):
    """From each hub's pins to the port's switch, and from the switch to the socket: laid once here for all eight, D- on the
    left everywhere. The switch wants D- on its two outer balls: a hop of 1.4 mm on the back joins them."""
    from tiles import HALF, SWITCH_A, SWITCH_C
    w, gap = stack.PAIR
    def leg(n, pts, width=w, layer="F.Cu"):
        for p, q in zip(pts, pts[1:]):
            cu.track(n, layer, p, q, width)
    for port in range(1, 9):
        x0, y0 = 14.0 + 18.5 * (port - 1), 108.0
        is_c = port > 4
        sx, sy = SWITCH_C if is_c else SWITCH_A
        xs, ys, xc = x0 + sx, y0 + sy, x0 + 9.25
        # the hub's side
        hub = "U160" if port <= 4 else "U180"
        k = (port - 1) % 4
        hx, hy, rot = where[hub]
        assert rot == 90 and net[hub, str((1, 3, 6, 8)[k])] == "HD%d_DM" % port
        xh = hx + (-1.75, -0.75, 0.75, 1.75)[k]
        level = hy + (10.65 if k in (0, 3) else 11.85)
        side = 1 if xs > xh else -1
        c = min(1.0, abs(xs - xh) / 2)
        line = [(xh, hy + 3.75), (xh, level - c), (xh + side * c, level), (xs - side * c, level), (xs, level + c), (xs, ys - 1.75)]
        dm, dp = "HD%d_DM" % port, "HD%d_DP" % port
        a, b = offset(line, HALF), offset(line, -HALF)
        leg(dm, [(xh - 0.25, hy + 2.94), (xh - 0.25, hy + 3.67)] + a + [(xs - 0.6, ys - 1.32), (xs - 0.6, ys - 0.4)])
        leg(dp, [(xh + 0.25, hy + 2.94), (xh + 0.25, hy + 3.67)] + b + [(xs + HALF, ys - 0.8), (xs + 0.2, ys - 0.4)])
        leg(dp, [(xs - 0.2, ys - 0.4), (xs + 0.2, ys - 0.4)], 0.15)
        hop = [(xs - 0.6, ys - 1.15), (xs + 0.75, ys - 1.15)]
        for p in hop:
            assert v.put(dm, *p, stack.VIA_FINE), (port, p)
        leg(dm, hop, 0.15, "B.Cu")
        leg(dm, [hop[1], (xs + 0.6, ys - 0.9), (xs + 0.6, ys - 0.4)], 0.15)
        # the socket's side
        dm, dp = "J%d_DM" % port, "J%d_DP" % port
        end = y0 + (32.5 if is_c else 26.9)
        line = [(xs, ys + 0.8), (xs, ys + 1.4), (xc, ys + 1.4 + (xs - xc)), (xc, end)]
        a, b = offset(line, HALF), offset(line, -HALF)
        f = 0.75 if is_c else 1.0
        pin = y0 + (34.8 if is_c else 29.4)
        leg(dm, [(xs - 0.2, ys + 0.4)] + a + [(xc - f, end + f - HALF), (xc - f, pin)])
        leg(dp, [(xs + 0.2, ys + 0.4)] + b + [(xc + f, end + f - HALF), (xc + f, pin)])
        if is_c:                                                              # the socket's second pair of pins: one under its row, one over it
            leg(dm, [(xc - 0.75, pin), (xc - 0.75, y0 + 35.85), (xc + 0.25, y0 + 35.85), (xc + 0.25, pin)], 0.15)
            leg(dp, [(xc - 0.25, pin), (xc - 0.25, y0 + 33.8), (xc + 0.75, y0 + 33.8)], 0.15)


def rail_inlets(cu, v, where):
    """5 V and 12 V up from the planes into each fuse: a pour from its input bar to a field of vias."""
    short = []
    for ref, (x, y, rot) in sorted(where.items()):
        if not re.match(r"^U(1\d00|2\d00)$", ref):
            continue
        net = "5V" if ref[1] == "1" else "12V"
        s = 1 if rot == 0 else -1
        poly = [(-1.3, -5.0), (1.3, -5.0), (1.3, -2.3), (0.05, -1.1), (-0.4, -1.1), (-1.3, -2.3)]
        cu.zone(net, ["F.Cu"], [(x + s * a, y + s * b) for a, b in poly], 60, clearance=0.15, width=0.2, name=net + " into " + ref)
        k = sum(v.put(net, x + s * dx, y + s * dy, stack.VIA) for dx in (-0.85, 0, 0.85) for dy in (-4.05, -3.2, -2.35))
        if k < 6:
            short.append("%s %d" % (ref, k))
    if short:
        print("   fuses with fewer than six vias at the input: " + ", ".join(short))


def planes(cu, fills=True):
    whole = [(E, E), (W - E, E), (W - E, H - E), (E, H - E)]
    ground = [(E, E), (W - E, E), (W - E, H - E), (E, H - E), (E, PC_HOLE[3][1]), PC_HOLE[2], PC_HOLE[1], (E, PC_HOLE[0][1])]
    for name in stack.GROUND:
        cu.zone("GND", [name], ground, 0, clearance=0.15, width=0.13, connect="tht", name="ground")      # so that copper stays between the vias of a field, 1 mm apart
    for name in ("F.Cu", "In2.Cu", "B.Cu") if fills else ():                    # not on the router's board: it would take them for obstacles
        cu.zone("GND", [name], ground, 0, connect="tht", width=0.25, name="ground fill")
    for k, (net, poly) in enumerate(REGIONS):
        if net == "3V3":
            poly = [(E, PC_HOLE[3][1]), PC_HOLE[2], PC_HOLE[1], (E + 24, PC_HOLE[0][1] + 0.55)][1:3] + [(24.0, 38.0)] + poly[1:] + [(E, PC_HOLE[3][1])]
        cu.zone(net, ["In3.Cu"], poly, 10 - k, name=net + " plane")
    for name in ("F.Cu", "In1.Cu", "In4.Cu", "B.Cu"):
        cu.zone("PC_GND", [name], PC_AREA, 5, connect="tht", name="the PC's ground")
    return whole


# ---- where the router may not cut -----------------------------------------------------------------------------------------
# On the front, in each tile's coordinates: necks and loops of the pours that carry a converter's current. The router takes a pour for ground it
# may cross, since the fill flows round a track; in its first run it cut all four supplies' switching nodes from their coils. Vias may pass.
GUARD = {
    "supply": [(13.6, 22.3, 15.3, 24.4),                # SW2, between the chip's middle pads and its pins
               (8.2, 23.75, 9.6, 27.0),                 # ground, from the lower MOSFET to the input capacitors
               (4.6, 23.9, 7.7, 25.4),                  # 12 V, from the upper MOSFET to the same capacitors
               (4.8, 13.0, 11.3, 20.1),                 # SW1, from the MOSFETs to the coil
               (13.6, 13.0, 19.5, 21.2),                # SW2, from the chip to the coil
               (13.9, 26.2, 19.6, 31.4),                # the output, from the chip past its capacitors to the shunt
               (11.3, 9.8, 13.6, 20.1),                 # under the coil, between its pads
               (20.0, 14.8, 22.8, 16.8), (20.7, 18.0, 22.7, 20.5)],     # the snubber: SW2 from the coil's pad, and between its two parts
    "buck3": [(9.9, 9.55, 11.0, 9.95)],
    "usba": [(7.2, 7.5, 8.5, 11.5)],                    # from the fuse to the shunt
    "usbc": [(4.7, 6.9, 6.5, 8.6), (5.5, 8.6, 7.6, 10.4), (6.6, 10.4, 9.1, 12.1), (8.6, 8.6, 10.3, 10.4), (9.2, 6.9, 11.0, 8.6)],      # from both fuses to the shunt
    "out12": [(8.2, 6.0, 9.9, 9.5)],
}
# where a pour narrows into a fuse's middle pads: no via either, as one is as wide as the neck
NECKS = {"usba": [(6.7, 3.9, 8.2, 4.95), (7.2, 7.45, 8.6, 9.0)],
         "usbc": [(3.7, 3.2, 5.2, 4.4), (9.7, 3.2, 11.2, 4.4), (4.2, 6.85, 5.9, 8.6), (9.7, 6.85, 11.5, 8.6)],
         "out12": [(7.7, 2.2, 9.2, 3.35), (8.2, 5.85, 9.6, 7.4)],
         "controller": [(13.75, 7.0, 14.25, 10.1), (13.75, 5.05, 15.15, 7.2)],      # the core regulators' switching node, Raspberry Pi's pour
         "probe": [(12.95, 6.4, 13.45, 9.5), (12.95, 4.45, 14.35, 6.6)]}
NECKS["usbc"].append((4.65, 35.7, 13.85, 41.9))                               # under the USB-C sockets' grounded shells, which stand on the solder mask
SCREW = 4.0                                                                   # nothing but ground within 4 mm of a mounting hole's middle, on the outsides
# where a row of vias, each harmless alone, closed a lane, or one track parted a pour (tools/lane_cuts.py, 2026-12-23)
PINCH = [("B.Cu", (129.6, 41.0, 133.6, 43.75), True), ("B.Cu", (117.7, 88.8, 120.7, 92.2), True),                 # supply 1's lane
         ("B.Cu", (99.6, 101.05, 103.5, 102.75), True),
         ("B.Cu", (123.0, 98.9, 125.7, 101.3), True), ("B.Cu", (124.8, 97.2, 126.75, 99.2), True),                 # supply 2's
         ("F.Cu", (107.9, 21.7, 111.2, 22.6), False), ("F.Cu", (106.0, 130.3, 110.6, 134.6), False),            # OUT 8, before its jack; USB 6's 5 V
         ("F.Cu", (187.2, 123.4, 188.9, 125.0), False), ("F.Cu", (185.7, 124.9, 187.1, 126.7), False)]            # the 5 V converter's ground, to its input capacitors
FUSE = (131.1, 12.9, 133.9, 17.9)                                             # under F200


def guards():
    """(layer, rectangle on the board, whether vias are barred too), for gen/board.py's keep-outs."""
    def out(table):
        for name, _, xy, turn in FP.PLACED:
            for x0, y0, x1, y1 in table.get(name, ()):
                a, b = FP.out((x0, y0), _tiles()[name]["size"], xy, turn), FP.out((x1, y1), _tiles()[name]["size"], xy, turn)
                yield min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])
    return [("F.Cu", r, False) for r in out(GUARD)] + [("F.Cu", (ux - 1.3, uy - 5.3, ux + 1.3, uy - 1.2), False) for ux, uy in FUSES] + [("F.Cu", (ux - 1.3, uy - 7.4, ux + 0.9, uy - 5.3), True) for ux, uy in FUSES] + [("F.Cu", r, True) for r in out(NECKS)] + [("B.Cu", r, False) for r in LANES] \
        + [(l, (x - SCREW, y - SCREW, x + SCREW, y + SCREW), True) for x, y in FP.HOLES for l in ("F.Cu", "B.Cu")] + [("F.Cu", FUSE, False)] \
        + PINCH + [("F.Cu", r, False) for r in SHUNTS]


SHUNTS = []                                                                   # between a supply's shunt and its output capacitor (lanes())
LANES = []                                                                    # the lanes themselves, on the back
FUSES = []                                                                    # the USB-C ports' second fuses, where the lanes come up (lanes())


def planned(cu, pads, where, fills=True):
    planes(cu, fills)
    v = Vias(cu, pads)
    regulators(cu, v, where, None)
    supply_pins(cu, pads)
    chip_grounds(v, where, pads)
    ball_ties(cu, v, where)
    port_pairs(cu, v, where, {(p[0], p[1]): p[2] for p in pads})
    rail_inlets(cu, v, where)
    lanes(cu, v, where)
    senses(cu, v, pads)
    boot_tie(cu, pads)
    debug_ways_out(cu, v, pads)
    power_pours(cu, pads)
    missed = pad_vias(v, pads)
    fields(cu, v)
    print("   plane pads without a via of their own: %d%s" % (len(missed), (" (" + " ".join(missed[:60]) + ")") if missed else ""))
    return v


def routes(cu, stages=None):
    """The router's work, kept in gen/routes.json by tools/route.py, stage by stage: [net, layer, x0, y0, x1, y1, width] and
    [net, x, y, diameter, drill]. All the stages, or those named; a name with + in front is laid unlocked, for the router to move. A stage
    that was let move earlier ones holds their copper too, and says so ("replaces")."""
    path = os.path.join(HERE, "routes.json")
    d = json.load(open(path)) if os.path.exists(path) else {}
    if not d:
        print("   no gen/routes.json: the board is not routed")
    loose = {x[1:] for x in stages or [] if x[0] == "+"}
    todo = list(d) if stages is None else [x.lstrip("+") for x in stages if x.lstrip("+") in d]
    gone = {y for x in todo for y in d[x].get("replaces", ())}
    locked = cu.lock
    for stage in [x for x in todo if x not in gone]:
        cu.lock = locked and stage not in loose
        for net, layer, x0, y0, x1, y1, w in d[stage]["tracks"]:
            cu.track(net, layer, (x0, y0), (x1, y1), w)
        for net, x, y, a, b in d[stage]["vias"]:
            cu.via(net, x, y, (a, b))
    if stages is None:
        laid = [s for s in todo if s not in gone]
        thin = joints.weak([tuple(t) for s in laid for t in d[s]["tracks"]], [tuple(q[:4]) for s in laid for q in d[s]["vias"]])
        for net, layer, p, q, w, _ in thin:
            cu.track(net, layer, p, q[:2], w)
        print("   %d thin joints of the router's bridged" % len(thin))
