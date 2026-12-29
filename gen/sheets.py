#!/usr/bin/env python3
"""The sheets, drawn by hand with gen/sch.py's toolbox: a view of the model, compared with it pin by pin.

Every copy of a repeated cell is drawn by one function, so the copies differ only in their names. Distances are in grid
steps of 2.54 mm (G) from the cell's corner.
"""
import collections
import design
import pins
import sch
from sch import *      # noqa: F401,F403

G = 2.54
V_ = design.V


def name_v(x, y, net, size=1.0):
    """A vertical wire's name: a small label standing on the wire, reading to the right."""
    port(x, y, net, face="right", size=size)


def row(refs, x, y, pitch=4 * G, x0=None, **kw):
    """Parts hanging from a line that runs right from (x, y); returns the line's end."""
    xe = x if x0 is None else x0
    for k, r in enumerate(refs):
        xc = (x if x0 is None else x0) + k * pitch
        W((xe if k else x, y), (xc, y))
        down(r, xc, y, **kw)
        xe = xc
    return xe


def flagged(net, x, y, up=G):
    W((x, y), (x, y - up))
    flag(net, x, y - up)


def led(name, x, y):
    """An RGB LED with its capacitor, its DIN pin at (x, y)."""
    i = pins.LEDS.index(name)
    d = chip(the("WS2812B-2020", DI="LED_%d" % i), x, y, pin="DI")
    decouple(d, ["VDD"], [part("C", "5V", "GND", "100n")], side=+1, rise=3 * G)
    finish(d, stub=2 * G, size=1.0)
    return d


def part_of(value, lo, n=100):
    """The one part of this value among the numbers lo to lo + n - 1: for a box that names it."""
    got = [r for r, i in sch.M.parts.items() if i.type.value == value and lo <= int("".join(ch for ch in r if ch.isdigit())) < lo + n]
    assert len(got) == 1, (value, got)
    return got[0]


def page_title(text_, sub, size=2.0):
    """The page's name, one line of what it does, the colours' key. size: the boxes' letters on this page, mm; larger on a large page."""
    sch.SIZE = size
    title(25.4, 25.4, text_, sub=sub)


# ---- the electronic fuse and what surrounds it --------------------------------------------------------------------------
def fuse(name, x, y, vin, src, ovlo=None, alert_at=None, r_ilm=None):
    """TPS259474L with its input pin at (x, y). The enable comes from the left; its node runs down at x - 5 G to the row
    alert_at for the monitor's alarm. Returns the chip."""
    en = "ENA_" + name
    u = chip(the("TPS259474L", EN=en), x, y, pin="IN", words="top")
    a = xy(u, "IN")
    if vin.startswith("SUP"):
        W(a, (a[0] - 16 * G, a[1]))
        down(part("C", vin, "GND", "22u"), a[0] - 13 * G, a[1], text="left")
        port(a[0] - 16 * G, a[1], vin, face="left", shape="input")
    else:
        W(a, (a[0] - 6 * G, a[1]))
        flagged(vin, a[0] - 6 * G, a[1])
    down(part("C", vin, "GND", "1u"), a[0] - 2 * G, a[1], text="left")
    e = xy(u, "EN")
    n = (e[0] - 5 * G, e[1])
    W(e, n)
    down(part("R", en, "GND"), e[0] - 2 * G, e[1])
    globals_tag(e[0] - 2 * G, e[1], en)
    q = ser(part("R", src, en), n[0], n[1], dx=-1)
    port(q[0], q[1], src, face="left", shape="input")
    if alert_at is not None:
        W(n, (n[0], alert_at))
    if ovlo:
        o = xy(u, "OVLO")
        m = (o[0] - 2 * G, o[1])
        W(o, m)
        down(part("R", ovlo, "GND"), m[0], m[1])
        t = part("R", vin, ovlo)
        if vin.startswith("SUP"):
            top = vser(t, m[0], m[1], dy=-1)
            W(top, (top[0], top[1] - G / 2))
            top = (top[0], top[1] - G / 2)
            port(top[0], top[1], vin, face="left", shape="input", size=1.0)
        else:
            up(t, m[0], m[1])
        tag(o[0] - G, o[1], ovlo, up=False, size=1.0)
    for pin, kind in (("DVDT", "C"), ("ILM", "R"), ("ITIMER", "C")):
        p = xy(u, pin)
        net = netof(u.ref, pin)
        down(part(kind, net, "GND"), p[0], p[1], drop=2 * G)
        name_v(p[0], p[1] + G, net)
    grounds(u, ["GND", "PGTH"])
    return u


def globals_tag(x, y, net):
    tag(x, y, net, up=True, right=False, size=1.0)


def shunt_and_monitor(net_a, net_b, x, y, value, drop=7 * G):
    """From (x, y) on net_a: the shunt lying on the line, the monitor under it, both ends wired. Returns (the far end, the
    monitor)."""
    far = ser(part("R", net_a, net_b, value), x, y, lead=2 * G)
    left = (far[0] - 3 * G, y)
    ref = the("INA226", **{"IN+": net_a, "IN-": net_b})
    u = chip(ref, left[0], y + drop, pin="IN+")
    W(left, xy(u, "IN+"))
    W(far, xy(u, "IN-"))
    v = xy(u, "VBUS")
    if netof(ref, "VBUS") == net_b:
        W(v, (v[0], v[1] - 2 * G), (far[0], v[1] - 2 * G))
        J(far[0], v[1] - 2 * G)
    s = xy(u, "VS")
    W(s, (s[0] + 6 * G, s[1]))
    flagged("3V3", s[0] + 2 * G, s[1])
    down(part("C", "3V3", "GND", "100n"), s[0] + 6 * G, s[1])
    return far, u


def guard(net, x, y, caps=()):
    """What protects an output: TVS, Schottky, bleeder, capacitors, hanging from the line. Returns the line's end."""
    refs = [part("D", net, "GND", "SMF20A"), part("D", net, "GND", "SS34")]
    refs += [part("R", net, "GND")] + [part("C", net, "GND", v) for v in caps]
    return row(refs, x, y, pitch=5 * G)


# ---- the 12 V outputs ------------------------------------------------------------------------------------------------------
def out12_cell(n, x, y):
    tile(2000 + 100 * n)
    t, out = "P%d" % n, "OUT%d" % n
    al = y + 32 * G
    u = fuse(t, x, y, "12V", "EN_12V%d" % n, alert_at=al)
    o = xy(u, "OUT")
    W(o, (o[0] + 4 * G, o[1]))
    tag(o[0] + G, o[1], t + "_SW", size=1.0)
    far, m = shunt_and_monitor(t + "_SW", out, o[0] + 4 * G, o[1], "20m")
    a = xy(m, "ALERT")
    n0 = xy(u, "EN")[0] - 5 * G
    W(a, (a[0] - G, a[1]), (a[0] - G, al), (n0, al))
    tag(far[0] + 2 * G, o[1], out, size=1.0)
    W(far, (far[0] + 9 * G, o[1]))
    e = guard(out, far[0] + 9 * G, o[1], ["22u"])
    j = chip(the("5.5x2.1", TIP=out), e + 10 * G, o[1], pin="TIP")
    W((e, o[1]), xy(j, "TIP"))
    led("12V%d" % n, e - 2 * G, o[1] + 16 * G)
    for h in (u, m, j):
        finish(h, stub=2 * G, size=1.0)
    return u, m, j


def fuse_words(ref, r, amps, what):
    return "%s, a TPS259474L: an electronic fuse. It is a switch that watches its own current and opens by itself.\n- ILM, %s: %s\n- DVDT, 4.7 nF: the output rises at %.2f V in a " \
           "millisecond.\n- ITIMER, 2.2 nF: up to twice the limit is allowed for about 2 ms.\n- After a trip it stays open until its enable has been low." % (ref, design.fmt_r(r), what % amps, 2000 / 4700.0)


def monitor_words(ref, shunt, where):
    return "%s, an INA226: it measures the voltage at the %s, and the current by what falls across %s. The firmware writes the limit into it. Past the limit its ALERT pulls the fuse's enable low." % (ref, where, shunt)


CW, CH = 233.68, 116.84         # one 12 V output's frame, mm


def draw_out12(c):
    page_title("Eight switched 12 V outputs: 3 A each, 8 A together",
               "Each jack has a fuse that opens by itself, a meter, and a light. Nothing is on until a program says so. All eight are alike: output 1 is explained, the others are drawn the same way.", size=2.3)
    x0, y0 = 20.32, 50.8
    H1 = CH
    chain = "12 V bus -> electronic fuse -> meter -> jack"
    hs = {}
    for n in range(1, 9):
        if n == 1:
            fx, fy, w = x0, y0, 3 * CW + 2 * 7.62
        else:
            r, col = divmod(n - 2, 3)
            fx, fy, w = x0 + col * (CW + 7.62), y0 + (r + 1) * (CH + 7.62), CW
        hs[n] = out12_cell(n, fx + 45.72, fy + 30.48)
        section(fx, fy, w, CH, "OUTPUT %d" % n, chain)
    u, m, j = hs[1]
    ilm, gp = 3334 / V_["R_ILM_12V"], [q for q, i in sch.M.parts.items() if i.type.value in ("SMF20A", "SS34") and "OUT1" in i.net.values()]
    y = y0 + 30.48
    jb = box_of(j)
    sig(xy(u, "OUT")[0] + 6 * G, y0 + 12.7, "60 mV at 3 A", at=(xy(u, "OUT")[0] + 5 * G, y), cols=20)
    sig(jb[0] - 14 * G, y0 + 12.7, "12 V, 3 A", at=(jb[0] - 5 * G, y), cols=20)
    nx, nw = x0 + CW + 5.08, 2 * CW + 7.62
    low = shelf(nx, y0 + 15.24, nw,
                (NOTE, fuse_words(u.ref, V_["R_ILM_12V"], ilm, "it opens at %.1f A."), 50),
                (NOTE, monitor_words(m.ref, "20 mohm", "jack"), 42),
                (NOTE, "%s, a clamp, takes what passes 22 V: a spark, a surge.\n%s, a Schottky diode, keeps the jack from going far below ground when the current in a long cable has to stop. The fuse is made for 0.8 V below, for a microsecond; by simulation it sees up to 2.8, as in its maker's own circuit.\n4.7 kohm empty the capacitor when the output is off." % tuple(sorted(gp, key=lambda q: sch.M.parts[q].type.value)), 48),
                (WHY, "WHY TWO LIMITS\nThe monitor's is the one that a command sets, up to %.1f A. It acts within 5 ms, slowly on purpose: a board that fills its capacitors may draw more for a moment. The fuse's %.1f A is a resistor. It needs no program, and has a dead short down to that within a microsecond; the monitor then switches off." % (V_["MOST_A"]["OUT12"], ilm), 50),
                (WHY, "WHY EVERYTHING IS OFF AT FIRST\nThe enable comes from an expander, a chip whose lines are inputs after power-up and after ALL OFF. Then 100 kohm hold the enable low. No program has to run for that.", 42),
                (WHY, "WHY 10 kohm BEFORE THE ENABLE\nThe expander may still be driving it high when the alarm comes. Through 10 kohm the alarm wins.", 40),
                (WHY, "WHY SUCH A SLOW RISE\nA board with 1000 uF takes only 0.43 A while it fills, so nothing trips when it is switched on. 12 V are there after 28 ms.", 42),
                (WHY, "WHY A FUSE THAT ALSO BLOCKS BACKWARDS\nA board may have a battery, or a second supply. Its current must not come back into the 12 V bus and from there into the other boards.", 44))
    low = shelf(nx, low + G, nw,
                (WARN, "3 A EACH, 8 A FOR ALL EIGHT\nThe firmware keeps the sum. The limit can be set to %.1f A, so that 3 A pass it. The jack takes plugs of 5.5 x 2.1 mm, centre positive." % V_["MOST_A"]["OUT12"], 44),
                (WARN, "THE VOLTAGE IS THE BENCH SUPPLY'S\nNothing here regulates. The input's cut-off lets up to 16.1 V through at the worst.", 44))
    lb = x0 + 45.72
    note(xy(m, "IN+")[0] + 24 * G, y + 25 * G, "The light: green, told to be on; yellow, told to be off but a voltage stands there; red, it went off by itself.", cols=36)
    tx, ty = x0 + CW + 7.62, y0 + 3 * (CH + 7.62)
    low = shelf(tx + 7.62, ty + 15.24, 2 * CW - 7.62,
                (NOTE, "The eight circuits differ only in names. Expander X3, on the page of the controller, gives the enables EN_12V1 to EN_12V8. The monitors are all on I2C bus B; A1 and A0 choose the address, for outputs 1 to 8:\n"
                 + ", ".join("0x%02X" % pins.MONITOR["12V%d" % n][1] for n in range(1, 9)) + ".", 58),
                (NOTE, "The lights of the board are one chain: each takes its colour from the data and hands the rest on to the next.", 40),
                (NOTE, "ALL OFF, by its button, by the controller or by an alarm of the input or the 5 V rail, resets the expander, and the eight outputs drop together.", 40))
    section(tx, ty, 2 * CW + 7.62, low + 5.08 - ty, "WHICH IS WHICH")


# ---- the USB ports -----------------------------------------------------------------------------------------------------------
def data_switch(n, x, y):
    """The data switch with its pin D1+ at (x, y); returns the chip."""
    u = chip(the("TS5USBC402"), x, y, pin="D1_P")
    for a, b, net in (("D1_P", "D2_N", "HD%d_DP" % n), ("D1_N", "D2_P", "HD%d_DM" % n)):
        p, q = xy(u, a), xy(u, b)
        W(q, (q[0] - 3 * G, q[1]), (q[0] - 3 * G, p[1]))
        W(p, (p[0] - 6 * G, p[1]))
        J(p[0] - 3 * G, p[1])
        port(p[0] - 6 * G, p[1], net, face="left", shape="bidirectional", size=1.0)
    decouple(u, ["VCC"], [part("C", "3V3", "GND", "100n")], side=+1)
    o = xy(u, "OE")
    k = (o[0] - 5 * G, o[1])
    W(o, k)
    port(k[0], k[1], "DATA_OFF%d" % n, face="left", shape="input", size=1.0)
    s1, s2 = xy(u, "SEL1"), xy(u, "SEL2")
    W(s2, (s2[0] - 2 * G, s2[1]), (s2[0] - 2 * G, s1[1]))
    W(s1, (s1[0] - 5 * G, s1[1]))
    J(s1[0] - 2 * G, s1[1])
    port(s1[0] - 5 * G, s1[1], "SWAP%d" % n, face="left", shape="input", size=1.0)
    down(part("R", "SWAP%d" % n, "GND"), s1[0] - 4 * G, s1[1], text="left")
    return u, part("R", "3V3", "DATA_OFF%d" % n), (o[0] - 4 * G, o[1])


def port_data(n, x, y, jx):
    """Data: the switch, the clamps, the two level taps, to the connector whose pins are at jx. Returns (switch, the rows'
    ys)."""
    dp, dm = "J%d_DP" % n, "J%d_DM" % n
    u, pull, at = data_switch(n, x, y)
    a, b = xy(u, "D_P"), xy(u, "D_N")
    for p, net, dy, lvl in ((a, dp, -8, "DP%d_LVL" % n), (b, dm, +8, "DM%d_LVL" % n)):
        W(p, (jx, p[1]))
        xe = p[0] + 5 * G
        down(part("D", net, "GND", "PESD24VF1BL"), xe, p[1])
        tag(p[0] + G, p[1], net, size=1.0)
        xt = p[0] + 11 * G
        tee(xt, p[1])
        W((xt, p[1]), (xt, p[1] + dy * G))
        q = ser(part("R", net, lvl), xt, p[1] + dy * G)
        W(q, (q[0] + 4 * G, q[1]))
        down(part("C", lvl, "GND"), q[0] + G, q[1])
        port(q[0] + 4 * G, q[1], lvl, face="right", shape="output", size=1.0)
    return u, pull, at, (a[1], b[1])


def usba_cell(n, x, y):
    tile(1000 + 100 * n)
    t, vb, sw = "U%d" % n, "VBUS%d" % n, "VBSW%d" % n
    al = y + 32 * G
    u = fuse(t, x, y, "5V", "EN_USB%d" % n, ovlo="OV_" + t, alert_at=al)
    o = xy(u, "OUT")
    W(o, (o[0] + 4 * G, o[1]))
    tag(o[0] + G, o[1], sw, size=1.0)
    far, m = shunt_and_monitor(sw, vb, o[0] + 4 * G, o[1], "20m")
    a = xy(m, "ALERT")
    n0 = xy(u, "EN")[0] - 5 * G
    W(a, (a[0] - G, a[1]), (a[0] - G, al), (n0, al))
    tag(far[0] + 2 * G, o[1], vb, size=1.0)
    W(far, (far[0] + 9 * G, o[1]))
    e = guard(vb, far[0] + 9 * G, o[1], ["22u"])
    xj = e + 14 * G
    yd = y + 46 * G
    d, pull, at, (ya, yb) = port_data(n, x + 22 * G, yd, xj)
    j = chip(the("USB-A", VBUS=vb), xj, ya, pin="D_P")
    v = xy(j, "VBUS")
    W((e, o[1]), (xj - 2 * G, o[1]), (xj - 2 * G, v[1]), v)
    up(pull, at[0], at[1], rise=G, text="left")
    led("USB%d" % n, e - 3 * G, o[1] + 14 * G)
    for h in (u, m, d, j):
        finish(h, stub=2 * G, size=1.0)
    return u, m, d, j


AW, AH = 233.68, 218.44         # one USB-A port's frame, mm


def fault_boxes(ports):
    """PLAN.md section 4: what a board can do to a port, and what takes it."""
    return [(NOTE, "VBUS SHORTED TO GROUND\nThe port's fuse cuts the current within a microsecond, then holds it at its own limit until the monitor switches the port off, within 5 ms. It stays off. The other ports go on, unless the whole rail passes 10 A.", 54),
            (NOTE, "5 V ON D+ OR D-\nThe data switch opens at about 4.8 V, 5.2 at the most; the hub bears 5.5.", 40),
            (NOTE, "THE BOARD HAS A SUPPLY OF ITS OWN\nThe fuse blocks backwards: nothing comes back into the 5 V rail.", 46),
            (NOTE, "UP TO 20 V ON VBUS\nThe fuse blocks that too, on or off, and the monitor bears 40 V.", 46),
            (WARN, "MORE THAN 20 V ON VBUS\nThe clamp conducts only from 22 V and lets up to 32 V through at its full surge; the fuse bears 26, and 21 where its source is off. It is there for sparks, not for a 24 V supply.", 50)] + ports + \
           [(NOTE, "ANYTHING WORSE\nParts of this unit may die. The PC is behind an isolator, on the page of its side; we claim 60 V until that is tested.", 46)]


def draw_usba(c):
    page_title("USB ports 1 to 4, type A: 5 V and data, switched apart",
               "A program does here what a hand does: plug a board in, unplug it, turn its data wires round. Power and data have a switch each. All four are alike: port 1 is explained, the others are drawn the same way.", size=2.3)
    x0, y0 = 20.32, 50.8
    chain = "5 V -> fuse -> meter -> socket;  hub -> data switch -> socket"
    hs = {}
    for n in range(1, 5):
        fx, fy, w = (x0, y0, 2 * AW + 7.62) if n == 1 else (x0 + (n - 2) * (AW + 7.62), y0 + AH + 7.62, AW)
        hs[n] = usba_cell(n, fx + 45.72, fy + 30.48)
        section(fx, fy, w, AH, "PORT %d" % n, chain)
    u, m, d, j = hs[1]
    y = y0 + 30.48
    ilm = 3334 / V_["R_ILM_USBA"]
    ov = 1.2 * (1 + V_["R_OV_TOP"] / V_["R_OV_BOT"])
    sig(xy(u, "OUT")[0] + 6 * G, y0 + 12.7, "30 mV at 1.5 A", at=(xy(u, "OUT")[0] + 5 * G, y), cols=20)
    sig(xy(u, "OUT")[0] + 27 * G, y0 + 12.7, "5 V, 1.5 A", at=(xy(u, "OUT")[0] + 31 * G, y), cols=20)
    p = xy(d, "D_N")
    sig(p[0] + 23 * G, p[1] + 12 * G, "480 Mbit/s: 0.4 V steps, 90 ohm between the two", at=(p[0] + 25 * G, p[1]), cols=22)
    nx, nw = x0 + AW + 7.62, AW - 5.08
    low = shelf(nx, y0 + 15.24, nw,
                (NOTE, fuse_words(u.ref, V_["R_ILM_USBA"], ilm, "it opens at %.1f A.") + "\n- OVLO: it opens too if the 5 V rail itself passes %.1f V." % ov, 58),
                (NOTE, monitor_words(m.ref, "20 mohm", "socket"), 48),
                (WHY, "WHY A FUSE FOR EACH PORT\nIn a common hub one short can take all ports down. Here it takes one, and the program sees which.", 58),
                (WHY, "WHY TWO LIMITS\nThe monitor's is set by a command and acts within 5 ms. The fuse's is a resistor and needs no program. See output 1 of the 12 V page.", 48),
                (WARN, "THE SOCKET IS MADE FOR 1.5 A\nThe board prints 2 A: a command can set the limit to %.0f, and no further. For hours stay at 1.5." % V_["MOST_A"]["USBA"], 58))
    low = shelf(nx, xy(d, "D_P")[1] - 8 * G, nw,
                (NOTE, "%s, a TS5USBC402: two switches for the pair, in one chip.\n- OE high: both lines are open. 100 kohm hold it there until a program pulls it low.\n- SEL1 and SEL2: D+ and D- change places." % d.ref, 54),
                (WHY, "WHY A SWITCH THAT BEARS 18 V\nA likely accident on a new board is a short from its supply to a data line. This switch opens by itself at about 4.8 V; the hub behind it bears 5.5. In the microsecond before it opens, more can pass.", 50),
                (WHY, "WHY POWER AND DATA APART\nA board can be powered with no PC in sight, as from a charger. Or its data are taken away and given back, which is a cable pulled and plugged, while it stays powered.", 54),
                (WHY, "WHY D+ AND D- CAN CHANGE PLACES\nOne of our own boards had its pair wired the wrong way round. Here a command mends it, and the board can be tested before it is made again.", 50),
                (WHY, "WHY 100 kohm TO A MULTIPLEXER, DP1_LVL AND DM1_LVL\nThe controller reads the level of D+ and of D-. It sees whether a board pulls one of them up, D+ or, if it is a slow device, D-, which is how it says that it is there, without asking the PC. The 1 nF keep the 480 Mbit/s out of the reading.", 54),
                (WARN, "20 V ON A DATA LINE MAY KILL THE SWITCH\n18 V is what it is made for; 20 is its absolute maximum.", 50))
    tx, ty = x0 + 2 * (AW + 7.62), y0
    low = shelf(tx + 7.62, ty + 15.24, AW - 12.7,
                (NOTE, "The four circuits differ only in names. EN_USB, DATA_OFF and SWAP come from expander X1; the pairs HD1 to HD4 from the hub of ports 1 to 4; the levels go to multiplexer 1.", 50),
                (NOTE, "The monitors are all on I2C bus A. A1 and A0 choose the address, for ports 1 to 4:\n" + ", ".join("0x%02X" % pins.MONITOR["USB%d" % n][1] for n in range(1, 5)) + ".", 50))
    section(tx, ty, AW, low + 5.08 - ty, "WHICH IS WHICH")
    ty = low + 12.7
    low = shelf(tx + 7.62, ty + 15.24, AW - 12.7, *fault_boxes([]))
    section(tx, ty, AW, y0 + AH - ty, "WHAT A BOARD CAN DO TO A PORT", "and what takes it")


def usbc_cell(n, x, y):
    tile(1000 + 100 * n)
    t, tv, vb, sw, sup = "U%d" % n, "V%d" % n, "VBUS%d" % n, "VBSW%d" % n, "SUP%d" % (n - 4)
    y2 = y + 44 * G
    al1, al2 = y + 32 * G, y2 + 32 * G
    u = fuse(t, x, y, "5V", "EN_USB%d" % n, ovlo="OV_" + t, alert_at=al1)
    u2 = fuse(tv, x, y2, sup, "EN_PSV%d" % n, ovlo="OV_" + tv, alert_at=al2)
    o, o2 = xy(u, "OUT"), xy(u2, "OUT")
    tag(o[0] + G, o[1], sw, size=1.0)
    xk = o[0] + 2 * G
    W(o2, (xk, o2[1]), (xk, o[1]))
    J(xk, o[1])
    W(o, (xk, o[1]))
    far, m = shunt_and_monitor(sw, vb, xk + 6 * G, o[1], "10m")
    W((xk, o[1]), (xk + 6 * G, o[1]))
    # one alarm turns both sources off: a diode from each enable to the alarm
    n0 = xy(u, "EN")[0] - 5 * G
    b = chip(the("BAT54C"), xk + 6 * G, al1, pin="A1", ref_at=(xk + 9 * G, al1 + 2.9 * G), val_at=(xk + 9 * G, al1 + 3.1 * G), fsize=1.0)
    W((n0, al1), xy(b, "A1"))
    p2 = xy(b, "A2")
    W((n0, al2), (xk + 3 * G, al2), (xk + 3 * G, p2[1]), p2)
    k, a = xy(b, "K"), xy(m, "ALERT")
    W(k, (k[0] + 2 * G, k[1]), (k[0] + 2 * G, al1 - 3 * G), (a[0] - 2 * G, al1 - 3 * G), (a[0] - 2 * G, a[1]), a)
    tag(a[0], al1 - 3 * G, "TRIP%d" % n, size=1.0)
    # the interlock: unless this transistor holds the lock-out pin at ground, above 5.7 V the second fuse stays open
    ov = xy(u2, "OVLO")
    xq, yq = ov[0] - 10 * G, ov[1] + 5.08 + 2 * G
    q = chip(the("2N7002"), xq, yq, ref_at=(xq + 4.0, yq - 0.3), val_at=(xq + 4.0, yq + 0.3), fsize=1.0)
    dq, sq, gq = xy(q, "D"), xy(q, "S"), xy(q, "G")
    W((ov[0] - 2 * G, ov[1]), (dq[0], ov[1]), dq)
    J(ov[0] - 2 * G, ov[1])
    W(sq, (sq[0], sq[1] + G))
    gnd(sq[0], sq[1] + G)
    W(gq, (gq[0] - 4 * G, gq[1]))
    port(gq[0] - 4 * G, gq[1], "UNLOCK%d" % n, face="left", shape="input", size=1.0)
    down(part("R", "UNLOCK%d" % n, "GND"), gq[0] - 2 * G, gq[1], text="left")
    tag(far[0] + 2 * G, o[1], vb, size=1.0)
    W(far, (far[0] + 9 * G, o[1]))
    e = guard(vb, far[0] + 9 * G, o[1], ["22u"])
    xj = e + 30 * G
    yd = y2 + 4 * G
    d, pull, at, (ya, yb) = port_data(n, xk + 26 * G, yd, xj)
    up(pull, at[0], at[1], rise=G, text="left")
    j = chip(the("USB-C", VBUS=vb), xj, ya, pin="A6")
    ps = [xy(j, k_) for k_ in ("A4", "A9", "B4", "B9")]
    bar(ps, xj - 2 * G)
    W((e, o[1]), (xj - 2 * G, o[1]), (xj - 2 * G, ps[0][1]))
    grounds(j, ["A1", "A12", "B1", "B12", "SH"])
    for a_, b_ in (("A6", "B6"), ("A7", "B7")):
        p, q_ = xy(j, a_), xy(j, b_)
        W(q_, (q_[0] - 2 * G, q_[1]), (q_[0] - 2 * G, p[1]))
        J(q_[0] - 2 * G, p[1])
    # each CC line: 2k2, then three pull-ups the expander drives high or leaves open, and a tap to be read
    for w, pin in (("A", "CC1"), ("B", "CC2")):
        cc = "CC%d%s" % (n, w)
        p = xy(j, pin)
        W(p, (p[0] + 5 * G, p[1]))
        tag(p[0] + G, p[1], cc, size=1.0)
        xt = p[0] + 5 * G
        q1 = ser(part("R", cc, cc + "_R"), xt, p[1])
        xb = q1[0] + 6 * G
        W(q1, (xb, q1[1]))
        tag(q1[0] + G, q1[1], cc + "_R", size=1.0)
        down(part("R", cc + "_R", "GND"), q1[0] + 4 * G, q1[1], text="left")
        for i in (1, 2, 3):
            yy = p[1] + (i - 1) * 3 * G
            if i > 1:
                W((xb, yy - 3 * G), (xb, yy))
            z = ser(part("R", cc + "_R", "%s_%d" % (cc, i)), xb, yy)
            port(z[0], z[1], "%s_%d" % (cc, i), face="right", shape="input", size=1.0)
        yy = p[1] + 9 * G
        W((xt, p[1]), (xt, yy))
        J(xt, p[1])
        z = ser(part("R", cc, cc + "_LVL"), xt, yy)
        W(z, (z[0] + 7 * G, z[1]))
        down(part("C", cc + "_LVL", "GND"), z[0] + G, z[1])
        port(z[0] + 7 * G, z[1], cc + "_LVL", face="right", shape="output", size=1.0)
    led("USB%d" % n, e + 6 * G, o[1] + 14 * G)
    for h in (u, u2, m, d, b, q, j):
        finish(h, stub=2 * G, size=1.0)
    return dict(u=u, u2=u2, m=m, d=d, b=b, q=q, j=j)


XW, XH = 363.22, 231.14         # one USB-C port's frame, mm


def draw_usbc(c):
    page_title("USB ports 5 to 8, type C: 5 V at 3 A, or a programmable supply on the same socket",
               "As the type A ports, with two things more: the CC wires, which tell a board how much it may take, and a second source, for boards that want another voltage than 5 V. All four are alike: port 5 is explained.", size=2.7)
    x0, y0 = 20.32, 50.8
    hs = {}
    for n in range(5, 9):
        fx, fy, w = (x0, y0, 2 * XW + 7.62) if n == 5 else (x0 + (n - 6) * (XW + 7.62), y0 + XH + 7.62, XW)
        hs[n] = usbc_cell(n, fx + 53.34, fy + 30.48)
        section(fx, fy, w, XH, "PORT %d" % n, "5 V, or supply %d -> two fuses -> meter -> socket;  hub -> data switch -> socket" % (n - 4))
    h = hs[5]
    u, u2, m, d, b, q, j = (h[k] for k in ("u", "u2", "m", "d", "b", "q", "j"))
    y = y0 + 30.48
    ov = 1.2 * (1 + V_["R_OV_TOP"] / V_["R_OV_BOT"])
    sig(xy(m, "IN+")[0] - 9 * G, y0 + 12.7, "30 mV at 3 A", at=(xy(m, "IN+")[0], y), cols=20)
    sig(xy(m, "IN+")[0] + 20 * G, y0 + 12.7, "5 V, or 2.8 to 20 V", at=(xy(m, "IN+")[0] + 30 * G, y), cols=24)
    nx, nw = x0 + XW + 10.16, XW - 10.16
    low = shelf(nx, y0 + 15.24, nw,
                (NOTE, "Two TPS259474L, electronic fuses, with their outputs joined.\n- %s passes 5 V. It opens at %.2f A, or if the 5 V rail passes %.1f V.\n- %s passes the programmable supply and opens at %.2f A.\n- Both block backwards, so neither source feeds the other." % (u.ref, 3334 / V_["R_ILM_USBC"], ov, u2.ref, 3334 / V_["R_ILM_SUP"]), 58),
                (NOTE, "%s, an INA226, measures for both, across 10 mohm. Past the limit, which a command sets up to %.1f A, its ALERT opens both: %s, two diodes, leads one alarm to two enables and keeps the enables apart." % (m.ref, V_["MOST_A"]["USBC"], b.ref), 50),
                (WARN, "THE INTERLOCK: NO MORE THAN 5 V UNLESS UNLOCKED\nOVLO of %s keeps that fuse open while its supply stands above %.1f V. Only UNLOCK, through %s, takes this away, by a command that names the port, and only until the port goes off or its board is pulled out. A 5 V board is not killed by a voltage that somebody set for another." % (u2.ref, ov, q.ref), 54),
                (WHY, "WHY A SECOND SOURCE, AND NOT USB POWER DELIVERY\nWith Power Delivery the board asks and the source answers. To bring a board up that is not needed, and it is one more chip and program that could be wrong. Here a command, not the board, says what stands on VBUS.", 58),
                (WHY, "WHY THE SECOND FUSE HAS 22 uF AT ITS INPUT\nIts supply is up to 165 mm of copper away. When it cuts off a short at 20 V, 1 uF would not hold its pin.", 50),
                (WARN, "THE SECOND FUSE PASSES NOTHING BELOW 2.7 V\nFor less, use the supply's own jack. Above 20 V nothing is promised here: the clamps conduct from 22 V.", 54))
    low = shelf(nx, xy(d, "D_P")[1] - 13 * G, nw,
                (NOTE, "CC1 and CC2, the two wires that say who gives power and how much. The cable joins one of them, whichever way up the plug is. Pull-ups to 3.3 V make the offer:\n- 36 kohm: 0.5 A.\n- 12 kohm: 1.5 A.\n- 4.7 kohm: 3 A.\n- none: the board sees no host at all.", 58),
                (WHY, "WHY THREE RESISTORS A WIRE, AND ALL THREE TWICE\nAn expander's line drives its resistor high or lets go. One line gives the smallest offer, two the next, all three the largest. Each wire has its own: shared, they would join CC1 to CC2, and an offer of 0.5 A would read as 1.5.", 50),
                (WHY, "WHY 2.2 kohm IN EACH CC WIRE\nIn the plug, CC stands next to VBUS. Should 20 V get on to it, 2.2 kohm let 7 mA pass, into the clamp and not into the expander.", 54),
                (WHY, "WHY THE LEVELS OF CC1 AND CC2 ARE READ\nA board pulls one of them down with 5.1 kohm. So the controller sees that a board is there, which way up its plug is, and whether the resistor is missing: a common fault that leaves a board without power on a C to C cable.", 58),
                (NOTE, "%s, the data switch, and the levels of D+ and D- are those of the type A ports: see port 1. The switch is made for 18 V, so 20 V from VBUS to a data line is more than it is made for." % d.ref, 50))
    tx, ty = x0 + 2 * (XW + 7.62), y0
    tile(530, 10)
    for i, (a, b_) in enumerate(((5, 6), (7, 8))):
        k = chip(the("SRV05-4", IO1="CC%dA_R" % a), tx + 35.56 + i * 66.04, ty + 38.1, pin="IO1")
        decouple(k, ["VCC"], [part("C", "3V3", "GND", "100n")], side=+1)
        finish(k, stub=2 * G, size=1.1)
    low = shelf(tx + 152.4, ty + 15.24, XW - 157.48,
                (NOTE, "Two SRV05-4, clamps for four wires each. A wire that rises above 3.3 V sends its current through a diode into the 3.3 V rail, not into the expander.", 60),
                (WHY, "WHY BEHIND THE 2.2 kohm\nThe resistors bear the voltage, the clamps only 7 mA.", 60))
    low = max(low, ty + 71.12)
    section(tx, ty, XW, low + 5.08 - ty, "THE CC WIRES' CLAMPS", "to the 3.3 V rail or to ground")
    ty = low + 12.7
    low = shelf(tx + 7.62, ty + 15.24, XW - 12.7,
                (NOTE, "The four circuits differ only in names. Port 5 can take supply 1, port 6 supply 2, port 7 supply 3, port 8 supply 4. The monitors are all on I2C bus A. A1 and A0 choose the address, for ports 5 to 8:\n"
                 + ", ".join("0x%02X" % pins.MONITOR["USB%d" % n][1] for n in range(5, 9)) + ".", 60),
                (NOTE, "EN_USB, EN_PSV and UNLOCK come from expander X4. The CC pull-ups, DATA_OFF and SWAP come from X2 for ports 5 and 6, and from X5 for 7 and 8. The levels go to multiplexer 2.", 60))
    section(tx, ty, XW, low + 5.08 - ty, "WHICH IS WHICH")
    ty = low + 12.7
    low = shelf(tx + 7.62, ty + 15.24, XW - 12.7, *fault_boxes([(NOTE, "20 V ON A CC WIRE\n2.2 kohm and the clamp take it.", 34)]))
    section(tx, ty, XW, y0 + XH - ty, "WHAT A BOARD CAN DO TO A PORT", "and what takes it")


# ---- the programmable supplies -------------------------------------------------------------------------------------------------
def supply_cell(n, x, y):
    tile(3000 + 100 * n)
    p, out, en = "S%d_" % n, "SUP%d" % n, "ENA_S%d" % n
    u = chip(the("TPS55288"), x, y, pin="DR1H")
    dh, s1, dl = xy(u, "DR1H"), xy(u, "SW1"), xy(u, "DR1L")
    xq = dh[0] - 13 * G
    qh = chip(the("AON7544", G=p + "HR"), xq, dh[1], pin="G", mirror="y")
    ql = chip(the("AON7544", G=p + "LG"), xq, dl[1], pin="G", mirror="y")
    W(dl, xy(ql, "G"))
    rg = ser(part("R", p + "HG", p + "HR"), dh[0] - 6 * G, dh[1], dx=-1)
    W(dh, (dh[0] - 6 * G, dh[1]))
    W(rg, xy(qh, "G"))
    tag(dh[0] - 3 * G, dh[1], p + "HG", right=False, size=1.0)                  # not at 2 G: SW1's wire crosses there, and a label on a crossing joins the two
    tag(rg[0], rg[1], p + "HR", right=False, size=1.0)
    tag(dl[0] - 4 * G, dl[1], p + "LG", size=1.0)
    a, b = xy(qh, "S"), xy(ql, "D")
    W(a, b)
    J(a[0], s1[1])
    W((a[0], s1[1]), s1)
    dd = xy(qh, "D")
    flagged("12V", dd[0], dd[1])
    ss = xy(ql, "S")
    gnd(*ss)
    # over the top: SW1, the inductor, SW2, with the two bootstrap capacitors standing on their pins
    yt = xy(u, "BOOT1")[1] - 6 * G
    xl = dh[0] - 2 * G
    b1, b2 = xy(u, "BOOT1"), xy(u, "BOOT2")
    J(xl, s1[1])
    W((xl, s1[1]), (xl, yt), (b1[0], yt))
    for bq, net, net2 in ((b1, p + "B1", p + "SW1"), (b2, p + "B2", p + "SW2")):
        t = vser(part("C", net, net2), bq[0], bq[1], dy=-1, lead=2 * G)
        W(t, (bq[0], yt))
        J(bq[0], yt)
        name_v(bq[0], bq[1] - G, net)
    tag(xl + 2 * G, yt, p + "SW1", size=1.0)
    xm = (b1[0] + b2[0]) / 2
    W((b1[0], yt), (snap(xm - 4 * G), yt))
    e = ser(part("L", p + "SW1", p + "SW2"), snap(xm - 4 * G), yt)
    s2 = [xy(u, "21"), xy(u, "25")]
    xs = s2[0][0] + 2 * G
    W(e, (xs, yt), (xs, s2[1][1]))
    W(s2[0], (xs, s2[0][1]))
    W(s2[1], (xs, s2[1][1]))
    J(xs, s2[0][1])
    tag(xs - 4 * G, yt, p + "SW2", size=1.0)
    # its snubber
    J(xs, yt)
    W((xs, yt), (xs + 7 * G, yt))
    k = vser(part("R", p + "SW2", p + "SN"), xs + 7 * G, yt)
    W(k, (k[0], k[1] + 2 * G))
    name_v(k[0], k[1] + G, p + "SN")
    down(part("C", p + "SN", "GND"), k[0], k[1] + 2 * G)
    # the input
    v = xy(u, "VIN")
    W(v, (v[0] - 3 * G, v[1]))
    xe = v[0] - 3 * G
    for k, val in enumerate(["100n", "22u", "22u", "22u", "22u", "220u"]):
        xc = v[0] - 3 * G - k * 5 * G
        W((xe, v[1]), (xc, v[1]))
        down(part("C", "12V", "GND", val), xc, v[1])
        xe = xc
    W((xe, v[1]), (xe - 3 * G, v[1]))
    flagged("12V", xe - 3 * G, v[1])
    # enable, with the monitor's alarm on it
    q = xy(u, "EN")
    nn = (q[0] - 5 * G, q[1])
    W(q, nn)
    down(part("R", en, "GND"), q[0] - 2 * G, q[1])
    globals_tag(q[0] - 2 * G, q[1], en)
    r = ser(part("R", "EN_SUP%d" % n, en), nn[0], nn[1], dx=-1, text="below")
    port(r[0], r[1], "EN_SUP%d" % n, face="left", shape="input", size=1.0)
    # the bus, through a transistor each: they let go of it when the converter is off
    bus = pins.SUPPLY[n][0]
    for pin, far_ in (("SDA", 8), ("SCL", 24)):
        z = xy(u, pin)
        q9 = chip(the("2N7002", S=p + pin), z[0] - far_ * G, z[1], pin="S", rot=90, ref_at=(z[0] - (far_ + 6) * G, z[1] + 2.4 * G), val_at=(z[0] - (far_ + 6) * G, z[1] + 3.2 * G), fsize=1.0)
        W(z, xy(q9, "S"))
        tag(z[0] - G, z[1], p + pin, up=(pin == "SCL"), right=False, size=1.0)
        d9, g9 = xy(q9, "D"), xy(q9, "G")
        W(d9, (d9[0] - G, d9[1]))
        port(d9[0] - G, d9[1], "I2C%s_%s" % (bus, pin), face="left", shape="bidirectional" if pin == "SDA" else "input", size=1.0)
        W(g9, (g9[0], g9[1] + G))
        name_v(g9[0], g9[1] + G, p + "VCC")
    # the parts on the bottom row
    grounds(u, ["9", "24", "10", "7"])
    for pin, kind in (("FSW", "R"), ("MODE", "R"), ("ILIM", "R"), ("VCC", "C")):
        z = xy(u, pin)
        net = netof(u.ref, pin)
        down(part(kind, net, "GND"), z[0], z[1], drop=2 * G)
        name_v(z[0], z[1] + G, net)
    z = xy(u, "COMP")
    m1 = (z[0], z[1] + 2 * G)
    W(z, m1)
    name_v(z[0], z[1] + G, p + "CP")
    k1 = vser(part("R", p + "CP", p + "CZ"), m1[0], m1[1])
    down(part("C", p + "CZ", "GND"), k1[0], k1[1], drop=2 * G)
    name_v(k1[0], k1[1] + G, p + "CZ")
    W(m1, (m1[0] + 4 * G, m1[1]))
    J(*m1)
    down(part("C", p + "CP", "GND"), m1[0] + 4 * G, m1[1])
    # the output
    vo = [xy(u, k) for k in ("11", "26", "12")]
    xb = vo[0][0] + 2 * G
    bar(vo, xb)
    yo = vo[0][1]
    tag(xb + G, yo, p + "VO", size=1.0)
    xe = xb - 2 * G
    for k in range(6):
        xc = xb + 3 * G + k * 5 * G
        W((xe + (2 if k == 0 else 0) * G, yo), (xc, yo))
        down(part("C", p + "VO", "GND", "22u"), xc, yo)
        xe = xc
    xc = xe + 5 * G
    W((xe, yo), (xc, yo))
    down(part("C", p + "VO", "GND", "100n"), xc, yo)
    far, m = shunt_and_monitor(p + "VO", out, xc + 2 * G, yo, "10m", drop=14 * G)
    W((xc, yo), (xc + 2 * G, yo))
    i = xy(u, "ISN")
    W(i, (far[0], i[1]))
    J(far[0], i[1])
    tag(far[0] + 2 * G, yo, out, size=1.0)
    W(far, (far[0] + 9 * G, yo))
    e = guard(out, far[0] + 9 * G, yo, ["22u", "100u"])
    j = chip(the("5.5x2.1", TIP=out), e + 9 * G, yo - 3 * G, pin="TIP")
    t = chip(the("5.08 2P", P=out), e + 9 * G, yo + 5 * G, pin="P")
    W((e, yo), (e + 6 * G, yo), (e + 6 * G, yo - 3 * G), xy(j, "TIP"))
    J(e + 6 * G, yo)
    W((e + 6 * G, yo), (e + 6 * G, yo + 5 * G), xy(t, "P"))
    al = xy(u, "FSW")[1] + 16 * G
    a = xy(m, "ALERT")
    W(nn, (nn[0], al), (a[0] - 3 * G, al), (a[0] - 3 * G, a[1]), a)
    led(out, e - 6 * G, yo + 18 * G)
    for h in (u, m):
        finish(h, stub=2 * G, size=1.0)
    for h in (j, t):
        finish(h, stub=G, size=1.0)
    return u, m, j, qh


SW, SH = 424.18, 203.2         # one supply's frame, mm


def draw_supplies(c):
    page_title("Four programmable supplies: 0.8 to 20 V, up to 5 A, up to 60 W each",
               "Each makes any voltage out of the 12 V, higher or lower, ramps it gently when told to, and limits the current. All four are alike: supply 1 is explained, the others are drawn the same way.", size=2.7)
    x0, y0 = 20.32, 50.8
    hs = {}
    for n in range(1, 5):
        fx, fy, w = {1: (x0, y0, 2 * SW + 7.62), 2: (x0, y0 + SH + 7.62, SW), 3: (x0 + SW + 7.62, y0 + SH + 7.62, SW), 4: (x0, y0 + 2 * (SH + 7.62), SW)}[n]
        hs[n] = supply_cell(n, fx + 104.14, fy + 50.8)
        section(fx, fy, w, SH, "SUPPLY %d" % n, "12 V bus -> buck-boost converter -> shunt -> jack and screw terminal" + (", and USB port %d" % (n + 4)))
    u, m, j, q = hs[1]
    ub, jb = box_of(u), box_of(j)
    yo = xy(u, "11")[1]
    comp = part_of("20k", 3100)
    sig(ub[2] - 20 * G, y0 + 12.7, "above 12 V out: 0 V to the output's voltage, 400 kHz", at=(ub[2] - 6 * G, xy(u, "BOOT1")[1] - 6 * G), cols=38)
    sig(jb[0] - 24 * G, yo - 9 * G, "0.8 to 20 V, 5 A at most", at=(jb[0] - 16 * G, yo), cols=30)
    sig(xy(m, "IN+")[0] - 14 * G, yo - 9 * G, "50 mV at 5 A", at=(xy(m, "IN+")[0], yo), cols=20)
    nx, nw = x0 + SW + 7.62, SW - 5.08
    low = shelf(nx, y0 + 15.24, nw,
                (NOTE, "%s, a TPS55288: a buck-boost converter. It makes the voltage lower than 12 V or higher. Two of its four switches are inside, two outside: %s and the one below it. By I2C it is told the voltage, in steps of 5 mV (up to 5.3 V) to 20 mV (up to 20 V), and the current limit, in steps of 50 mA." % (u.ref, q.ref), 56),
                (NOTE, "What the resistors at its lower edge say:\n- FSW 49.9 kohm: 400 kHz.\n- MODE: its address on the bus, and a saving mode at light load.\n- ILIM %s: the coil's current stops at 10.4 A on average.\n- COMP: the loop's filter." % design.fmt_r(V_["R_ILIM_SUP"]), 46),
                (NOTE, "%s, an INA226, across the converter's own 10 mohm shunt. Its ALERT pulls the enable low, as at the other outlets. It is the second guard: the converter limits the current by itself." % m.ref, 50),
                (WHY, "WHY A CONVERTER THAT GOES BOTH WAYS\nBoards want 1.8 V, 5 V, 12 V, 20 V. A plain buck converter could not give more than some 11 V out of 12, and a supply that has to be chosen before the board is known is the wrong one.", 56),
                (WHY, "WHY NO ELECTRONIC FUSE BEFORE THE JACK\nThe fuse of the other outlets passes nothing below 2.7 V. This chip limits its current by itself, and its output starts switched off.", 46),
                (WHY, "WHY THE TWO TRANSISTORS IN THE BUS\nA converter that is off has no supply, and its bus pins then may stand only 0.3 V above ground. The two 2N7002, driven by the chip's own VCC, let go of the bus when it goes off. The others on the bus work on.", 50),
                (WHY, "WHY %s IN ONE GATE AND 2.2 ohm WITH 1 nF AT THE COIL\nThe nodes switch within nanoseconds and ring. By simulation, without these the coil's right end could pass the 25 V that the chip bears, and the lower transistor its 30 V. Not in both gates: then the lower transistor turns on by itself." % design.fmt_r(V_["R_GATE_SUP"]), 58),
                (WHY, "WHY THE FULL 60 W ONLY WITH THREE\nFour would ask 258 W of an input that gives 240: the firmware refuses the fourth. Heat is not the reason: by calculation the chips of all four, with nothing else on, stay under 100 C in a room of 25 C, with no fan.", 46),
                (WHY, "WHY %s, 47 nF AND 100 pF AT COMP\nNobody knows what capacitors a board will add. The loop is slow on purpose, so that it stays steady with none and with many; it was tried in simulation with both." % comp, 50),
                (WARN, "CENTRE POSITIVE. THE JACK IS MADE FOR 5 A\nIt takes plugs of 5.5 x 2.1 mm. The screw terminal beside it, the same output, bears 15 A: use it for 5 A by the hour. 50 mV are lost before the jack at 5 A: the converter regulates before its shunt.", 54),
                (WARN, "BELOW 1.1 V LESS THAN 5 A\nThere the chip lowers its coil's limit. At 0.8 V it gives %.1f A at the least, by estimate." % design.most_amps(.8, design.SPREAD), 46))
    tx, ty = x0 + SW + 7.62, y0 + 2 * (SH + 7.62)
    low = shelf(tx + 7.62, ty + 15.24, SW - 12.7,
                (NOTE, "The four circuits differ only in names and addresses. Only two addresses can be chosen for this chip, so two sit on each bus:\n" + ", ".join("supply %d bus %s 0x%02X" % (n, *pins.SUPPLY[n]) for n in range(1, 5))
                 + ".\nTheir monitors: " + ", ".join("bus %s 0x%02X" % pins.MONITOR["SUP%d" % n][:2] for n in range(1, 5)) + ".", 58),
                (NOTE, "The enables EN_SUP1 to EN_SUP4 come from expander X4, on the page of the controller. Each output also goes to a USB-C port: supply 1 to port 5, 2 to 6, 3 to 7, 4 to 8.", 54),
                (NOTE, "A supply's light: green, it is on; blue, on and holding its current at the limit; yellow, off, but a voltage stands there; red, it went off by itself.", 54),
                (WHY, "WHY OFF WITH NO PROGRAM\nThree things keep an output off: 100 kohm hold the enable low; the chip's own output bit is 0 when it wakes; and the expander's lines are inputs after power-up.", 54),
                (WHY, "WHY A SUPPLY IS EMPTIED BEFORE IT IS DISABLED\nWith its enable still high and its output off, the chip sinks about 100 mA and empties the capacitors in some 50 ms, 0.13 s at the most. With the enable gone only 4.7 kohm do it, in 4 s from 20 V.", 58))
    section(tx, ty, SW, max(low + 5.08 - ty, SH - 34 - 25.4), "WHICH IS WHICH, AND HOW THEY GO OFF")


# ---- the input and the rails -----------------------------------------------------------------------------------------------------
def draw_power(c):
    page_title("Power: 12 V in, and the two rails made from it",
               "One 12 V supply feeds the whole bench side. It is checked, cut off if it is wrong, and measured; then two converters make 5.1 V for the USB ports and 3.3 V for this board's own chips.")
    tile(200, 20)
    x, y = 48.26, 88.9
    j = chip(the("XT60"), x, y, pin="P")
    a = ser(part("F", "12V_XT", "12V_IN"), x, y, lead=3 * G)
    tag(x + G, y, "12V_XT")
    b = (a[0] + 4 * G, y)
    W(a, b)
    clamp = part("D", "12V_IN", "GND", "SMBJ24CA")
    down(clamp, b[0], y, flip=False)
    flagged("12V_IN", b[0] + 4 * G, y)
    W(b, (b[0] + 4 * G, y))
    down(part("C", "12V_IN", "GND", "100n"), b[0] + 8 * G, y)
    W((b[0] + 4 * G, y), (b[0] + 8 * G, y))
    # the controller hangs below the two transistors, each over its gate pin
    xa = b[0] + 15 * G
    u = chip(the("LM74800"), xa, y + 16 * G, pin="A")
    W((b[0] + 8 * G, y), (xa, y))
    W((xa, y), xy(u, "A"))
    J(xa, y)
    g1, g2 = xy(u, "DGATE"), xy(u, "HGATE")
    q1 = chip(the("BSC014N04LS", S="12V_IN"), g1[0], y + 5.08 + 2.54, pin="G", rot=90, mirror="y", ref_at=(g1[0] - 3.0, y - 3.6), val_at=(g1[0] - 3.0, y - 3.2), fsize=1.1)
    q2 = chip(the("BSC014N04LS", S="12V_SW"), g2[0], y + 5.08 + 2.54, pin="G", rot=90, ref_at=(g2[0] - 3.0, y - 3.6), val_at=(g2[0] - 3.0, y - 3.2), fsize=1.1)
    W((xa, y), xy(q1, "S"))
    W(xy(q1, "D"), xy(q2, "D"))
    for q, pin in ((q1, "DGATE"), (q2, "HGATE")):
        W(xy(q, "G"), xy(u, pin))
    name_v(g1[0], y + 12 * G, "DGATE")
    name_v(g2[0], y + 13 * G, "HGATE")
    cpin, vs, cap = xy(u, "C"), xy(u, "VS"), xy(u, "CAP")
    for p_ in (cpin, vs):
        W(p_, (p_[0], y))
        J(p_[0], y)
    tag(vs[0] + 2 * G, y, "12V_MID")
    yy = y + 9 * G
    W(cap, (cap[0], yy))
    e = ser(part("C", "IN_CAP", "12V_MID"), vs[0], yy, lead=0)
    J(vs[0], yy)
    W(e, (cap[0], yy))
    name_v(cap[0], y + 12 * G, "IN_CAP")
    down(part("C", "12V_MID", "GND"), cap[0] + 6 * G, y)
    r_slow, c_slow, dz_ = part("R", "HGATE", "HG_SLOW"), part("C", "HG_SLOW", "GND"), part("D", "HGATE", "12V_SW")
    r = ser(r_slow, g2[0], y + 7 * G, dx=-1)
    down(c_slow, r[0] - G, y + 7 * G, text="left")
    W(r, (r[0] - G, y + 7 * G))
    tag(r[0], y + 7 * G, "HG_SLOW", right=False)
    s = xy(q2, "S")
    o = xy(u, "OUT")
    dz = ser(dz_, g2[0], y + 10 * G, text="below", lead=G, flip=True)
    J(g2[0], y + 10 * G)
    J(o[0], y + 10 * G)
    W(dz, (o[0], y + 10 * G))
    W(s, (o[0], y))
    W((o[0], y), o)
    J(o[0], y)
    tag(o[0] + G, y, "12V_SW")
    W((o[0], y), (o[0] + 9 * G, y))
    far, m = shunt_and_monitor("12V_SW", "12V", o[0] + 9 * G, y, "1m")
    xx = far[0] + 7 * G
    W(far, (xx, y))
    flagged("12V", far[0] + 3 * G, y)
    down(part("D", "12V", "GND", "SMBJ15A"), xx, y)
    xe = xx
    for val in ["220u"] * 4 + ["22u"] * 4:
        xc = xe + 5 * G
        W((xe, y), (xc, y))
        down(part("C", "12V", "GND", val), xc, y)
        xe = xc
    v = xy(u, "VSNS")
    W(v, (v[0] - 2 * G, v[1]))
    flag("12V_IN", v[0] - 2 * G, v[1], rot=270)
    w, ov = xy(u, "SW"), xy(u, "OV")
    W(w, (w[0] - 2 * G, w[1]))
    z = vser(part("R", "IN_SW", "IN_OV"), w[0] - 2 * G, w[1])
    W(z, (z[0], ov[1]), ov)
    tag(w[0] - G, w[1], "IN_SW", right=False)
    J(z[0], ov[1])
    down(part("R", "IN_OV", "GND"), z[0], ov[1])
    tag(ov[0] - G, ov[1], "IN_OV", up=False)
    q = xy(u, "EN")
    W(q, (q[0] - 2 * G, q[1]))
    up(part("R", "12V_IN", "IN_UV"), q[0] - 2 * G, q[1])
    down(part("R", "IN_UV", "GND"), q[0] - 2 * G, q[1])
    tag(q[0] - G, q[1], "IN_UV", up=False)
    for h in (j, u, m):
        finish(h, stub=2 * G, size=1.1)
    ov_in, uv_in, uv_off = 1.231 * (1 + V_["R_OVIN_TOP"] / 1e4), 1.231 * (1 + V_["R_UVIN_TOP"] / 1e4), 1.132 * (1 + V_["R_UVIN_TOP"] / 1e4)      # the pins' thresholds: data sheet SNOSD95C, electrical characteristics
    ub = box_of(u)
    sig(b[0] - 5.08, 66.0, "12 V, 20 A at most", at=(b[0] + 2 * G, y))
    sig(far[0] - 10 * G, 66.0, "20 mV at 20 A", at=(far[0] - 4 * G, y), cols=20)
    note(ub[2] + 5.08, ub[3] - 25.0, "U200, an LM74800, drives two MOSFETs.\n- Q200 is an ideal diode: it conducts one way only, so a supply plugged in backwards never reaches the board.\n- Q201 is a switch: it closes from %.1f V, and opens below %.1f V and above %.1f V, as the two dividers say." % (uv_in, uv_off, ov_in), cols=46)
    note(far[0] + 22 * G, y + 12 * G, "%s, an INA226: it measures the bus, and across 1 mohm the current of the whole unit. Past 21 A its ALERT pulls ALLOFF_N low, and every output drops at once. No program stands in between." % m.ref, cols=46)
    note(27.94, y + 14 * G, "F200, a slow 25 A fuse, soldered in. It is for a short on this board, not for an overload: the monitor and the outputs' own fuses act long before it.", cols=36)
    low = shelf(27.94, ub[3] + 15.24, 365.76,
                (WARN, "ONLY A 12 V SUPPLY\nThe unit starts at %.1f V and runs from %.1f to %.1f V. Outside that it stays off and takes no harm, backwards included. Above 26.7 V the clamp %s conducts: it is made for sparks, not for a supply of that voltage." % (uv_in, uv_off, ov_in, clamp), 44),
                (WHY, "WHY A MOSFET FOR A DIODE\nA Schottky diode would lose about half a volt: 10 W at 20 A. Q200's 1.4 mohm lose %.1f W, hot." % V_["P_INFET"], 34),
                (WHY, "WHY %s AND %s ON THE GATE\nBehind Q201 wait up to 2.6 mF. The capacitor slows the gate, so they fill at some %.2f A in a fifth of a second. While they fill, Q201 has up to 12 V across it, and there it bears only 0.5 A for long." % (r_slow, c_slow, V_["I_INRUSH"]), 46),
                (WHY, "WHY A ZENER DIODE, %s\nWhen 12 V goes away, %s still holds the gate up while the source falls. The Zener keeps the two within 12 V; U200 bears 15." % (dz_, c_slow), 38),
                (WHY, "WHY SO MUCH CAPACITANCE\nThe converters take their current in pulses. A supply at the end of a cable cannot give pulses; these can.", 32))
    section(20.32, 50.8, 381.0, low + 5.08 - 50.8, "12 V INPUT", "connector -> fuse -> clamp -> ideal diode -> cut-off switch -> meter -> the 12 V bus")

    yb = low + 12.7
    y2 = yb + 38.1
    tile(210, 50)
    u, xe, yo = buck("TPS56A37", 104.14, y2, "EN_5V", "FB_5V", "SW_5V", "BST_5V", "5V_L", ["100n", "22u", "22u", "22u"])
    for pin, kind in (("MODE", "R"), ("SS", "C")):
        p_ = xy(u, pin)
        q_ = (p_[0] - (6 if pin == "MODE" else 5) * G, p_[1])
        W(p_, q_)
        down(part(kind, netof(u.ref, pin), "GND"), q_[0], q_[1], drop=0, text="left")
        tag(p_[0] - G, p_[1], netof(u.ref, pin), right=False)
    for k in range(5):
        xc = xe + 5 * G
        W((xe, yo), (xc, yo))
        down(part("C", "5V_L", "GND", "22u"), xc, yo)
        xe = xc
    far, m = shunt_and_monitor("5V_L", "5V", xe + 2 * G, yo, "5m")
    W((xe, yo), (xe + 2 * G, yo))
    flagged("5V", far[0] + 3 * G, yo)
    W(far, (far[0] + 7 * G, yo))
    xe = far[0] + 7 * G
    e1, e2 = part("C", "5V", "GND", "220u"), part("C", "5V", "GND", "220u", skip=1)
    down(e1, xe, yo)
    W((xe, yo), (xe + 5 * G, yo))
    down(e2, xe + 5 * G, yo)
    for h in (u, m):
        finish(h, stub=2 * G, size=1.1)
    ub, mb = box_of(u), box_of(m)
    sig(ub[2] + 8 * G, y2 - 7 * G, "0 to 12 V, 500 kHz", at=(ub[2] + 9.5 * G, yo), cols=20)
    sig(far[0] + 7 * G, yo - 9 * G, "5.10 V, 8 A at most", at=(far[0] + 5 * G, yo), cols=22)
    note(27.94, y2 + 11 * G, "U210, a TPS56A37: a buck converter. It switches 12 V on and off 500 000 times a second; the coil and the capacitors smooth that to 5.1 V. It is made for 10 A.", cols=30)
    note(ub[2] + 8 * G, yo + 17 * G, "MODE wants exactly 52.3 kohm: that chooses 500 kHz.", cols=52)
    note(mb[2] + 12 * G, yo + 13 * G, "%s, an INA226 across 5 mohm. It trips at 10 A, before the converter's own limit (from 10.9 A), and pulls ALLOFF_N." % m.ref, cols=40)
    low = shelf(27.94, mb[3] + 15.24, 365.76,
                (WHY, "WHY 5.10 V AND NOT 5.00\nA USB-C port that gives 3 A must still have 4.75 V at its socket. On the way 165 mV are lost in the port's fuse and shunt, 40 in this rail's shunt, 47 in copper. With feedback resistors of 0.1 %, 4.76 V are left at the worst. More than 5.3 V the lights do not bear.", 62),
                (WHY, "WHY 8 A FOR PORTS THAT COULD ASK FOR 18\nWith more, a USB-C port at 3 A would get less than 4.75 V. Boards on a bench seldom draw their most together; the firmware shares out 8 A and refuses a command that would pass it.", 50),
                (WARN, "DO NOT SWAP %s AND %s FOR POLYMER TYPES\nThe converter's loop needs their resistance. It needs the 150 pF beside the feedback resistor too: without it the phase margin falls from 68 to 20 degrees." % (e1, e2), 52))
    section(20.32, yb, 381.0, low + 5.08 - yb, "5.1 V, 8 A", "12 V -> buck converter -> meter -> the eight USB ports and the lights")

    yc = low + 12.7
    y3 = yc + 38.1
    tile(260, 20)
    u, xe, yo = buck("U220", 104.14, y3, "EN_3V3", "FB_3V3", "SW_3V3", "BST_3V3", "3V3", ["100n", "22u"])
    for k in range(3):
        xc = xe + 5 * G
        W((xe, yo), (xc, yo))
        down(part("C", "3V3", "GND", "22u"), xc, yo)
        xe = xc
    W((xe, yo), (xe + 4 * G, yo))
    flagged("3V3", xe + 4 * G, yo)
    p_ = xy(u, "PG")
    W(p_, (p_[0] + 10 * G, p_[1]))
    up(part("R", "3V3", "PG_3V3"), p_[0] + 7 * G, p_[1])
    port(p_[0] + 10 * G, p_[1], "PG_3V3", face="right", shape="output", size=1.1)
    finish(u, stub=2 * G, size=1.1)
    ub = box_of(u)
    note(27.94, y3 + 11 * G, "U220, a TPS62933P: a buck converter for 3 A. This board takes %.1f A at the most, 0.5 A of that for the two Qwiic sockets at 250 mA each." % V_["I_3V3"], cols=30)
    warn(ub[2] + 18 * G, yo + 8 * G, "3.5 V WOULD BE TOO MUCH\nThe USB isolator's bench side may not see more before the PC's side is up. This rail stays under 3.43 V.", cols=40)
    sig(xe - 6 * G, yo - 9 * G, "3.33 V", at=(xe - 2 * G, yo), cols=20)
    low3 = shelf(27.94, ub[3] + 15.24, 238.76,
                 (WHY, "WHY FROM 12 V AND NOT FROM 5.1 V\nA short on a USB port may pull the 5 V rail down. The controller, the monitors and the expanders must go on working then, so their rail does not hang on that one.", 54),
                 (WHY, "WHY PG_3V3 HOLDS THE HUBS IN RESET\nA USB2514B wants its 3.3 V within 0.4 ms, or its reset held low until the rail stands. PG, power good, holds it until then.", 54))
    section(20.32, yc, 254.0, low3 + 5.08 - yc, "3.3 V, 3 A", "12 V -> buck converter -> controller, hubs, monitors, expanders")
    low4 = shelf(289.56, yc + 15.24, 111.76,
                 (NOTE, "If everything ran at its most, the four supplies would take 258 W from the input, the eight 12 V outputs 96, the USB ports 44 and the unit itself 7: some %.0f W in all. The input gives 240." % V_["P_ALL"], 56),
                 (WHY, "WHY PROMISE LESS THAN THE OUTLETS COULD TAKE\nThe firmware adds up what each outlet has been allowed and refuses the command that would pass 228 W: 20 A from a supply that sags to 11.4 V.", 56))
    section(281.94, yc, 119.38, low4 + 5.08 - yc, "THE BUDGET", "240 W")


def buck(value, x, y, en, fb, sw, bst, out, cin):
    """A buck converter with its VIN pin at (x, y): input capacitors, enable divider, bootstrap, inductor, feedback.
    Returns (chip, the output line's x, its y)."""
    u = chip(value if value in M_parts() else the(value), x, y, pin="VIN")
    v = xy(u, "VIN")
    xe = v[0]
    for k, val in enumerate(cin):
        xc = v[0] - (10 + 5 * k) * G
        W((xe, y), (xc, y))
        down(part("C", "12V", "GND", val), xc, y)
        xe = xc
    W((xe, y), (xe - 3 * G, y))
    flagged("12V", xe - 3 * G, y)
    e = xy(u, "EN")
    n = (e[0] - 5 * G, e[1])
    W(e, n)
    t = vser(part("R", "12V", en), n[0], n[1], dy=-1)
    W(t, (n[0], y))
    J(n[0], y)
    down(part("R", en, "GND"), n[0], n[1])
    tag(e[0] - G, e[1], en, right=False, size=1.0)
    b, s, f = xy(u, "BOOT" if "BOOT" in names_of(u) else "BST"), xy(u, "SW"), xy(u, "FB")
    xb = b[0] + 3 * G
    W(b, (xb, b[1]))
    z = vser(part("C", bst, sw), xb, b[1])
    W(z, (xb, s[1]))
    tag(b[0] + G, b[1], bst, size=1.0)
    W(s, (xb, s[1]))
    J(xb, s[1])
    tag(xb + G, s[1], sw, size=1.0)
    o = ser(part("L", sw, out), xb, s[1], lead=6 * G)
    xf = o[0] + 3 * G
    W(o, (xf, s[1]))
    if out not in ("3V3", "5V"):
        tag(o[0] + G, s[1], out, size=1.0)
    t = vser(part("R", out, fb), xf, s[1])
    W(t, (xf, f[1]), f)
    J(xf, s[1])
    down(part("R", fb, "GND"), xf, f[1])
    J(xf, f[1])
    tag(f[0] + 2 * G, f[1], fb, size=1.0)
    xe = xf
    try:
        ff = part("C", out, fb)
    except AssertionError:
        ff = None
    if ff:
        xc = xf + 5 * G
        W((xf, s[1]), (xc, s[1]))
        t = vser(ff, xc, s[1])
        W(t, (xc, f[1]), (xf, f[1]))
        J(xc, s[1])
        xe = xc
    return u, xe, s[1]


def names_of(pl):
    return {p.name for p in sch.M.parts[pl.ref].type.pins}


def M_parts():
    return sch.M.parts


# ---- upstream: the PC, the isolator, the hubs ----------------------------------------------------------------------------------------
def xtal(pl, pin1, pin2, net1, net2, reach=4):
    """The crystal stands left of the chip between its two pins; a capacitor hangs from each end further left."""
    a, b = xy(pl, pin1), xy(pl, pin2)
    ref = [r for r, i in sch.M.parts.items() if i.type.prefix == "Y" and i.net["1"] == net1][0]
    xc = a[0] - reach * G
    ym = (a[1] + b[1]) / 2
    y = chip(ref, xc, ym, rot=0, words="right")
    grounds(y, ["2", "4"])
    p, q = xy(y, "1"), xy(y, "3")
    W(a, (p[0], a[1]), p) if abs(p[0] - a[0]) > 0.01 else W(a, p)
    W(b, (q[0], b[1]), q)
    return y, p, q


def draw_upstream(c):
    page_title("The PC's side, the isolator, and the hubs behind it",
               "One USB cable from the bench PC ends at an isolator. Behind it one hub feeds three more, and those the controller, two probes and eight ports: eleven USB devices on one cable, and no copper in common with the PC.", size=2.5)
    x0, y0 = 20.32, 50.8
    tile(100, 20)
    x, y = 86.36, 124.46
    m0 = sch.mark()
    j = chip(the("USB-C"), x, y, pin="A6", mirror="y")
    ps = [xy(j, k) for k in ("A4", "A9", "B4", "B9")]
    bar(ps, ps[0][0] + 2 * G)
    v = (ps[0][0] + 2 * G, ps[0][1])
    grounds(j, ["A1", "A12", "B1", "B12", "SH"])
    tag(v[0] + G, v[1], "PC_VBUS", size=1.0)
    plug = part("R", "PC_VBUS", "PC_5V")
    fb = ser(plug, v[0], v[1], lead=7 * G)
    W(fb, (fb[0] + 12 * G, fb[1]))
    flagged("PC_5V", fb[0] + 2 * G, fb[1])
    down(part("C", "PC_5V", "PC_GND", "4u7"), fb[0] + 5 * G, fb[1])
    down(part("C", "PC_5V", "PC_GND", "100n"), fb[0] + 12 * G, fb[1])
    for a_, b_ in (("A6", "B6"), ("A7", "B7")):
        p, q = xy(j, a_), xy(j, b_)
        W(q, (q[0] + 2 * G, q[1]), (q[0] + 2 * G, p[1]))
        W(p, (q[0] + 2 * G, p[1]))
        J(q[0] + 2 * G, p[1])
    for pin, net in (("CC1", "PC_CC1"), ("CC2", "PC_CC2")):
        p = xy(j, pin)
        W(p, (p[0] - 5 * G, p[1]))
        down(part("R", net, "PC_GND"), p[0] - 5 * G, p[1], text="left")
        tag(p[0] - G, p[1], net, right=False, size=1.0)
    u = chip(the("ADuM3165"), x + 62 * G, y, pin="UD_P")
    dp, dn = xy(j, "A6"), xy(j, "A7")
    up_, un = xy(u, "UD_P"), xy(u, "UD_N")
    esd = chip(the("USBLC6-2SC6"), x + 30 * G, y + 24 * G, pin="1")
    xa, xb = x + 20 * G, x + 23 * G
    W((dp[0] + 2 * G, dp[1]), (xa, dp[1]), up_)
    W((dn[0] + 2 * G, dn[1]), (xb, dn[1]), (x + 44 * G, dn[1]), (x + 44 * G, un[1]), un)
    e1, e3 = xy(esd, "1"), xy(esd, "3")
    W((xa, dp[1]), (xa, e1[1]), e1)
    J(xa, dp[1])
    W((xb, dn[1]), (xb, e3[1]), e3)
    J(xb, dn[1])
    tag(xa + G, dp[1], "PC_DP", size=1.0)
    tag(xb + 2 * G, dn[1], "PC_DM", size=1.0)
    p = xy(u, "VDD1")
    W(p, (p[0], p[1] - 7 * G))
    q = (p[0], p[1] - 7 * G)
    W(q, (q[0] - 10 * G, q[1]))
    down(part("C", "PC_VDD1", "PC_GND"), q[0] - 10 * G, q[1], text="left", drop=0)
    tag(q[0] - 2 * G, q[1], "PC_VDD1", size=1.0, right=False)
    decouple(u, ["VDD2", "VBUS2"], parts(2, "C", "3V3", "GND", "100n"), side=+1, rise=4 * G)
    grounds(u, ["2", "4", "7", "10"])
    grounds(u, ["11", "15", "16", "17", "19"])
    yx, p, q = xtal(u, "XI1", "XO1", "PC_XI", "PC_XO", reach=9)
    xtal_caps(p, q, part("C", "PC_XI", "PC_GND"), part("C", "PC_XO", "PC_GND"), "PC_XI", "PC_XO")
    p = xy(u, "DD_P")
    for pin, net in (("DD_P", "H0_UP_DP"), ("DD_N", "H0_UP_DM")):
        z = xy(u, pin)
        W(z, (z[0] + 9 * G, z[1]))
        port(z[0] + 9 * G, z[1], net, face="right", shape="bidirectional", size=1.0)
    xg = xy(u, "PGOOD")
    W(xg, (xg[0] + 6 * G, xg[1]))
    port(xg[0] + 6 * G, xg[1], "HOST_PRESENT", face="right", shape="output", size=1.0)
    for h in (j, u, esd):
        finish(h, stub=2 * G, size=1.0)
    b = sch.bounds(m0)
    ub = box_of(u)
    xbar = snap((ub[0] + ub[2]) / 2)                            # the barrier's line, through the isolator
    sig(ub[2] + 4 * G, y0 + 27.94, "480 Mbit/s, twice 45 ohm", at=(p[0] + 7.5 * G, p[1]), cols=26)
    sig(v[0] + 12 * G, y0 + 27.94, "the PC's 5 V: 69 mA at most", at=(fb[0] + 3 * G, v[1]), cols=30)
    pw, by = snap(ub[2] + 20 * G - x0), b[3] + 7.62
    barrier(xbar - G, y0 + 15.24, ub[1] - 1.0, "THE BARRIER")
    barrier(xbar - G, ub[3] + 1.0, by - 5.08, "")
    low = shelf(x0 + 7.62, by, pw - 12.7,
                (NOTE, "%s, an ADuM3165: it hands USB at 480 Mbit/s across a gap in the copper. Its left half runs from the PC's 5 V, its right half from the bench's 3.3 V. PGOOD tells the bench's side that a PC is there." % u.ref, 58),
                (WHY, "WHY AN ISOLATOR\nBoards under test are shorted, miswired and fed from other supplies. Without a common ground there is no wire for that to reach the PC by, and no loop through its cable for hum.", 58),
                (WARN, "THE BARRIER: NOTHING CROSSES BUT THIS CHIP\n5.05 mm of bare board between the two sides, on every layer. A check stops the build if a part or a track comes nearer than 5. The chip is rated 3.75 kV rms; this unit promises 60 V until it has been tested.", 58),
                (WHY, "WHY A 24 MHz CRYSTAL AT THE PC'S SIDE\nThe chip rebuilds the data's timing and wants a clock for it on that side. It must start in 0.3 ms: hence load capacitors of only 8.2 pF.", 54),
                (WHY, "WHY %s, 0.47 ohm\nA cable pushed in while live makes the 5 V ring with the ceramic capacitors. The resistor damps it: 5.7 V at the most, by an estimate, where the chip bears 6.5." % plug, 54),
                (NOTE, "5.1 kohm on each CC wire says to the PC: here is a device. Without them a C to C cable gives no power.", 46))
    ph = low + 5.08 - y0
    section(x0, y0, pw, ph, "FROM THE PC TO THE BENCH", "USB-C -> clamp -> isolator -> the first hub")
    # the hubs
    xh, hs = x0 + pw + 7.62, {}
    yy = y0
    says = (("H0", 120, "THE FIRST HUB", "the isolator -> probes, ports 1 to 4, ports 5 to 8, controller"), ("HS", 140, "THE PROBES' HUB", "the first hub -> probe 1, probe 2"),
            ("HA", 160, "HUB OF PORTS 1 TO 4", "the first hub -> the data switches of the type A ports"), ("HC", 180, "HUB OF PORTS 5 TO 8", "the first hub -> the data switches of the type C ports"))
    for k, (h, base, cap, chain) in enumerate(says):
        fx, fy = xh + (k % 2) * (HW + 7.62), y0 + (k // 2) * (HH + 7.62)
        hs[h] = hub(h, base, fx + 78.74, fy + 45.72, cap)
        section(fx, fy, HW, HH, cap, chain)
    for h in hs.values():
        finish(h, stub=2 * G, size=1.0)
    # below the PC's side: the resets and what the tree is
    ty = snap(y0 + ph + 7.62)
    tile(198, 2)
    for i, net in enumerate(("HUBA_RST_N", "HUBC_RST_N")):
        x9, y9 = x0 + 40.64, ty + 27.94 + i * 7 * G
        port(x9, y9, "PG_3V3", face="left", shape="input", size=1.0)
        q = ser(part("R", "PG_3V3", net), x9, y9)
        port(q[0], q[1], net, face="right", size=1.0)
    low = shelf(x0 + 106.68, ty + 15.24, pw - 111.76,
                (NOTE, "The resets of the two port hubs. PG_3V3 is low until 3.3 V stands. Afterwards expander X1 can pull either line down: four ports are unplugged at once. Through 47 kohm that leaves PG_3V3, and so the other two hubs, alone.", 58))
    low = max(low, ty + 58.42)
    section(x0, ty, pw, low + 5.08 - ty, "THE HUBS' RESETS", "3.3 V is good -> 47 kohm -> reset")
    ty = snap(max(low, y0 + 2 * HH + 2.54) + 12.7)
    pw = xh + 2 * HW + 7.62 - x0
    low = shelf(x0 + 7.62, ty + 15.24, pw - 12.7,
                (NOTE, "Four USB2514B, hubs with four ports each, all wired alike:\n- the straps, 47 kohm to ground: no memory, no program, the chip's own settings.\n- RBIAS, 12 kohm: the reference for its currents on the wires.\n- CRFILT and PLLFILT: capacitors for its two inner supplies.\n- 24 MHz: its own crystal.", 58),
                (WHY, "WHY FOUR SMALL HUBS AND NOT ONE LARGE\nOne part, one footprint and one layout, four times, for about the money of two seven-port hubs. And each group of ports has a reset of its own.", 54),
                (WHY, "WHY THE CONTROLLER HANGS ON THE FIRST HUB\nIt must answer when anything further down does not. No port and no probe stands between it and the PC.", 50),
                (WHY, "WHY THE FIRST HUB WATCHES HOST_PRESENT\nVBUS_DET says to a hub that something is above it. Here that is the isolator's PGOOD: with no PC the first hub stays off the bus. The other three always have the first hub above them, so theirs is tied high.", 58),
                (WHY, "WHY THE UNUSED PORTS ARE TIED HIGH\nBoth data wires of a port at 3.3 V when the hub wakes switch it off. The probes' hub has two of them.", 46),
                (WARN, "NOT MANY MORE HUBS BELOW A PORT\nUSB allows five hubs in a row. The isolator counts as two, and there are two here. So plug this unit into the PC itself, not into a hub; a board on a port may then have one hub of its own.", 50))
    section(x0, ty, pw, low + 5.08 - ty, "THE TREE", "PC -> isolator -> hub -> hub -> port")


HW, HH = 238.76, 144.78         # one hub's frame, mm


def xtal_caps(p, q, c1, c2, n1, n2):
    """The two load capacitors left of a crystal whose upper end is p and lower end q."""
    xa, xb = p[0] - 13 * G, p[0] - 7 * G
    W(p, (xa, p[1]))
    down(c1, xa, p[1], text="left")
    W(q, (xb, q[1]))
    down(c2, xb, q[1], text="left")
    tag(p[0] - G, p[1], n1, size=1.0, right=False)
    tag(q[0] - G, q[1], n2, size=1.0, right=False, up=False)


def hub(h, base, x, y, cap):
    """A USB2514B with its upstream D+ pin at (x, y)."""
    tile(base, 20 if base != 180 else 18)
    u = chip(the("USB2514B"), x, y, pin="UP_P")
    decouple(u, ["5", "10", "29", "36", "15", "23"], [], side=+1, rise=4 * G)
    pts = xy(u, "23")
    yb = pts[1] - 4 * G
    xe = pts[0]
    for k in range(7):
        xc = pts[0] + (4 + 4 * k) * G
        W((xe, yb), (xc, yb))
        down(part("C", "3V3", "GND", "100n" if k < 6 else "10u"), xc, yb)
        xe = xc
    grounds(u, ["37", "11"])
    for pin, kind in (("RBIAS", "R"), ("CRFILT", "C"), ("PLLFILT", "C"), ("NON_REM0", "R"), ("NON_REM1", "R"), ("CFG_SEL0", "R"), ("CFG_SEL1", "R")):
        p = xy(u, pin)
        net = netof(u.ref, pin)
        down(part(kind, net, "GND"), p[0], p[1], drop=2 * G)
        name_v(p[0], p[1] + G, net)
    yx, p, q = xtal(u, "XTALIN", "XTALOUT", h + "_XI", h + "_XO", reach=6)
    xtal_caps(p, q, part("C", h + "_XI", "GND"), part("C", h + "_XO", "GND"), h + "_XI", h + "_XO")
    if h == "HS":                                                          # the two unused ports: strapped off
        for k, pin in enumerate(("DN3_P", "DN3_N", "DN4_P", "DN4_N")):
            p = xy(u, pin)
            xk = p[0] + (3 + 5 * (3 - k)) * G
            W(p, (xk, p[1]))
            r = V(part("R", "3V3", netof(u.ref, pin)), xk, p[1] + 3 * G + 3.81, text="right")
            W((xk, p[1]), r[0])
            W(r[1], (r[1][0], r[1][1] + G))
            S_power("3V3", r[1][0], r[1][1] + G)
            name_v(xk, p[1] + 2 * G, netof(u.ref, pin), 1.0)
    return u


def S_power(net, x, y):
    sch.S.power(net, x, y, rot=180)


# ---- a microcontroller with what it needs ---------------------------------------------------------------------------------------------
def rp(tag_, x, y, usb, run_net, boot_net):
    """An RP2354A with its USB D+ pin at (x, y)."""
    u = chip(the("RP2354A"), x, y, pin="USB_DP")
    dec = ["1", "11", "20", "30", "38", "45", "44", "53", "54", "49"]
    yb = decouple(u, dec, [], side=-1, rise=3 * G)
    xe = xy(u, "1")[0]
    for k in range(10):
        xc = xy(u, "1")[0] - (4 + 4 * k) * G
        W((xe, yb), (xc, yb))
        down(part("C", "3V3", "GND", "100n" if k < 9 else "4u7"), xc, yb, text="left")
        xe = xc
    a = xy(u, "46")
    av = "AV_" + tag_
    q = (a[0], a[1] - 6 * G)
    W(a, q)
    up(part("R", "3V3", av), *q)
    W(q, (q[0] + 6 * G, q[1]))
    down(part("C", av, "GND", "4u7"), q[0] + 6 * G, q[1])
    tag(q[0] + G, q[1], av, up=False, size=1.0)
    grounds(u, ["61", "47"])
    # USB
    for pin, leg, net, k in (("USB_DP", "_DP", "_UDP", 0), ("USB_DM", "_DM", "_UDM", 1)):
        p = xy(u, pin)
        yy = p[1] + (-2 * G if k == 0 else 2 * G)
        W(p, (p[0] - 2 * G, p[1]), (p[0] - 2 * G, yy))
        z = ser(part("R", usb + leg, tag_ + net), p[0] - 2 * G, yy, dx=-1, lead=4 * G, text="above" if k == 0 else "below")
        port(z[0], z[1], usb + leg, face="left", shape="bidirectional", size=1.0)
        tag(p[0] - 3 * G, yy, tag_ + net, up=(k == 0), right=False, size=1.0)
    # the crystal, with 1k in the drive line
    xi, xo = xy(u, "XIN"), xy(u, "XOUT")
    n1, n2 = "XI_" + tag_, "XT_" + tag_
    r = ser(part("R", "XO_" + tag_, n2), xo[0], xo[1], dx=-1, lead=4 * G, text="below")
    tag(xo[0] - G, xo[1], "XO_" + tag_, up=False, right=False, size=1.0)
    ref = [r_ for r_, i in sch.M.parts.items() if i.type.prefix == "Y" and i.net["1"] == n1][0]
    xq, yq = xo[0] - 11 * G, (xi[1] + xo[1]) / 2
    yx = chip(ref, xq, yq, ref_at=(xq + 8.6, yq - 0.3), val_at=(xq + 8.6, yq + 0.3), fsize=1.0)
    p, q = xy(yx, "1"), xy(yx, "3")
    W(xi, (p[0], xi[1]), p) if abs(p[1] - xi[1]) > 0.01 else W(xi, p)
    W(r, (q[0], xo[1]), q) if abs(q[1] - xo[1]) > 0.01 else W(r, q)
    xtal_caps(p, q, part("C", n1, "GND"), part("C", n2, "GND"), n1, n2)
    grounds(yx, ["2", "4"])
    # BOOT
    s = xy(u, "QSPI_SS")
    z = ser(part("R", "SS_" + tag_, boot_net), s[0], s[1], dx=-1, lead=3 * G)
    tag(s[0] - G, s[1], "SS_" + tag_, right=False, size=1.0)
    # the 1.1 V converter
    lx = xy(u, "VREG_LX")
    v11 = "1V1_" + tag_
    z2 = ser(part("L", "LX_" + tag_, v11), lx[0], lx[1], dx=-1, lead=3 * G)
    tag(lx[0] - G, lx[1], "LX_" + tag_, right=False, size=1.0)
    vv = [xy(u, k) for k in ("50", "6", "23", "39")]
    bar(vv, vv[0][0] - 2 * G)
    yv = vv[0][1]
    xk = z2[0] - G
    W(z2, (xk, z2[1]), (xk, yv), (vv[0][0] - 2 * G, yv))
    tag(vv[0][0] - 6 * G, yv, v11, size=1.0)
    J(xk, yv)
    xe = xk
    for k, val in enumerate(("4u7", "4u7", "100n", "100n")):
        xc = xk - 5 * k * G
        if k:
            W((xe, yv), (xc, yv))
        down(part("C", v11, "GND", val), xc, yv, text="left")
        xe = xc
    return u, z


def draw_control(c):
    page_title("The controller, what it switches with, and what it reads with",
               "One microcontroller takes the PC's commands. Over two I2C buses it reaches the expanders, which switch, and the monitors, which measure. The current limits work without it: fuses and monitors' alarms act by themselves. The heat and the budget of power are its program's work.", size=2.5)
    x0, y0 = 20.32, 50.8
    # ---- the controller
    m0 = sch.mark()
    tile(300, 40)
    x, y = x0 + 142.24, y0 + 60.96
    u, z = rp("M", x, y, "MCU", "RUN_M", "BOOT_M")
    W(z, (z[0] - 3 * G, z[1]))
    tag(z[0] - G, z[1], "BOOT_M", right=False, size=1.0)
    a, b = H(part("SW", "BOOT_M", "GND"), z[0] - 3 * G - 5.08, z[1], text="above")
    W(a, (a[0] - G, a[1]))
    gnd(a[0] - G, a[1], rot=270)
    r = xy(u, "RUN")
    xr = z[0] - 13 * G
    W(r, (xr, r[1]))
    tag(r[0] - G, r[1], "RUN_M", right=False, size=1.0)
    down(part("C", "RUN_M", "GND"), z[0] - 11 * G, r[1])
    a, b = H(part("SW", "RUN_M", "GND"), xr - 5.08, r[1], text="above")
    W(a, (a[0] - G, a[1]))
    gnd(a[0] - G, a[1], rot=270)
    finish(u, stub=2 * G, size=1.0)
    b = sch.bounds(m0)
    pw = snap(b[2] + 10.16 - x0)
    low = shelf(x0 + pw, y0 + 15.24, 172.72,
                (NOTE, "%s, an RP2354A: a microcontroller with 2 MB of flash inside. It takes commands as text over USB, runs every sequence, keeps the limits and the budget of power, and writes the monitors' alarms." % u.ref, 58),
                (WHY, "WHY A CRASH OF THIS CHIP DOES NO HARM\nIt switches through the expanders, which hold their last state while it restarts. And the current limits are not its work: a fuse opens by itself, and a monitor pulls the enable low by a wire. After a restart it reads back what is on.", 58),
                (WHY, "WHY NOT SWITCH FROM ITS OWN PINS\n%d lines have to be switched, and it has 30 pins. And a pin that is reset lets go: every board on the bench would lose its power at each restart." % sum(len(v[3]) for v in pins.EXPANDER.values()), 58),
                (WHY, "WHY SO FEW PARTS ROUND IT\nThis is Raspberry Pi's minimal circuit, laid out as theirs: the 1.1 V converter's coil and capacitors, 12 MHz with 1 kohm in the drive, 27 ohm in the USB wires. The flash is inside. Rev A has another maker's crystal: theirs was sold out.", 58),
                (NOTE, "BOOT held while RUN is pressed: the chip waits for a new program over USB. A command does the same with nobody at the bench.", 58))
    cw, ch = pw + 172.72 + 5.08, max(b[3], low) + 5.08 - y0
    section(x0, y0, cw, ch, "THE CONTROLLER", "commands from the PC -> two I2C buses, the lights, the inputs, the probes")
    # ---- to its right: all off, the buses, the debug sockets, the lights
    bx, bw = x0 + cw + 7.62, 279.4
    ya = y0 + 38.1
    xb = bx + 27.94
    port(xb, ya, "ALLOFF_N", face="left", size=1.0)
    W((xb, ya), (xb + 14 * G, ya))
    pull = part("R", "3V3", "ALLOFF_N")
    up(pull, xb + 4 * G, ya)
    down(part("C", "ALLOFF_N", "GND"), xb + 9 * G, ya)
    a, b = H(part("SW", "ALLOFF_N", "GND"), xb + 14 * G + 5.08, ya)
    W(b, (b[0] + G, b[1]))
    gnd(b[0] + G, b[1], rot=90)
    low = shelf(bx + 86.36, y0 + 15.24, bw - 91.44,
                (NOTE, "ALLOFF_N resets every expander. Their lines become inputs, and each enable falls to its own resistor: all outputs, data lines and contacts switch off together. Four can pull it: this button, the controller, the input's monitor and the 5 V rail's.", 62),
                (WHY, "WHY ONE WIRE AND NOT A COMMAND\nThe button must work when no program does.", 40),
                (WHY, "WHY %s, 3.4 kohm\nA controller that is blank or in reset pulls this wire down with as little as 36 kohm. Against 10 kohm that would come near the level at which an expander sees a reset." % pull, 58))
    section(bx, y0, bw, low + 5.08 - y0, "ALL OFF", "button, alarms or controller -> the expanders' reset")
    ty = snap(low + 12.7)
    for i, net in enumerate(("I2CA_SDA", "I2CA_SCL", "I2CB_SDA", "I2CB_SCL")):
        xq, yq = bx + 15.24 + 7 * i * G, ty + 38.1
        W((xq, yq), (xq, yq + G))
        up(part("R", "3V3", net), xq, yq)
        port(xq, yq + G, net, face="down", size=1.0)
    low = shelf(bx + 86.36, ty + 15.24, bw - 91.44,
                (NOTE, "Two buses, 400 kHz.\n- A: the monitors of the ports and the 5 V rail, supplies 3 and 4, expanders X1, X2, X5.\n- B: the monitors of the 12 V outputs and the input, supplies 1 and 2, expanders X3, X4.", 48),
                (WHY, "WHY TWO\nOnly two addresses can be given to a supply's chip, and there are four supplies. If a bus hangs, the firmware switches everything off by the ALL OFF wire.", 46),
                (WHY, "WHY 1 kohm\nEach bus runs the length of the board, some 200 pF. 1 kohm brings it up in about 0.17 us, 0.24 at the worst, of the 0.3 that 400 kHz allows, and is as low as the chips can pull down.", 58))
    low = max(low, ty + 63.5)
    section(bx, ty, bw, low + 5.08 - ty, "THE TWO I2C BUSES", "")
    ty = snap(low + 12.7)
    jd = chip(the("SH 1x3", P1="DBG_SWCLK"), bx + 27.94, ty + 25.4, pin="P1", mirror="y")
    ju = chip(the("SH 1x3", P1="DBG_RXJ"), bx + 27.94, ty + 55.88, pin="P1", mirror="y")
    for jj, pairs in ((jd, (("P1", "DBG_SWCLK", "SWCLK_M"), ("P3", "DBG_SWDIO", "SWDIO_M"))), (ju, (("P1", "DBG_RXJ", "DBG_RX"), ("P3", "DBG_TXJ", "DBG_TX")))):
        for k, (pin, n1, n2) in enumerate(pairs):
            p = xy(jj, pin)
            q = ser(part("R", n1, n2), p[0], p[1], lead=8 * G, text="above" if k == 0 else "below")
            tag(p[0] + 4 * G, p[1], n1, up=(k == 0), size=1.0)
            port(q[0], q[1], n2, face="right", size=1.0)
        finish(jj, stub=G)
    low = shelf(bx + 106.68, ty + 15.24, bw - 111.76,
                (NOTE, "The controller's own SWD and serial port, on the sockets that Raspberry Pi's Debug Probe plugs into. The serial port takes the same commands as USB: for a unit whose isolator or first hub is dead.", 62),
                (WHY, "WHY 4.7 kohm IN THE SERIAL PORT\nThese two pins of the chip have a diode to its supply. With 5 V on the socket the resistor lets less than 1 mA through.", 58))
    low = max(low, ty + 73.66)
    section(bx, ty, bw, low + 5.08 - ty, "THE CONTROLLER'S DEBUG SOCKETS", "")
    ty = snap(low + 12.7)
    b5 = chip(the("SN74AHCT1G125"), bx + 45.72, ty + 38.1, pin="A")
    p = xy(b5, "A")
    W(p, (p[0] - 3 * G, p[1]))
    port(p[0] - 3 * G, p[1], "LED_DATA", face="left", shape="input", size=1.0)
    decouple(b5, ["VCC"], [part("C", "5V", "GND")], side=+1)
    grounds(b5, ["1", "3"])
    p = xy(b5, "Y")
    q = ser(part("R", "LED_5V", "LED_0"), p[0], p[1], lead=5 * G)
    tag(p[0] + G, p[1], "LED_5V", size=1.0)
    port(q[0], q[1], "LED_0", face="right", shape="output", size=1.0)
    led("STATUS", q[0] + 14 * G, p[1])
    finish(b5)
    low = shelf(bx + 7.62, ty + 68.58, bw - 12.7,
                (NOTE, "21 lights, one beside each output and this one for the unit: green, a PC is there; blue, none; yellow, an error waits to be read; red, everything went off and that stop still holds.", 58),
                (WHY, "WHY A CHAIN OF LIGHTS WITH A CHIP INSIDE\nOne pin of the controller sets the colour of all 21.", 46),
                (WHY, "WHY %s BEFORE THE FIRST\nA light at 5.1 V takes %.1f V for high. The controller's 3.3 V would leave little margin; this buffer gives 5." % (b5.ref, 0.55 * 5.10), 56))
    section(bx, ty, bw, low + 5.08 - ty, "THE LIGHTS", "controller -> 5 V levels -> light -> light -> ...")
    right_low = low + 5.08
    # ---- under the controller: the expanders and the multiplexers
    tile(500, 30)
    ty = snap(y0 + ch + 7.62)
    does = {"X1": "Ports 1 to 4, the two Qwiic supplies, the resets of the two port hubs.", "X2": "Ports 5 and 6: CC pull-ups, data on or off, D+ and D- exchanged.", "X5": "Ports 7 and 8: CC pull-ups, data on or off, D+ and D- exchanged.",
            "X3": "The eight 12 V outputs, the eight contacts.", "X4": "Ports 5 to 8: 5 V, supply, unlock. The four programmable supplies."}
    ex_low = ty
    ew = (cw - 5.08) / 3
    m1 = None
    for i, (nm, (bus, addr, kind, lines)) in enumerate(pins.EXPANDER.items()):
        r_, col = divmod(i, 3)
        xx, yy = snap(x0 + 40.64 + col * ew), ty + 53.34 + r_ * 96.52
        t = chip(the(kind, P00=lines[0]), xx, yy, pin="SCL")
        note(xx - 30.48, yy - 31.75, "%s: bus %s, 0x%02X. %s" % (nm, bus, addr, does[nm]), cols=46)
        decouple(t, ["VCCI", "VCCP"] if kind == "TCA6416A" else ["VCC"], [part("C", "3V3", "GND", "100n")], side=+1)
        grounds(t, ["9", "25"] if kind == "TCA6416A" else ["12"])
        finish(t, stub=2 * G, size=1.0)
    xl, yl = snap(x0 + 7.62 + 2 * ew), ty + 15.24 + 96.52 + 2.54
    low = shelf(xl, yl, ew - 5.08,
                (NOTE, "Four TCA6416A and a TCA9539: 16 lines each, set over I2C.", 44),
                (WHY, "WHY EXPANDERS\nAfter power-up and after a reset all their lines are inputs, so nothing is on that nobody asked for. And they hold their state while the controller restarts.", 44),
                (WHY, "WHY A TCA9539 AS THE FIFTH\nA TCA6416A has two addresses, and there are two buses: four. The TCA9539 answers elsewhere.", 44))
    low = max(low, ty + 50.8 + 96.52 + 73.66)
    section(x0, ty, cw, low + 5.08 - ty, "WHAT SWITCHES: FIVE EXPANDERS", "I2C -> 16 lines each -> enables, data switches, CC pull-ups, contacts")
    ty = snap(max(low + 12.7, right_low + 7.62))
    mw = 330.2
    for i, (z_, chans) in enumerate((("MUX1_OUT", pins.MUX1), ("MUX2_OUT", pins.MUX2))):
        xx, yy = x0 + 45.72 + i * 149.86, ty + 43.18
        t = chip(the("74HC4067", Z=z_), xx, yy, pin="Y0")
        decouple(t, ["VCC"], [part("C", "3V3", "GND", "100n")], side=+1)
        grounds(t, ["15", "12"])
        p = xy(t, "Z")
        W(p, (p[0] + 7 * G, p[1]))
        down(part("C", z_, "GND"), p[0] + 2 * G, p[1])
        port(p[0] + 7 * G, p[1], z_, face="right", shape="output", size=1.0)
        finish(t, stub=2 * G, size=1.0)
    m2 = sch.bounds(m0)
    low = shelf(x0 + 7.62, ty + 111.76, mw - 12.7,
                (NOTE, "Two 74HC4067: each joins one of 16 wires to one input of the controller's converter. The first reads D+ and D- of ports 1 to 4, the temperatures and the two rails; the second D+, D-, CC1 and CC2 of ports 5 to 8.", 62),
                (WHY, "WHY READ THESE AT ALL\nThey answer what the PC cannot: is a board plugged in, which way up, does it ask for USB, or is a wire broken?", 50))
    section(x0, ty, mw, low + 5.08 - ty, "WHAT READS: TWO MULTIPLEXERS", "%d levels -> two inputs of the controller" % sum(z is not None for z in pins.MUX1 + pins.MUX2))
    tx, tw = x0 + mw + 7.62, bx + bw - (x0 + mw + 7.62)
    for i, net in enumerate(("TEMP_5V", "TEMP_SUP", "TEMP_IN", "TEMP_AIR", "LVL_5V", "LVL_3V3")):
        xi, yi = tx + 22.86 + i * 22 * G, ty + 45.72
        if i > 3:
            xi += 2 * G
        rail = "5V" if net == "LVL_5V" else "3V3"
        W((xi, yi), (xi + 10 * G, yi))
        up(part("R", rail, net), xi, yi)
        bottom = part("TH", net, "GND") if net.startswith("TEMP") else part("R", net, "GND")
        down(bottom, xi, yi)
        down(part("C", net, "GND"), xi + 7 * G, yi)
        port(xi + 10 * G, yi, net, face="right", shape="output", size=1.0)
        J(xi, yi)
    low2 = shelf(tx + 7.62, ty + 76.2, tw - 12.7,
                 (NOTE, "Four thermistors: beside the 5 V converter, among the supplies, at the input, and in the open for the room. At 25 C each has 10 kohm and the wire stands at half of 3.3 V; warmer, it falls.", 58),
                 (NOTE, "The 5 V rail, halved to fit the converter's range. The 3.3 V rail is the converter's own yardstick: its reading shows only that the divider is whole.", 40),
                 (WHY, "WHY TEMPERATURES\nThe unit has no fan. When the 5 V converter's place passes 90 C, the supplies' 85 or the input's 95, the firmware switches everything off. Nothing goes on again before it is 10 C cooler and a command has cleared the stop.", 58))
    section(tx, ty, tw, max(low, low2) + 5.08 - ty, "TEMPERATURES AND RAILS", "thermistor or divider -> multiplexer 1")


# ---- the two debug probes --------------------------------------------------------------------------------------------------------------
def probe_cell(n, x, y):
    tile(300 + 50 * n, 50)
    p_ = "PRB%d_" % n
    u, z = rp("P%d" % n, x, y, "PRB%d" % n, p_ + "RUN", p_ + "BOOT")
    tag(z[0], z[1], p_ + "BOOT", right=False, size=1.0)
    b = chip(the("BAT54C", A1=p_ + "BOOT"), z[0] - 6 * G, z[1], pin="A1", mirror="y", ref_at=(z[0] - 11 * G, z[1] + 3.4 * G), val_at=(z[0] - 11 * G, z[1] + 4.0 * G), fsize=1.0)
    b1, b2, k = xy(b, "A1"), xy(b, "A2"), xy(b, "K")
    W(z, b1)
    W((b1[0] + G, b1[1]), (b1[0] + G, b2[1]), b2)
    J(b1[0] + G, b1[1])
    W(k, (k[0] - 9 * G, k[1]))
    up(part("R", "3V3", "PRB_BOOT_N"), k[0] - 7 * G, k[1])
    J(k[0] - 7 * G, k[1])
    port(k[0] - 9 * G, k[1], "PRB_BOOT_N", face="left", shape="input", size=1.0)
    r = xy(u, "RUN")
    W(r, (r[0] - 17 * G, r[1]))
    up(part("R", "3V3", p_ + "RUN"), r[0] - 16 * G, r[1])
    J(r[0] - 16 * G, r[1])
    port(r[0] - 17 * G, r[1], p_ + "RUN", face="left", shape="input", size=1.0)
    # out to the target's side: a column of buffers and resistors, the clamps, the two sockets
    xs = xy(u, "GPIO4")[0]
    xx = xs + 12 * G
    ju = chip(the("SH 1x3", P1=p_ + "J_TX"), xx + 40 * G, y + 0 * G, pin="P1")
    jd = chip(the("SH 1x3", P1=p_ + "J_SWCLK"), xx + 40 * G, y + 26 * G, pin="P1")
    esd = chip(the("SRV05-4", IO1=p_ + "J_SWCLK"), xx + 40 * G, y + 48 * G, pin="IO1")
    for s, jj, pin, k in (("TX", ju, "P1", 0), ("SWCLK", jd, "P1", 0)):
        q = xy(jj, pin)
        net = p_ + "J_" + s
        W(q, (q[0] - 8 * G, q[1]))
        tag(q[0] - 2 * G, q[1], net, size=1.0, right=False)
        r = ser(part("R", p_ + s, net), q[0] - 8 * G, q[1], dx=-1, lead=0)
        port(r[0], r[1], p_ + s, face="left", shape="input", size=1.0)
    for s, y9, jj, src in (("RX", y + 6 * G, ju, p_ + "RX"), ("SWDIO", y + 32 * G, jd, p_ + "SWDI")):
        net = p_ + "J_" + s
        q = xy(jj, "P3")
        lv = chip(the("SN74LV1T34", A=net), xx + 14 * G, q[1] + 6 * G, pin="A", mirror="y")
        a = xy(lv, "A")
        xk = q[0] - 9 * G
        W(q, (xk, q[1]), (xk, a[1]), a)
        if s == "SWDIO":
            r = ser(part("R", p_ + s, net), xk, q[1], dx=-1, lead=10 * G)
            J(xk, q[1])
            port(r[0], r[1], p_ + s, face="left", shape="bidirectional", size=1.0)
        W((xk, a[1]), (xk + 4 * G, a[1]))
        J(xk, a[1])
        t = part("R", "3V3", net)
        z0 = ser(t, xk + 4 * G, a[1], lead=0)
        W(z0, (z0[0] + G, z0[1]))
        flag("3V3", z0[0] + G, z0[1], rot=90)
        tag(q[0] - 3.5 * G, q[1], net, up=False, size=1.0, right=False)
        decouple(lv, ["VCC"], [part("C", "3V3", "GND", "100n")], side=-1, rise=2 * G, first=5 * G)
        o = xy(lv, "Y")
        W(o, (o[0] - 2 * G, o[1]))
        port(o[0] - 2 * G, o[1], src, face="left", shape="output", size=1.0)
        finish(lv, stub=2 * G, size=1.0)
    for h in (ju, jd, esd):
        finish(h, stub=2 * G, size=1.0)
    finish(u, stub=2 * G, size=1.0)
    return u, ju, jd


def draw_probes(c):
    page_title("Two debug probes: SWD and a serial port each, on sockets of their own",
               "Each is what Raspberry Pi sells as its Debug Probe, built in: it loads, halts and reads the board's processor (SWD), and it is a serial port (UART). The PC sees each as a USB device of its own.", size=2.5)
    x0, y0, pw = 20.32, 50.8, 0
    y = y0
    for n in (1, 2):
        m0 = sch.mark()
        u, ju, jd = probe_cell(n, x0 + 109.22, y + 58.42)
        b = sch.bounds(m0)
        pw, ph = snap(b[2] + 7.62 - x0), snap(b[3] + 5.08 - y)
        wide = pw + 7.62 + 238.76
        section(x0, y, wide if n == 1 else pw, ph, "PROBE %d" % n, "USB from the probes' hub -> RP2354A -> 100 ohm and buffers -> two sockets")
        if n == 1:
            lv = [r for r, i in sch.M.parts.items() if i.type.value == "SN74LV1T34" and 350 <= int(r[1:]) < 400]
            orr = part_of("BAT54C", 350, 50)
            esd = part_of("SRV05-4", 350, 50)
            sig(xy(ju, "P1")[0] - 20 * G, y + 15.24, "sent: 0 or 3.3 V", at=(xy(ju, "P1")[0] - 6 * G, xy(ju, "P1")[1]), cols=26)
            sig(xy(jd, "P3")[0] - 20 * G, xy(jd, "P3")[1] - 13 * G, "read: from 0 or 1.8 V up to 0 or 3.3 V", at=(xy(jd, "P3")[0] - 7 * G, xy(jd, "P3")[1]), cols=20)
            low = shelf(x0 + pw + 2.54, y + 15.24, 233.68,
                        (NOTE, "%s, an RP2354A: a microcontroller with 2 MB of flash inside. It runs Raspberry Pi's debugprobe program, with two small files of ours added, and has the Debug Probe's pin numbers: SWCLK 12, SWDIO 14 and read back on 13, UART 4 and 5." % u.ref, 58),
                        (NOTE, "The sockets are those of Raspberry Pi's 3-pin debug cable: JST SH, 1 mm. The upper one is the serial port, the lower one SWD; ground is in the middle. A host's socket mirrors a target's: here pin 1 of the serial port sends.", 58),
                        (NOTE, "%s and %s, SN74LV1T34: buffers that take 1.8 V logic for high while they run from 3.3 V." % tuple(sorted(lv)), 50),
                        (WHY, "WHY THE BUFFERS\nMany boards run at 1.8 V. The RP2354A promises to see a high only from 2.0 V.", 50),
                        (WHY, "WHY BUILT IN, AND NOT TWO PROBES ON CABLES\nThey sit behind the isolator with everything else. And a command restarts a probe that hangs, or makes it wait for a new program from the PC: the controller holds its RUN and BOOT wires.", 56),
                        (WHY, "WHY ONE DIODE EACH IN THE BOOT WIRE\nOne wire from the controller pulls both boot pins low, through %s here. Without the diode one probe would disturb the other whenever it reads its flash, which uses the same pin." % orr, 56),
                        (WHY, "WHY 10 kohm AT SWDIO AND NOT 100\nThe chip's own pin pulls down with 36 to 113 kohm until a debugger connects. Against 100 kohm the wire would stand halfway, neither low nor high.", 54),
                        (WHY, "WHY THE CLAMP'S SUPPLY PIN IS OPEN\n%s takes sparks: it conducts from 6 V up and holds 15 V at most at 4 A. Its pin 5 is left open: joined to 3.3 V, a live board could feed this unit through it while it is off." % esd, 54),
                        (WARN, "THE OUTPUTS ARE 3.3 V\nSWCLK, SWDIO and TX drive 3.3 V through 100 ohm. A chip that runs at 1.8 V and does not bear 3.3 V on its pins must not be joined here.", 58))
            y += max(ph, low + 5.08 - y) + 7.62
            continue
        tx = x0 + pw + 7.62
        low = shelf(tx + 7.62, y + 15.24, 228.6,
                    (NOTE, "The parts round the chip are Raspberry Pi's minimal circuit, laid out as theirs: the coil and capacitors of its own 1.1 V converter, a 12 MHz crystal (another maker's on rev A) with 1 kohm in its drive, 27 ohm in each USB wire.", 58),
                    (WHY, "WHY THE SAME CHIP THREE TIMES\nThe controller of this unit is an RP2354A too. One part to buy, one block of copper to get right, and it is a block that Raspberry Pi has tried.", 58),
                    (WHY, "WHY NO FLASH CHIP BESIDE IT\nThe RP2354A is an RP2350A with its flash inside: one part fewer, and of its fast wires only the select wire comes out, for BOOT.", 58))
        section(tx, y, 238.76, low + 5.08 - y, "BOTH PROBES", "the same circuit twice")


# ---- voltage inputs, contacts, Qwiic ----------------------------------------------------------------------------------------------------
def draw_inputs(c):
    page_title("16 voltage inputs, 8 contacts, 2 Qwiic sockets",
               "What a hand does with a meter's probes, a finger on a button and a jumper: this page measures a board's voltages, closes its contacts, and talks to its I2C sensors.", size=2.5)
    x0, y0 = 20.32, 50.8
    fs = 1.2 * (1 + 1e6 / (V_["R_VIN_BOT"] * V_["Z_ADC"] / (V_["R_VIN_BOT"] + V_["Z_ADC"])))
    # ---- the dividers
    tile(620, 80)
    lw = 370.84
    for i in range(1, 17):
        r_, col = divmod(i - 1, 4)
        xx, yy = x0 + 22.86 + col * 34 * G, y0 + 35.56 + r_ * 13 * G
        port(xx, yy, "VIN%d" % i, face="left", shape="input", size=1.0)
        q = ser(part("R", "VIN%d" % i, "AIN%d" % i), xx, yy)
        W(q, (q[0] + 11 * G, yy))
        bottom, cap = part("R", "AIN%d" % i, "GND"), part("C", "AIN%d" % i, "GND")
        down(bottom, q[0] + G, yy)
        down(cap, q[0] + 7 * G, yy)
        port(q[0] + 11 * G, yy, "AIN%d" % i, face="right", shape="output", size=1.0)
        if i == 1:
            sig(xx + 12.7, y0 + 12.7, "30 V at the header are %.2f V here" % (30 * 1.2 / fs), at=(q[0] + 4 * G, yy), cols=36)
            names = bottom, cap
    low = shelf(x0 + 7.62, y0 + 35.56 + 3 * 13 * G + 30.48, lw - 12.7,
                (NOTE, "Sixteen alike. 1 Mohm over 37.4 kohm divides the voltage by about 30, so that the converter's 1.2 V become %.0f V, positive or negative." % fs, 50),
                (WHY, "WHY AS MUCH AS 1 Mohm\nThe input is on a wire that somebody holds against a board. A slip to 50 V sends only 50 uA through 1 Mohm; and a circuit that is measured hardly notices it.", 54),
                (WHY, "WHY 1 nF\nIt keeps out what is faster than 4.9 kHz and holds the voltage still while the converter samples it.", 42),
                (WARN, "MADE FOR 35 V, PLUS OR MINUS\nDown to %.0f V, up to +60 V nothing is harmed. Not for the mains. Ground is the bench's: measure only what shares it." % -V_["V_IN_NEG"], 50))
    lh = low + 5.08 - y0
    section(x0, y0, lw, lh, "THE 16 DIVIDERS", "header -> 1 Mohm over 37.4 kohm -> converter")
    # ---- the converters
    tile(600, 20)
    ax = x0 + lw + 7.62
    pos = []
    m0 = sch.mark()
    for a in (0, 1):
        ad = chip(the("ADS131M08", REFIN="REF%d" % (a + 1)), ax + 45.72 + a * 187.96, y0 + 60.96, pin="AIN0P")
        for ch in range(8):
            p, q = xy(ad, "AIN%dP" % ch), xy(ad, "AIN%dN" % ch)
            port_l = (p[0] - 6 * G, p[1])
            W(p, port_l)
            port(port_l[0], port_l[1], "AIN%d" % (8 * a + ch + 1), face="left", shape="input", size=1.0)
            W(q, (q[0] - 2 * G, q[1]))
        q0, q7 = xy(ad, "AIN0N"), xy(ad, "AIN7N")
        # the negative inputs, one bar down to ground: it passes the positive ones' wires without a dot
        W((q0[0] - 2 * G, q0[1]), (q0[0] - 2 * G, max(q0[1], q7[1]) + 2 * G))
        for ch in range(1, 8):
            J(q0[0] - 2 * G, xy(ad, "AIN%dN" % ch)[1])
        gnd(q0[0] - 2 * G, max(q0[1], q7[1]) + 2 * G)
        decouple(ad, ["AVDD"], [part("C", "3V3_ADC", "GND", "1u")], side=-1, first=8 * G)
        decouple(ad, ["DVDD"], [part("C", "3V3", "GND", "1u")], side=+1)
        grounds(ad, ["13", "28", "25"])
        for pin in ("REFIN", "CAP"):
            p = xy(ad, pin)
            down(part("C", netof(ad.ref, pin), "GND"), p[0], p[1], drop=2 * G)
            name_v(p[0], p[1] + G, netof(ad.ref, pin))
        p = xy(ad, "DOUT")
        r = ser(part("R", "ADC_SDO%d" % (a + 1), "ADC_MISO"), p[0], p[1], lead=8 * G)
        tag(p[0] + 2 * G, p[1], "ADC_SDO%d" % (a + 1), up=False, size=1.0)
        port(r[0], r[1], "ADC_MISO", face="right", shape="output", size=1.0)
        if a == 1:
            p = xy(ad, "DRDY")
            W(p, (p[0] + 3 * G, p[1]))
            r = ser(part("R", "ADC_DRDY2_N", "3V3"), p[0] + 3 * G, p[1], lead=5 * G)
            W(r, (r[0] + G, r[1]))
            flag("3V3", r[0] + G, r[1], rot=90)
            tag(p[0] + G, p[1], "ADC_DRDY2_N", up=False, size=1.0)
        finish(ad, stub=2 * G, size=1.0)
        pos.append(ad)
    p = (ax + 101.6, y0 + 25.4)
    flagged("3V3", *p)
    q = ser(part("FB", "3V3", "3V3_ADC"), p[0], p[1], lead=3 * G, text="below")
    flagged("3V3_ADC", *q)
    p = (ax + 160.02, y0 + 25.4)
    port(p[0], p[1], "ADC_MCLK", face="left", shape="input", size=1.0)
    q = ser(part("R", "ADC_MCLK", "ADC_CK"), *p)
    port(q[0], q[1], "ADC_CK", face="right", shape="output", size=1.0)
    b = sch.bounds(m0)
    aw = snap(b[2] + 7.62 - ax)
    low = shelf(ax + 7.62, snap(b[3] + 7.62), aw - 12.7,
                (NOTE, "%s and %s, ADS131M08: eight converters of 24 bits each. They take voltages below ground too. The controller gives both one clock, %.0f MHz, and one SYNC, so all 16 inputs are read at the same moment." % (pos[0].ref, pos[1].ref, V_["MCLK_HZ"] / 1e6), 58),
                (WHY, "WHY NOT THE CONTROLLER'S OWN CONVERTER\nIt reads 0 to 3.3 V, 12 bits, one input after another. These two read below ground too, finer, and all sixteen together.", 54),
                (WHY, "WHY EACH INPUT IS CALIBRATED\nThe converter's own %.0f kohm stand beside the 37.4 and change the division. That is counted in, but it differs from chip to chip." % (V_["Z_ADC"] / 1e3), 50),
                (NOTE, "A bead and 1 uF give the converters a quieter 3.3 V than the logic has.", 38))
    ah = low + 5.08 - y0
    top = max(lh, ah)
    section(ax, y0, aw, ah, "THE TWO CONVERTERS", "16 divided voltages -> SPI -> controller")
    # ---- the headers
    ty = snap(y0 + top + 7.62)
    hw = 172.72
    for a in (0, 1):
        h = chip(the("2x8", P1="VIN%d" % (8 * a + 1)), x0 + 38.1 + a * 76.2, ty + 27.94, pin="P1")
        finish(h, stub=2 * G, size=1.0)
        hb = box_of(h)
    low = shelf(x0 + 7.62, hb[3] + 12.7, hw - 12.7,
                (NOTE, "Two headers of 2 x 8 pins, 2.54 mm: inputs 1 to 8 and 9 to 16. Beside each input is a pin of ground, so that a pair of jumper wires fits.", 58))
    hh = low + 5.08 - ty
    # ---- the contacts
    tile(700, 20)
    cx = x0 + hw + 7.62
    for i in range(1, 9):
        r_, col = divmod(i - 1, 2)
        xx, yy = cx + 25.4 + col * 43 * G, ty + 30.48 + r_ * 11 * G
        port(xx, yy, "CONT%d" % i, face="left", shape="input", size=1.0)
        r = part("R", "CONT%d" % i, "CONT%d_A" % i)
        q = ser(r, xx, yy)
        o = chip(the("GAQY212GS", A="CONT%d_A" % i), q[0] + 8 * G, yy, pin="A")
        W(q, xy(o, "A"))
        tag(q[0] + G, yy, "CONT%d_A" % i, size=1.0)
        finish(o, stub=2 * G, size=1.0)
        if i == 1:
            first, r1 = o, r
    h = chip(the("2x8", P1="K1A"), cx + 25.4 + 92 * G, ty + 35.56)
    h_ = box_of(h)
    finish(h, stub=2 * G, size=1.0)
    kw = snap(h_[2] + 12 * G - cx)
    low = shelf(cx + 7.62, ty + 30.48 + 3 * 11 * G + 25.4, kw - 12.7,
                (NOTE, "%s, a GAQY212GS: a photo-relay. A light inside closes a switch that has no wire to this unit, 0.6 ohm at the most. It presses a board's button, holds its BOOT jumper or closes its reset." % first.ref, 58),
                (WHY, "WHY A PHOTO-RELAY\nIt passes current both ways round, at that board's own voltage, and it makes no contact with this unit's ground. A small relay with a coil would wear out and wants a driver.", 56),
                (NOTE, "%s, %s, sets the light's current: some 9.5 mA, 5.4 at the least, where the maker recommends 5 to 30. The expander's line feeds it directly; open with no program." % (r1, design.fmt_r(V_["R_RELAY"])), 52),
                (WARN, "60 V, 0.8 A AT MOST\n0.45 A where the board is at 85 C. More can destroy it, and it may then stay closed.", 36))
    ch = low + 5.08 - ty
    hh = max(hh, ch)
    section(x0, ty, hw, hh, "THE INPUTS' HEADERS", "")
    section(cx, ty, kw, hh, "EIGHT CONTACTS", "expander X3 -> light -> switch -> header")
    # ---- Qwiic
    tile(720, 20)
    ty = snap(ty + hh + 7.62)
    m0 = sch.mark()
    yq = ty + 35.56
    for i in (1, 2):
        q_ = "QW%d_" % i
        xx = x0 + 12.7 + (i - 1) * 84 * G
        s = chip(the("TPS2553", EN="EN_QW%d" % i), xx + 14 * G, yq, pin="IN", words="top")
        a = xy(s, "IN")
        W(a, (a[0] - 6 * G, a[1]))
        flagged("3V3", a[0] - 6 * G, a[1])
        down(part("C", "3V3", "GND", "1u"), a[0] - 3 * G, a[1])
        e = xy(s, "EN")
        W(e, (e[0] - 6 * G, e[1]))
        port(e[0] - 6 * G, e[1], "EN_QW%d" % i, face="left", shape="input", size=1.0)
        down(part("R", "EN_QW%d" % i, "GND"), e[0] - 3 * G, e[1])
        p = xy(s, "ILIM")
        down(part("R", q_ + "ILIM", "GND"), p[0], p[1], drop=2 * G)
        name_v(p[0], p[1] + G, q_ + "ILIM")
        o = xy(s, "OUT")
        xo = o[0]
        j = chip(the("Qwiic", SDA=q_ + "SDA"), xo + 40 * G, o[1], pin="3V3")
        W(o, xy(j, "3V3"))
        tag(xo + G, o[1], q_ + "3V3", size=1.0)
        down(part("C", q_ + "3V3", "GND", "10u"), xo + 6 * G, o[1])
        for k, l in enumerate(("SDA", "SCL")):
            pj = xy(j, l)
            yl = o[1] + (12 + 6 * k) * G
            xr = xo + (18 + 6 * k) * G
            xd = xo + (36 - 2 * k) * G
            r = vser(part("R", q_ + "3V3", q_ + l), xr, o[1], lead=2 * G)
            J(xr, o[1])
            W(r, (xr, yl))
            W((xr, yl), (xd, yl), (xd, pj[1]), pj)
            J(xr, yl)
            tag(xr + 2 * G, yl, q_ + l, size=1.0)
            m = ser(part("R", q_ + l, q_ + l + "_M"), xr, yl, dx=-1, lead=(1 + 6 * k) * G)
            port(m[0], m[1], q_ + l + "_M", face="left", shape="bidirectional", size=1.0)
        finish(s, stub=2 * G, size=1.0)
        finish(j, stub=2 * G, size=1.0)
        if i == 1:
            sw = s
    d = chip(the("SRV05-4", IO1="QW1_SDA"), x0 + 12.7 + 180 * G, yq + 4 * G, pin="IO1")
    finish(d, stub=2 * G, size=1.0)
    b = sch.bounds(m0)
    qw = max(snap(b[2] + 7.62 - x0), hw + 7.62 + kw, lw + 7.62 + aw)
    low = shelf(x0 + 7.62, snap(b[3] + 7.62), qw - 12.7,
                (NOTE, "Qwiic: SparkFun's four-wire socket for I2C sensors, 3.3 V only. The controller asks here for any sensor or chip that a program names. Each socket has a bus of its own: two boards with the same address do not meet.", 58),
                (NOTE, "%s, a TPS2553: it puts 3.3 V on pin 2 when a program asks, stops near 330 mA, and blocks backwards. 250 are meant for the board there." % sw.ref, 46),
                (WHY, "WHY THE PULL-UPS GO TO PIN 2, NOT TO THE 3.3 V RAIL\nIf the board feeds pin 2 itself, the bus follows that board's supply. And with nothing on pin 2 there is nothing on the bus.", 56),
                (WHY, "WHY THE CLAMP'S SUPPLY PIN IS OPEN\nAs at the probes: a live board on a unit that is off must find no way into its 3.3 V.", 48),
                (WARN, "3.3 V ONLY\n5 V on these wires is more than the sockets are made for.", 34))
    section(x0, ty, qw, low + 5.08 - ty, "TWO QWIIC SOCKETS", "controller -> 100 ohm -> SDA and SCL;  3.3 V -> limited switch -> pin 2")


SHEETS = collections.OrderedDict([
    ("control", ( "the controller, the expanders, the multiplexers", draw_control)),
    ("upstream", ( "the PC's cable, the isolator, the hubs", draw_upstream)),
    ("probes", ( "the two debug probes", draw_probes)),
    ("usba", ( "USB ports 1 to 4", draw_usba)),
    ("usbc", ( "USB ports 5 to 8", draw_usbc)),
    ("supplies", ( "the programmable supplies", draw_supplies)),
    ("out12", ( "the 12 V outputs", draw_out12)),
    ("inputs", ( "voltage inputs, contacts, Qwiic", draw_inputs)),
    ("power", ( "the 12 V input and the rails", draw_power)),
])
