"""The tiles: what is fixed by hand in each, and what the annealer (solve.py) places round it.

Every tile is drawn with its connector at the bottom, x to the right and y down from its top left corner. The board
(gen/floorplan.py) turns a whole tile to face its edge and copies it to the parts whose references end in the same two
digits. A spring (part, pad, chip, pad, weight) holds a part's pad beside the very pin it serves.
"""
import re

# where the board's edge lies in each connector's own footprint, from its outline (F.Fab), and how much it overhangs
USBA_EDGE, USBC_EDGE, JACK_EDGE, TERM_EDGE, SH_EDGE, XT_EDGE = 12.6, 3.15, 10.05, 9.5, 3.1, 8.5


def tile(c, size, refs, fixed, springs=(), weights=None, planes=(), keepouts=(), court=None, margin=None, targets=(), region=None):
    w, h = size
    missing = [r for r in fixed if r not in refs]
    assert not missing, missing
    return dict(size=size, region=region or (0.15, 0.15, w - 0.15, h - 0.15), parts=sorted(refs, key=lambda r: (int(re.sub(r"\D", "", r)), r)), fixed=dict(fixed),
                springs=list(springs), weights=weights or {}, planes=set(planes), keepouts=list(keepouts), court=court or {}, margin=margin or {}, targets=list(targets))


def refs(c, lo, hi, skip=()):
    return [r for r in c.parts if lo <= int(re.sub(r"\D", "", r)) < hi and r not in skip]


def neck(ux, uy):
    """Where the pour of a fuse's input narrows to its pin: a part here cuts it (sim/pi/dc.py found one that did)."""
    return (ux - 0.7, uy - 2.6, ux + 0.2, uy - 1.2)


def neck_out(ux, uy, y1):
    """The same below its output pin, down to the pour at y1."""
    return (ux - 0.15, uy + 1.22, ux + 0.65, y1)


def fuse_springs(u, c1, ilm, dvdt, itim, en, w=1.0):
    return [(c1, "1", u, "5", 4 * w), (ilm, "1", u, "9", 2 * w), (dvdt, "1", u, "7", 2 * w), (itim, "1", u, "10", 2 * w), (en, "1", u, "1", 1 * w)]


# The data path of a port, drawn by gen/copper.py: down from the hub to the switch, on to the socket, the level resistors
# and the clamps standing beside the pair with their pads on it. HALF is from the pair's middle to the middle of a leg.
HALF = 0.185


def beside(y, xc, r_dp, r_dm, d_dp, d_dm):
    """The two 100 k and the two clamps beside the pair, one below the other, each with its pad on its own leg."""
    r, d = HALF - 0.11 + 0.27 + 0.51, HALF - 0.11 + 0.2 + 0.35
    return {r_dp: (round(xc + r, 3), y, 0), r_dm: (round(xc - r, 3), y + 1.05, 180), d_dp: (round(xc + d, 3), y + 2.25, 0), d_dm: (round(xc - d, 3), y + 3.55, 180)}


# the switch's place in each tile, and the height of the level resistors
SWITCH_A, LEVEL_A = (14.9, 13.0), 22.2
SWITCH_C, LEVEL_C = (15.6, 18.6), 27.0


def usba(c):
    b = 1100
    W, H = 18.5, 42.0
    xc = W / 2
    fixed = {"J1100": (xc - 3.5, H - USBA_EDGE, 0), "U1100": (7.6, 6.2, 0), "R1105": (7.8, 13.6, 270), "U1101": (3.3, 13.0, 0), "U1102": (*SWITCH_A, 180)}
    fixed.update(beside(LEVEL_A, xc, "R1109", "R1110", "D1102", "D1103"))
    s = fuse_springs("U1100", "C1100", "R1104", "C1101", "C1102", "R1103")
    s += [("C1103", "1", "U1101", "6", 4), ("C1105", "1", "U1102", "B1", 6), ("C1106", "1", "R1109", "2", 2), ("C1107", "1", "R1110", "2", 2),
          ("D1100", "1", "J1100", "1", 1.5), ("D1101", "1", "J1100", "1", 1.0), ("C1104", "1", "R1105", "2", 0.5), ("C1108", "1", "D1104", "4", 4), ("R1106", "1", "J1100", "1", 0.3)]
    x, y = SWITCH_A
    return tile(c, (W, H), refs(c, b, b + 100), fixed, s, planes=("3V3", "5V"), weights={"VBSW*": 2, "VBUS*": 1, "LED_*": 0.4},
                targets=[("R1102", "1", 1.0, 1.0, 0.1), ("D1104", "3", 18.5, 26.0, 0.3), ("D1104", "1", 0.0, 26.0, 0.3)],
                keepouts=[(6.2, 0.2, 9.0, 3.6), neck(7.6, 6.2), neck_out(7.6, 6.2, 8.3), (6.4, 8.3, 8.9, 11.2), (x - 1.0, 0, x + 1.0, y), (x - 1.4, y - 1.6, x + 1.4, y + 1.2), (x - 1.0, y, x + 1.0, y + 2), (xc - 0.7, 20.0, xc + 0.7, 28.0)] + diagonal((x, y + 1.4), xc))


def diagonal(p, xc, step=0.8):
    """Keep-outs along the pair's 45 degree run from p to the socket's middle."""
    (x, y), out = p, []
    while x > xc:
        out.append((x - 1.0, y - 0.3, x + 1.0, y + 1.1)); x -= step; y += step
    return out


def usbc(c):
    b = 1500
    W, H = 18.5, 42.0
    xc = W / 2
    fixed = {"J1500": (xc, H - USBC_EDGE, 0), "U1500": (10.6, 5.6, 0), "U1501": (4.6, 5.6, 0), "R1511": (8.2, 14.2, 270), "U1502": (3.7, 13.6, 0), "U1503": (*SWITCH_C, 180), "R1527": (5.6, 21.1, 0), "R1528": (10.6, 22.5, 0)}
    fixed.update(beside(LEVEL_C, xc, "R1515", "R1516", "D1503", "D1504"))
    s = fuse_springs("U1500", "C1500", "R1504", "C1501", "C1502", "R1503") + fuse_springs("U1501", "C1503", "R1509", "C1504", "C1505", "R1508")
    s += [("R1501", "1", "U1500", "2", 1.5), ("R1506", "1", "U1501", "2", 1.5), ("C1506", "1", "U1502", "6", 4), ("C1508", "1", "U1503", "B1", 6), ("C1509", "1", "R1515", "2", 2), ("C1510", "1", "R1516", "2", 2),
          ("D1501", "1", "J1500", "A4", 1.5), ("D1502", "1", "J1500", "A4", 0.8), ("C1507", "1", "R1511", "2", 0.5),
          ("C1513", "1", "D1505", "4", 4), ("R1517", "1", "J1500", "A5", 1), ("R1522", "1", "J1500", "B5", 1), ("R1512", "1", "J1500", "A4", 0.2)]
    x, y = SWITCH_C
    return tile(c, (W, H), refs(c, b, b + 100, {"C1514"}), fixed, s, planes=("3V3", "5V"), weights={"VBSW*": 2, "VBUS*": 1, "SUP1": 0.3, "LED_*": 0.4},
                targets=[("D1505", "3", 18.5, 30.0, 0.3), ("D1505", "1", 0.0, 30.0, 0.3)],
                keepouts=[(9.2, 0.2, 12.0, 3.0), (3.2, 0.2, 6.0, 3.0), neck(10.6, 5.6), neck(4.6, 5.6), neck_out(10.6, 5.6, 7.6), neck_out(4.6, 5.6, 7.6), (4.8, 7.6, 11.0, 11.8), (x - 1.0, 0, x + 1.0, y), (x - 1.4, y - 1.6, x + 1.4, y + 1.2), (x - 1.0, y, x + 1.0, y + 2), (xc - 0.7, 26.0, xc + 0.7, 32.6), (xc - 1.0, 32.6, xc + 1.0, 33.6)] + diagonal((x, y + 1.4), xc))


def out12(c):
    b = 2100
    W, H = 13.5, 36.0
    # the jack's opening faces down: its own x axis runs from the opening to the pins
    fixed = {"J2100": (W / 2, H - JACK_EDGE, 90), "U2100": (8.6, 4.6, 0), "R2103": (8.9, 11.6, 270), "U2101": (4.5, 11.0, 0)}
    s = fuse_springs("U2100", "C2100", "R2102", "C2101", "C2102", "R2101")
    s += [("C2103", "1", "U2101", "6", 4), ("D2100", "1", "J2100", "1", 1.5), ("D2101", "1", "J2100", "1", 1.0), ("C2104", "1", "R2103", "2", 0.5), ("C2105", "1", "D2102", "4", 4), ("R2104", "1", "J2100", "1", 0.3)]
    return tile(c, (W, H), refs(c, b, b + 100), fixed, s, planes=("3V3", "5V", "12V"), weights={"P1_SW": 2, "OUT1": 1},
                targets=[("D2102", "3", 13.5, 18.0, 0.3), ("D2102", "1", 0.0, 18.0, 0.3)],
                keepouts=[(7.4, 0.2, 9.9, 2.2), neck(8.6, 4.6), neck_out(8.6, 4.6, 6.7), (7.6, 6.7, 10.0, 9.3)])


def supply(c):
    b = 3100
    W, H = 25.0, 61.0
    ux, uy = 14.0, 23.6
    fixed = {"J3100": (5.4, H - JACK_EDGE, 90), "J3101": (15.6, H - TERM_EDGE, 0), "U3100": (ux, uy, 0), "L3100": (ux - 0.6, uy - 9.0, 0),
             "R3108": (10.52, 24.5, 180),                                         # the upper gate's resistor, on the wire's way from the chip
             "R3109": (21.7, 17.3, 270), "C3122": (21.7, 20.6, 270)}                                         # the snubber, on the far side of the coil: SW2 is wide there
    s = [("C3104", "1", "Q3100", "5", 5), ("C3104", "2", "Q3101", "1", 5), ("C3100", "1", "Q3100", "5", 2), ("C3101", "1", "Q3100", "5", 2), ("C3102", "1", "Q3100", "5", 1), ("C3103", "1", "Q3100", "5", 1),
         ("C3100", "2", "Q3101", "2", 2), ("C3101", "2", "Q3101", "2", 2), ("Q3100", "1", "L3100", "1", 3), ("Q3101", "5", "L3100", "1", 3), ("Q3101", "5", "Q3100", "2", 3),
         ("C3106", "1", "U3100", "22", 4), ("C3107", "1", "U3100", "20", 4), ("C3114", "1", "U3100", "12", 5), ("C3114", "2", "U3100", "10", 3),
         ("C3108", "1", "U3100", "12", 2.5), ("C3109", "1", "U3100", "12", 2.5), ("C3110", "1", "U3100", "12", 1.5), ("C3111", "1", "U3100", "12", 1.5), ("C3112", "1", "U3100", "12", 1), ("C3113", "1", "U3100", "12", 1),
         ("C3108", "2", "U3100", "10", 1.5), ("C3109", "2", "U3100", "10", 1.5), ("C3115", "1", "U3100", "19", 5), ("C3105", "1", "Q3100", "5", 0.4),
         ("R3100", "1", "U3100", "8", 1.5), ("R3101", "1", "U3100", "15", 1.5), ("R3102", "1", "U3100", "17", 2), ("R3103", "1", "U3100", "18", 2), ("C3117", "1", "U3100", "18", 2),
         ("R3106", "1", "U3100", "12", 1), ("C3119", "1", "U3101", "6", 4), ("U3101", "10", "R3106", "1", 2), ("U3101", "9", "R3106", "2", 2),
         ("D3100", "1", "J3100", "1", 1), ("D3101", "1", "J3100", "1", 0.7), ("C3120", "1", "J3101", "1", 0.7), ("C3118", "1", "J3101", "1", 0.5), ("C3121", "1", "D3102", "4", 4), ("R3107", "1", "J3101", "1", 0.2),
         ("Q3102", "2", "U3100", "5", 1), ("Q3103", "2", "U3100", "6", 1)]
    return tile(c, (W, H), refs(c, b, b + 100), fixed, s, planes=("3V3", "5V", "12V"), weights={"S1_SW*": 1.5, "S1_HG": 3, "S1_LG": 3, "S1_VO": 0.6, "SUP1": 0.8, "S1_B*": 2},
                margin={"U3100": 0.3}, keepouts=[(0, 0, 3.4, 24.0)] + [(x - 1.0, H - TERM_EDGE - 7.3, x + 1.0, H - TERM_EDGE - 5.1) for x in (15.6, 20.68)],      # the back lane; + and - behind the terminal
                targets=[("D3102", "3", 0.0, 40.0, 0.2), ("D3102", "1", 25.0, 40.0, 0.2)])


def hub(c, b, size, rot, keepouts=()):
    """A hub: the chip in the middle, turned towards its ports; its 100 nF capacitors one to a supply pin."""
    k = lambda p, n: "%s%d" % (p, b + n)
    u, y = k("U", 0), k("Y", 0)
    s = [(k("R", 0), "1", u, "35", 4), (k("C", 0), "1", u, "14", 4), (k("C", 1), "1", u, "34", 4), (k("C", 9), "1", y, "1", 2), (k("C", 10), "1", y, "3", 2), (y, "1", u, "33", 2), (y, "3", u, "32", 2)]
    s += [(k("C", 2 + i), "1", u, p, 4) for i, p in enumerate(("5", "10", "15", "23", "29", "36"))] + [(k("C", 8), "1", u, "15", 1)]
    return tile(c, size, refs(c, b, b + 20, {"R198", "R199"}), {u: (size[0] / 2, size[1] / 2, rot)}, s, planes=("3V3",), weights={"*_DP": 0.3, "*_DM": 0.3}, margin={u: 0.7}, keepouts=keepouts)


# (theirs, moved by up to 0.1 mm: KiCad's 0402 outlines are a little larger than the ones they used)
RPI = {"R301": (-1.15, -7.4, 270), "R302": (-0.1, -7.4, 270), "C302": (2.0, -5.65, 0), "L300": (2.0, -7.2, 0), "C300": (4.2, -5.0, 270), "R300": (4.2, -6.95, 270), "C301": (2.0, -4.61, 0)}


def rp2354(c, b, size, at, extra_fixed=(), extra_springs=(), parts=(), planes=("3V3",), keepouts=()):
    """The RP2354A with Raspberry Pi's own regulator layout (their minimal board, MIT; GPiBridge gen/rpi_minimal)."""
    x, y = at
    k = lambda p, n: "%s%d" % (p, b + n)
    fixed = {k("U", 0): (x, y, 0)}
    fixed.update({re.sub(r"3(\d\d)$", lambda m: str(b + int(m.group(1))), r): (x + dx, y + dy, rot) for r, (dx, dy, rot) in RPI.items()})
    fixed.update(extra_fixed)
    u = k("U", 0)
    s = [(k("C", 3), "1", u, "6", 4), (k("C", 4), "1", u, "23", 4), (k("C", 5), "1", u, "39", 4)]
    s += [(k("C", 6 + i), "1", u, p, 4) for i, p in enumerate(("1", "11", "20", "30", "38", "44", "45", "53", "54"))]
    s += [(k("C", 15), "1", k("Y", 0), "1", 2), (k("C", 16), "1", k("Y", 0), "3", 2), (k("Y", 0), "1", u, "21", 2), (k("R", 3), "1", u, "22", 2)]
    # room for the chip's 0.4 mm fan-out, for the regulator's copper and for the USB pair on its way to the 27 ohm
    room = [(x - 4.7, y - 4.05, x + 4.7, y + 4.7), (x - 1.9, y - 7.0, x + 0.4, y - 4.0), (x + 0.1, y - 8.3, x + 4.8, y - 4.0)]
    return tile(c, size, parts, fixed, s + list(extra_springs), planes=planes, keepouts=list(keepouts) + room)


def pin_names(x, y, half):
    """The strip above a small socket's pads that its pins' names stand in."""
    return (x - half, y - 5.4, x + half, y - 3.34)


DEBUG = ("J300", "J301", "R305", "R306", "R307", "R308")           # the controller's own debug sockets stand in the strip on the left edge


def controller(c):
    s = [("C319", "1", "U301", "5", 4), ("C320", "1", "D300", "4", 4), ("R314", "1", "U301", "4", 2), ("C317", "1", "U300", "26", 1), ("C318", "1", "U300", "31", 0.5)]
    return rp2354(c, 300, (26.5, 25.5), (12.0, 13.2), {}, s, refs(c, 300, 350, DEBUG), planes=("3V3", "5V"))


def probe(c):
    W, H = 22.5, 34.0
    fixed = {"J350": (6.4, H - SH_EDGE, 0), "J351": (16.1, H - SH_EDGE, 0)}
    s = [("C367", "1", "U351", "5", 4), ("C368", "1", "U352", "5", 4), ("R355", "2", "J350", "1", 1), ("R356", "2", "J350", "3", 1), ("U351", "2", "J350", "3", 1), ("U352", "2", "J351", "3", 1), ("D350", "2", "J350", "3", 0.6), ("D351", "1", "R354", "2", 1)]
    return rp2354(c, 350, (W, H), (11.2, 12.6), fixed, s, refs(c, 350, 400), keepouts=[pin_names(x, H - SH_EDGE, 1.6) for x in (6.4, 16.1)])


def pc(c):
    """The PC's side of the barrier: 5.1 mm of nothing under the isolator, more than 5.3 mm at the sides."""
    W, H = 22.0, 30.0
    ux, uy = W / 2, 8.6
    fixed = {"J100": (W / 2, H - USBC_EDGE, 0), "U100": (ux, uy, 90)}
    s = [("C101", "1", "U100", "1", 4), ("C102", "1", "U100", "3", 4), ("C105", "1", "U100", "20", 4), ("C106", "1", "U100", "18", 4), ("Y100", "1", "U100", "5", 2), ("Y100", "3", "U100", "6", 2),
         ("C103", "1", "Y100", "1", 2), ("C104", "1", "Y100", "3", 2), ("D100", "1", "J100", "A6", 1.5), ("D100", "3", "J100", "A7", 1.5), ("FB100", "1", "J100", "A4", 1), ("C100", "1", "FB100", "2", 1)]
    return tile(c, (W, H), refs(c, 100, 120), fixed, s, planes=("3V3",), keepouts=[(0, 6.05, W, 11.15), (0, 11.0, 5.45, H), (W - 5.45, 11.0, W, H)])


def intake(c):
    """The 12 V input: connector, fuse, clamp, ideal diode, cut-off, shunt, reservoir, from the edge inwards."""
    W, H = 20.0, 66.0
    fixed = {"J200": (W / 2 + 3.6, H - XT_EDGE, 180), "F200": (6.0, 50.6, 90), "Q200": (6.2, 40.4, 90), "Q201": (6.2, 31.4, 270), "R205": (6.2, 22.6, 90)}
    s = [("C202", "1", "U200", "3", 2), ("C200", "1", "U200", "10", 4), ("C201", "1", "U200", "11", 4), ("U200", "1", "Q200", "4", 2), ("U200", "8", "Q201", "4", 2), ("U200", "2", "Q200", "1", 1),
         ("R204", "1", "Q201", "4", 2), ("U201", "10", "R205", "1", 2), ("U201", "9", "R205", "2", 2), ("C204", "1", "U201", "6", 4), ("D200", "1", "Q200", "1", 1), ("TH502", "1", "Q201", "5", 1.0), ("D202", "1", "Q201", "4", 2), ("C203", "1", "R204", "2", 1)]
    s += [(x, "1", "R205", "2", 0.4) for x in ("C205", "C206", "C207", "C208", "C209", "C210", "C211", "C212", "D201")]
    return tile(c, (W, H), refs(c, 200, 210) + ["C210", "C211", "C212", "TH502"], fixed, s, planes=("3V3", "12V"), weights={"12V_*": 1.5, "DGATE": 2, "HGATE": 2, "TEMP_IN": 0.05})


def buck5(c):
    W, H = 36.0, 28.0
    fixed = {"U210": (23.0, 11.0, 180)}
    s = [("C233", "1", "U210", "8", 6), ("C233", "2", "U210", "9", 4), ("C235", "1", "U210", "7", 4), ("R232", "1", "U210", "10", 2), ("C234", "1", "U210", "5", 2), ("R234", "1", "U210", "2", 3), ("R233", "2", "U210", "2", 3),
         ("C241", "2", "U210", "2", 2), ("R230", "2", "U210", "1", 1), ("R231", "1", "U210", "1", 1), ("L230", "1", "U210", "6", 5), ("R235", "1", "L230", "2", 1), ("U230", "10", "R235", "1", 2), ("U230", "9", "R235", "2", 2),
         ("C242", "1", "U230", "6", 4), ("C243", "1", "R235", "2", 0.6), ("C244", "1", "R235", "2", 0.6), ("TH500", "1", "U210", "6", 1.0)]
    s += [(x, "1", "U210", "8", 2) for x in ("C230", "C231", "C232")] + [(x, "2", "U210", "9", 2) for x in ("C230", "C231", "C232")]
    s += [("C%d" % n, "1", "L230", "2", 1) for n in range(236, 241)]
    return tile(c, (W, H), refs(c, 210, 220, ("C210", "C211", "C212")) + refs(c, 230, 260) + ["TH500"], fixed, s, planes=("3V3", "12V"), weights={"SW_5V": 2, "5V_L": 0.7, "TEMP_5V": 0.05},
                targets=[("R235", "2", 0.0, 14.0, 0.3), ("C243", "1", 0.0, 14.0, 0.2), ("C244", "1", 0.0, 14.0, 0.2)])


def buck3(c):
    s = [("C261", "1", "U220", "3", 6), ("C261", "2", "U220", "4", 3), ("C260", "1", "U220", "3", 3), ("C260", "2", "U220", "4", 2), ("C262", "1", "U220", "6", 4), ("L260", "1", "U220", "5", 5),
         ("R262", "2", "U220", "8", 3), ("R263", "1", "U220", "8", 3), ("R260", "2", "U220", "2", 2), ("R261", "1", "U220", "2", 2), ("C263", "1", "L260", "2", 1), ("C264", "1", "L260", "2", 1), ("C265", "1", "L260", "2", 1)]
    # The annealer placed this tile round a coil of 4 mm; when that became one of 7, the converter with its input capacitors, whose loop has been solved, stayed as they were.
    fixed = {"U220": (11.5, 9.5, 0), "C260": (9.7, 12.05, 180), "C261": (9.6, 9.9, 270), "C262": (13.4, 9.9, 270), "R260": (10.65, 7.15, 270), "R261": (9.6, 7.95, 90), "R262": (12.35, 7.15, 270),
             "R263": (13.85, 8.4, 0), "R264": (8.55, 9.45, 90), "C264": (9.7, 14.45, 180), "L260": (16.0, 14.4, 270), "C265": (10.0, 16.85, 180), "C263": (5.3, 16.85, 180)}
    return tile(c, (19.5, 19.5), refs(c, 220, 230) + refs(c, 260, 300), fixed, s, planes=("12V",), weights={"3V3": 0.4, "SW_3V3": 2},
                court={"L260": (-3.48, -3.55, 3.48, 3.55)})         # its body: the lands stand out of it at both ends, narrower, and DRC judges the true shape


def strip(c):
    """The sockets on the left edge under the probes: two Qwiic, the controller's SWD and UART."""
    W, H = 31.0, 13.5
    y = H - SH_EDGE
    fixed = {"J720": (4.3, y, 0), "J721": (12.4, y, 0), "J300": (20.2, y, 0), "J301": (27.3, y, 0)}
    s = [("U720", "6", "J720", "2", 1), ("U721", "6", "J721", "2", 1), ("C720", "1", "U720", "1", 4), ("C722", "1", "U721", "1", 4), ("C721", "1", "U720", "6", 2), ("C723", "1", "U721", "6", 2)]
    return tile(c, (W, H), refs(c, 720, 740) + list(DEBUG) + ["TH503"], fixed, s, planes=("3V3",), weights={"TEMP_AIR": 0.05}, targets=[("TH503", "1", 0.0, 0.0, 0.3)],
                keepouts=[pin_names(4.3, y, 2.1), pin_names(12.4, y, 2.1), pin_names(20.2, y, 1.6), pin_names(27.3, y, 1.6)])


def analog(c):
    W, H = 38.0, 26.5
    fixed = {"J600": (2.1, 4.4, 0), "J601": (W - 4.7, 4.4, 0), "U600": (14.0, 8.6, 0), "U601": (24.0, 8.6, 0)}
    s = []
    for u, k in (("U600", 0), ("U601", 4)):
        s += [("C%d" % (600 + k), "1", u, "15", 4), ("C%d" % (601 + k), "1", u, "26", 4), ("C%d" % (602 + k), "1", u, "24", 4), ("C%d" % (603 + k), "1", u, "14", 3)]
    s += [("R601", "1", "U600", "20", 1), ("R602", "1", "U601", "20", 1)]
    for i in range(16):                                      # the filter capacitor and the lower resistor at the converter's pin, the 1 M nearer the header
        u, pin = "U60%d" % (i // 8), ("29", "32", "1", "4", "5", "8", "9", "12")[i % 8]
        s += [("C%d" % (620 + i), "1", u, pin, 1.0)]
    return tile(c, (W, H), refs(c, 600, 700), fixed, s, planes=("3V3",), weights={"VIN*": 0.4, "AIN*": 1}, margin={"U600": 0.2, "U601": 0.2},
                keepouts=[(6.5, 3.8, 7.2, 23.0), (30.2, 3.8, 31.4, 23.0)])                 # the pins' names


def contacts(c):
    W, H = 29.4, 21.5
    x = W / 2 - 1.27
    return tile(c, (W, H), refs(c, 700, 720), {"J700": (x, 1.9, 0)}, [], weights={"CONT?": 0.2}, keepouts=[(x - 2.5, 1.2, x - 1.8, 20.5), (x + 4.34, 1.2, x + 5.04, 20.5)])      # the pins' names


def expander12(c):
    """The 12 V outputs' and the contacts' expander, beside the contacts."""
    return tile(c, (12.5, 12.0), ["U502", "C502"], {"U502": (6.25, 6.0, 0)}, [("C502", "1", "U502", "21", 4)], planes=("3V3",), margin={"U502": 0.8})


def io_a(c):
    """Between the USB-A ports and their hub: their expander, their multiplexer with the temperatures' and the rails' dividers, the hubs' resets."""
    s = [("C500", "1", "U500", "21", 4), ("C505", "1", "U505", "24", 4), ("C506", "1", "U505", "1", 1)]
    return tile(c, (21.0, 17.6), ["U500", "C500", "U505", "C505", "C506", "R198", "R199"] + ["R%d" % n for n in range(500, 508)] + ["C%d" % n for n in range(509, 515)],
                {}, s, planes=("3V3", "5V"), margin={"U500": 0.8, "U505": 0.5})


def io_c(c):
    """Above the USB-C ports, left of their hub: the two expanders of what is on their CC and data lines, the one of their two sources
    and of the supplies, their multiplexer, and the CC lines' clamps."""
    s = [("C501", "1", "U501", "21", 4), ("C503", "1", "U503", "21", 4), ("C504", "1", "U504", "24", 4), ("C507", "1", "U506", "24", 4), ("C508", "1", "U506", "1", 1),
         ("C530", "1", "D530", "5", 4), ("C531", "1", "D531", "5", 4)]
    return tile(c, (30.5, 17.6), ["U501", "C501", "U503", "C503", "U504", "C504", "U506", "C507", "C508"] + refs(c, 530, 540), {}, s, planes=("3V3", "5V"),
                margin={"U501": 0.8, "U503": 0.8, "U504": 0.5, "U506": 0.5})


PORTS_BELOW = [(7.4, 13.0, 12.6, 20.5), (0, 19.6, 20.0, 20.5)]        # the four pairs going down to the ports, and their way to the sides


def tiles(c):
    T = dict(usba=usba(c), usbc=usbc(c), out12=out12(c), supply=supply(c), pc=pc(c), intake=intake(c), buck5=buck5(c), buck3=buck3(c), controller=controller(c), probe=probe(c),
             strip=strip(c), analog=analog(c), contacts=contacts(c), expander12=expander12(c), io_a=io_a(c), io_c=io_c(c),
             h0=hub(c, 120, (20.0, 20.5), 90), hs=hub(c, 140, (19.0, 25.0), 0), ha=hub(c, 160, (20.0, 20.5), 90, PORTS_BELOW), hc=hub(c, 180, (20.0, 20.5), 90, PORTS_BELOW))
    return T
