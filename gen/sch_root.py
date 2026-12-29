#!/usr/bin/env python3
"""The root sheet, a block diagram: the controller's sheet on the left, the others in a column facing it, each a coloured
box that says what it does, shows its chain in small boxes, and names its page.

A net between the controller and one other sheet is a straight wire. A net on three sheets or more (the two I2C buses) is
a vertical rail in the field between them, with a dot where a sheet joins it. A net between two sheets of the column is a
rail on the column's right. Each net is named once, by a small global label, so that KiCad's name for it is the model's.
Supplies are power symbols on every sheet: here each box says in a corner which it takes.
"""
import collections, re
import kisch, sch

G = 2.54
HUB = "control"
ORDER = ["upstream", "probes", "usba", "usbc", "supplies", "out12", "power", "inputs"]
USB, PWR, SEE, RUN = (255, 233, 204), (255, 247, 200), (218, 240, 218), (226, 224, 246)
KEY = [(RUN, "control"), (USB, "USB"), (PWR, "power"), (SEE, "measuring, contacts")]
# colour, title, one line, the chain drawn in it, the supplies it takes
BOX = {
    "control": (RUN, "CONTROL", "Takes the PC's commands and carries them out.", ["RP2354A:\nthe program", "two I2C buses", "five expanders:\n80 lines out", "monitors' alarms:\nno program", "two multiplexers:\n30 levels in"], "3.3 V, 5.1 V"),
    "upstream": (USB, "THE PC'S SIDE AND THE HUBS", "One cable from the PC, cut by an isolator. Behind it four hubs give eleven USB devices.", ["USB-C\nfrom the PC", "isolator\n3.75 kV", "first hub", "three hubs"], "3.3 V"),
    "probes": (USB, "TWO DEBUG PROBES", "Load and halt a board's processor, and read its serial port.", ["RP2354A\ndebugprobe", "100 ohm,\n1.8 V buffers", "SWD and UART\nsockets"], "3.3 V"),
    "usba": (USB, "USB PORTS 1 TO 4, TYPE A", "Plug a board in and out by a command: its 5 V and its data, each by itself.", ["5.1 V", "fuse", "meter", "data switch", "USB-A\nsocket"], "5.1 V, 3.3 V"),
    "usbc": (USB, "USB PORTS 5 TO 8, TYPE C", "As type A, with up to 3 A, the CC wires under control, and a programmable supply as a second source on the same socket.",
             ["5.1 V or\na supply", "two fuses,\ninterlock", "meter", "data switch,\nCC pull-ups", "USB-C\nsocket"], "5.1 V, 3.3 V"),
    "supplies": (PWR, "FOUR PROGRAMMABLE SUPPLIES", "0.8 to 20 V, up to 5 A and 60 W each, out of the 12 V.", ["12 V", "buck-boost\nconverter", "meter", "jack and\nterminal"], "12 V, 5.1 V, 3.3 V"),
    "out12": (PWR, "EIGHT 12 V OUTPUTS", "3 A each, 8 A together, switched and measured.", ["12 V", "fuse", "meter", "jack"], "12 V, 5.1 V, 3.3 V"),
    "power": (PWR, "THE 12 V INPUT AND THE RAILS", "One supply feeds the whole bench side. A wrong one is kept out.", ["XT60, fuse", "ideal diode,\ncut-off", "meter:\n12 V bus", "converters:\n5.1 and 3.3 V"], "12 V"),
    "inputs": (SEE, "VOLTAGE INPUTS, CONTACTS, QWIIC", "What a meter, a finger on a button and a sensor cable do.", ["16 inputs\n+-35 V", "two 24-bit\nconverters", "8 photo-\nrelays", "2 Qwiic\nsockets"], "3.3 V"),
}
# what each bundle between the controller and a sheet carries, and what the rails on the right carry
CARRIES = {"upstream": "USB, resets, \"a PC is there\"", "probes": "restart, load", "usba": "enables, data, exchange; levels back", "usbc": "enables, unlock, CC, data; levels back",
           "supplies": "enables", "out12": "enables, the lights' data", "power": "all off", "inputs": "SPI, contacts, Qwiic"}


# the main reason of each page, and in the controller's box the rules of the whole unit
WHY = {
    "control": ["OFF WITH NO PROGRAM\nEvery enable is held low by a resistor. A blank, crashed or restarting controller switches nothing on.",
                "PROTECTED WITHOUT A PROGRAM\nThe fuses of ports and 12 V outputs open by themselves; a supply's converter limits itself. Each monitor's alarm pulls its outlet's enable low by a wire.",
                "ON WHILE THE CONTROLLER RESTARTS\nThe expanders hold their lines. A long test on the bench survives a new program in the controller, unless you chose that all goes off when the PC is gone.",
                "ONE WIRE FOR ALL OFF\nA button, the controller and two alarms can pull it. It resets every expander at once.",
                "ALL TWENTY OUTLETS ARE MEASURED\nVoltage and current of each port, supply and output, so that a program can judge what it did."],
    "upstream": ["WHY THE ISOLATOR\nA short or a wrong voltage on a board, up to the 60 V this unit promises, stops at a gap in the copper. No wire leads on to the PC."],
    "probes": ["WHY BUILT IN\nBehind the same isolator as the boards, and the controller can restart a probe that hangs, or make it wait for a new program from the PC."],
    "usba": ["WHY A SWITCH FOR THE DATA TOO\nA board often must be powered without USB, or be unplugged from the PC while it stays powered. And D+ and D- can be exchanged, for a board that has them wrong."],
    "usbc": ["WHY THE CC WIRES ARE UNDER CONTROL\nThey tell a board that it may take 0.5, 1.5 or 3 A. Here a test can offer each, or none, and see what the board makes of it. Reading them back says which way up the plug is and whether the board has its 5.1 kohm resistors.",
             "WHY A SECOND SOURCE\nSome boards take 9, 12 or 20 V through USB-C. With Power Delivery the board would ask and this unit answer, by one more chip and program. To bring a board up that is not needed: here a command gives it.",
             "WHY AN INTERLOCK\nThe second source cannot pass more than about 5.7 V unless a command has unlocked that port. The lock is a comparator in the fuse, not the program."],
    "supplies": ["WHY UP AND DOWN\nOne converter gives 1.8 V and 20 V, so the supply need not be chosen before the board is known. The current limit is set by command and works in the converter itself."],
    "out12": ["WHY A FUSE EACH\nA short on one jack takes one jack down. The others stay on; the 12 V bus dips for about a microsecond."],
    "power": ["WHY TWO RAILS FROM 12 V\nThe chips' 3.3 V does not hang on the ports' 5.1 V: a short on a port cannot stop the controller."],
    "inputs": ["WHY 1 Mohm AND PHOTO-RELAYS\nA test wire on the wrong pin does little: an input takes microamperes, from -44 to +60 V, and an open contact has no wire to this unit's ground."],
}


def key(n):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", n)]


def _wrap(s, width, size):
    """Lines of s no wider than width mm at this size (kisch's own widths)."""
    out, line = [], ""
    for w in s.split():
        t = (line + " " + w).strip()
        if line and kisch.text_w(t, size) * 1.05 > width:
            out.append(line)
            line = w
        else:
            line = t
    return out + ([line] if line else [])


def plan(cross, x0=25.4, y0=63.5, hub_w=96.52, box_w=215.9):
    order = [s for s in ORDER if any(s in ss for ss in cross.values())]
    assert set().union(*cross.values()) <= set(order) | {HUB}, "a sheet the root does not know"
    one = {n: next(iter(ss - {HUB})) for n, ss in cross.items() if HUB in ss and len(ss) == 2}
    many = {n: ss for n, ss in cross.items() if HUB in ss and len(ss) > 2}
    side = {n: ss for n, ss in cross.items() if HUB not in ss}
    rails = sorted(many, key=key)
    y, boxes, ly, ry = y0, {}, {}, {}
    hub_y = {}
    for n in rails:                                         # the rails leave the control sheet above everything else
        hub_y[n] = y + 2 * G
        y += G
    y += 7 * G
    field = (len(rails) + 5) * G + 58.42
    xb = x0 + hub_w + field
    for s in order:
        left = [n for n in rails if s in many[n]] + sorted((n for n, t in one.items() if t == s), key=key)
        right = sorted((n for n, ss in side.items() if s in ss), key=lambda n: (min(order.index(t) for t in side[n]), max(order.index(t) for t in side[n]), key(n)))
        for k, n in enumerate(left):
            ly[s, n] = y + (k + 1) * G
            if n in one:
                hub_y[n] = ly[s, n]
        for k, n in enumerate(right):
            ry[s, n] = y + (k + 1) * G
        h = max(max(len(left), len(right)) + 1, 25) * G
        boxes[s] = (xb, y, box_w, h)
        y += h + 5 * G
    xr = {n: xb - (len(rails) + 1 - k) * G for k, n in enumerate(rails)}
    far = lambda n: (max(order.index(t) for t in side[n]) - min(order.index(t) for t in side[n]), [-ord(c) for c in n])        # noqa: E731
    xs = {n: xb + box_w + 27.94 + k * G for k, n in enumerate(sorted(side, key=lambda n: (far(n)[0], min(order.index(t) for t in side[n]), key(n))))}
    return dict(order=order, boxes=boxes, hub=(x0, y0, hub_w, y - 5 * G - y0), one=one, many=many, side=side, ly=ly, ry=ry, hub_y=hub_y, xr=xr, xs=xs,
                width=xb + box_w + 27.94 + len(side) * G + 10.16, height=y - 5 * G)


def _arrow(root, x0, y0, x1, y1):
    """A straight arrow, level or upright, its head filled: a drawing off the grid, no wire."""
    d = 1 if x1 + y1 > x0 + y0 else -1
    head = [(x1, y1), (x1 - 2.4 * d, y1 - 1.1), (x1 - 2.4 * d, y1 + 1.1), (x1, y1)] if y0 == y1 else [(x1, y1), (x1 - 1.1, y1 - 2.4 * d), (x1 + 1.1, y1 - 2.4 * d), (x1, y1)]
    for pts, fill in (([(x0, y0), (x1, y1)], "none"), (head, "outline")):
        root.body.append('\t(polyline (pts %s) (stroke (width 0.35) (type default)) (fill (type %s)) (uuid %s))'
                         % (" ".join("(xy %.4f %.4f)" % q for q in pts), fill, kisch.q(root._u("arrow", fill, x0, y0, x1, y1))))


def _chain(root, x, y, words, w, h, gap, down=False):
    """The small boxes of a chain, an arrow between each two."""
    for i, t in enumerate(words):
        xx, yy = (x, y + i * (h + gap)) if down else (x + i * (w + gap), y)
        root.rect(xx, yy, w, h, style="solid", width=0.3)
        lines = t.split("\n")
        for k, line in enumerate(lines):
            root.text(xx + (w - kisch.text_w(line, 2.2) * 1.03) / 2.0, yy + h / 2 + 1.0 + (k - (len(lines) - 1) / 2) * 3.6, line, size=2.2)
        if i and not down:
            _arrow(root, xx - gap + 0.8, yy + h / 2, xx - 0.6, yy + h / 2)


def draw(root, P, shapes, titles, pages):
    """Put the block diagram on the kisch.Sch root. shapes: {(sheet, net): the hierarchical label's shape}. Returns the problems found."""
    bad = []

    def name(x, y, n):
        root.wire(x, y, x, y - G / 2)
        root.glabel(x, y - G / 2, n, shape="passive", rot=0, size=0.8)
    x0, y0, w, h = P["hub"]
    sh = lambda s, n: shapes.get((s, n), "passive")                                                        # noqa: E731

    def words(s, x, y, room, chain_w, chain_h, gap, top, bottom, down=False, size=2.3):
        colour, head, says, chain, takes = BOX[s]
        yy = top + 7.6
        for t in _wrap(head, room, 3.8):
            root.text(x, yy, t, size=3.8, bold=True)
            yy += 6.0
        for t in _wrap(says, room, 2.2):
            root.text(x, yy, t, size=2.2)
            yy += 3.8
        root.text(x, yy, "page %s        takes %s" % (pages[s], takes) if not down else "page %s" % pages[s], size=1.9, italic=True)
        yy += 2.4
        need = len(chain) * chain_h + (len(chain) - 1) * gap if down else chain_h
        if yy + need > bottom - 1.0:
            bad.append("root: the words in %s run %.0f mm into its lower edge" % (s, yy + need - bottom + 1.0))
        wide = chain_w if down else len(chain) * chain_w + (len(chain) - 1) * gap
        if wide > room:
            bad.append("root: the chain in %s is %.0f mm too wide" % (s, wide - room))
        _chain(root, x, yy + 1.0, chain, chain_w, chain_h, gap, down)
        yy += 1.0 + need + 3.81
        for text in WHY[s]:                                 # the main reasons, in blue, under the chain
            _, hh = root.note(x - 0.27, yy, "\n".join("\n".join(_wrap(q, room / 1.15 - 4.0, size)) for q in text.split("\n")), size=size, cols=200, color=sch.WHY)
            yy += hh + 5.08
        if yy - 5.08 > bottom - 1.0:
            bad.append("root: the reasons in %s run %.0f mm into its lower edge" % (s, yy - 5.08 - bottom + 1.0))

    root.sheet(x0, y0, w, h, titles[HUB], HUB + ".kicad_sch", pages[HUB], fill=BOX[HUB][0], name_at=(x0 + 0.5, y0 + h + 4.8), name_size=1.27, file_at=(x0, y0 + h + 0.8),
               pins=[(n, sh(HUB, n), "r", yy - y0) for n, yy in sorted(P["hub_y"].items(), key=lambda t: t[1])])
    words(HUB, x0 + 3.81, y0, 72.0, 58.42, 13.97, 6.35, y0, y0 + h, down=True, size=2.6)
    for s in P["order"]:
        bx, by, bw, bh = P["boxes"][s]
        ps = [(n, sh(s, n), "l", yy - by) for (t, n), yy in P["ly"].items() if t == s] + [(n, sh(s, n), "r", yy - by) for (t, n), yy in P["ry"].items() if t == s]
        root.sheet(bx, by, bw, bh, titles[s], s + ".kicad_sch", pages[s], pins=ps, fill=BOX[s][0], name_at=(bx + 0.5, by + bh + 4.8), name_size=1.27, file_at=(bx, by + bh + 0.8))
        nl = max([kisch.text_w(n, 1.27) for n, _, side, _ in ps if side == "l"] + [1.0]) + 4.0
        nr = max([kisch.text_w(n, 1.27) for n, _, side, _ in ps if side == "r"] + [1.0]) + 3.0
        words(s, bx + nl, by, bw - nl - nr, 29.21, 12.7, 6.35, by, by + bh)
        lines = [yy for (t, n), yy in P["ly"].items() if t == s and n in P["one"]]
        if lines and s in CARRIES:
            for i, t in enumerate(reversed(_wrap(CARRIES[s], 56.0, 1.7))):
                root.text(x0 + w + 2.0, min(lines) - 3.4 - i * 2.9, t, size=1.7, italic=True)
    for n, s in P["one"].items():
        root.wire(x0 + w, P["hub_y"][n], P["boxes"][s][0], P["hub_y"][n])
        name(x0 + w + 2 * G, P["hub_y"][n], n)
    for rails, xs, ys, start in ((P["many"], P["xr"], P["ly"], True), (P["side"], P["xs"], P["ry"], False)):
        for n, ss in rails.items():
            x = xs[n]
            yy = sorted(ys[s, n] for s in ss if s != HUB)
            for s in ss:
                if s != HUB:
                    bx, by, bw, bh = P["boxes"][s]
                    root.wire(x, ys[s, n], bx if start else bx + bw, ys[s, n])
            if start:
                root.wire(x0 + w, P["hub_y"][n], x, P["hub_y"][n])
                yy = [P["hub_y"][n]] + yy
                name(x0 + w + 2 * G, P["hub_y"][n], n)
            else:
                name(P["boxes"][P["order"][0]][0] + P["boxes"][P["order"][0]][2] + 2 * G, yy[0], n)
            root.wire(x, yy[0], x, yy[-1])
            for q in yy[1:-1]:
                root.junction(x, q)
    if P["many"]:
        root.text(x0 + w + 2.0, min(P["hub_y"].values()) - 3.4, "two I2C buses, to every monitor", size=1.7, italic=True)
    # what the rails on the right carry, at the box where they start
    bx, by, bw, bh = P["boxes"][P["order"][0]]
    first = {}
    for n, ss in P["side"].items():
        a = min(ss, key=P["order"].index)
        what = "USB pairs" if a == "upstream" and n != "PG_3V3" else "3.3 V is good" if n == "PG_3V3" else "SUP1 to SUP4: second source" if n.startswith("SUP") else None
        if what:
            y = min(P["ry"][s, n] for s in ss)
            if what not in first or y < first[what][1]:
                first[what] = (bx + bw + 1.5, y)
    if "USB pairs" in first:
        root.text(first["USB pairs"][0], first["USB pairs"][1] - 3.6, "USB pairs, to the probes and the ports", size=1.7, italic=True)
    return bad
