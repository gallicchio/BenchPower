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


def name_v(x, y, net, size=0.8):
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
    decouple(d, ["VDD"], [part("C", "5V", "GND", "100n")], side=+1, rise=2 * G)
    finish(d, stub=2 * G, size=1.0)
    return d


# ---- the electronic fuse and what surrounds it --------------------------------------------------------------------------
def fuse(name, x, y, vin, src, ovlo=None, alert_at=None, r_ilm=None):
    """TPS259474L with its input pin at (x, y). The enable comes from the left; its node runs down at x - 5 G to the row
    alert_at for the monitor's alarm. Returns the chip."""
    en = "ENA_" + name
    u = chip(the("TPS259474L", EN=en), x, y, pin="IN")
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
            port(top[0], top[1], vin, face="left", shape="input", size=1.0)
        else:
            up(t, m[0], m[1])
        tag(o[0] - G, o[1], ovlo, up=False, size=0.8)
    for pin, kind in (("DVDT", "C"), ("ILM", "R"), ("ITIMER", "C")):
        p = xy(u, pin)
        net = netof(u.ref, pin)
        down(part(kind, net, "GND"), p[0], p[1], drop=2 * G)
        name_v(p[0], p[1] + G, net)
    grounds(u, ["GND", "PGTH"])
    return u


def globals_tag(x, y, net):
    tag(x, y, net, up=True, right=False, size=0.8)


def monitor(ref_alert, xs, y, plus, minus, drop=6 * G, vbus_from_minus=True):
    """The INA226 under a shunt whose ends are at xs = (left, right) on the line y. Returns the chip."""
    u = chip(the("INA226", **{"IN+": plus, "IN-": minus}), (xs[0] + xs[1]) / 2, y + drop + 20 * G / 2)
    return u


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
    heading(x - 22 * G, y - 6 * G, "12 V output %d" % n)
    al = y + 32 * G
    u = fuse(t, x, y, "12V", "EN_12V%d" % n, alert_at=al)
    o = xy(u, "OUT")
    W(o, (o[0] + 4 * G, o[1]))
    tag(o[0] + G, o[1], t + "_SW", size=0.8)
    far, m = shunt_and_monitor(t + "_SW", out, o[0] + 4 * G, o[1], "20m")
    a = xy(m, "ALERT")
    n0 = xy(u, "EN")[0] - 5 * G
    W(a, (a[0] - 3 * G, a[1]), (a[0] - 3 * G, al), (n0, al))
    tag(far[0] + 2 * G, o[1], out, size=1.0)
    W(far, (far[0] + 9 * G, o[1]))
    e = guard(out, far[0] + 9 * G, o[1], ["22u"])
    j = chip(the("5.5x2.1", TIP=out), e + 10 * G, o[1], pin="TIP")
    W((e, o[1]), xy(j, "TIP"))
    led("12V%d" % n, e - 2 * G, o[1] + 16 * G)
    for h in (u, m, j):
        finish(h, stub=2 * G, size=1.0)
    return u, m, j


def draw_out12(c):
    title(25.4, 25.4, "Eight switched 12 V outputs: 3 A each, 8 A together")
    hs = {}
    for n in range(1, 9):
        col, r = divmod(n - 1, 4)
        hs[n] = out12_cell(n, 88.9 + col * 317.5, 66.04 + r * 121.92)
    u, m, j = hs[1]
    about(u, "TPS259474L, electronic fuse. Off until its enable passes 1.2 V: the expander's lines are inputs after reset, so "
             "100k holds it off with no firmware.\n- ILM %s: trips at %.2f A.\n- DVDT 4n7: the output rises at %.2f V/ms, so a board's "
             "capacitors do not trip it.\n- ITIMER 2n2: about 2 ms of overload allowed." % (
                 design.fmt_r(V_["R_ILM_12V"]), 3334 / V_["R_ILM_12V"], 2000 / 4700.0), cols=54, dx=40.0, dy=20.0)
    about(m, "INA226 reads the output's voltage and current (20 mohm). Its ALERT pulls the fuse's enable low when the firmware's "
             "limit is passed: no code runs in between.", cols=44, dx=30.0, dy=10.0)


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
        tag(p[0] + G, p[1], net, size=0.8)
        xt = p[0] + 11 * G
        tee(xt, p[1])
        W((xt, p[1]), (xt, p[1] + dy * G))
        q = ser(part("R", net, lvl), xt, p[1] + dy * G)
        W(q, (q[0] + 7 * G, q[1]))
        down(part("C", lvl, "GND"), q[0] + G, q[1])
        port(q[0] + 7 * G, q[1], lvl, face="right", shape="output", size=1.0)
    return u, pull, at, (a[1], b[1])


def usba_cell(n, x, y):
    tile(1000 + 100 * n)
    t, vb, sw = "U%d" % n, "VBUS%d" % n, "VBSW%d" % n
    heading(x - 22 * G, y - 6 * G, "USB port %d (type A)" % n)
    al = y + 32 * G
    u = fuse(t, x, y, "5V", "EN_USB%d" % n, ovlo="OV_" + t, alert_at=al)
    o = xy(u, "OUT")
    W(o, (o[0] + 4 * G, o[1]))
    tag(o[0] + G, o[1], sw, size=0.8)
    far, m = shunt_and_monitor(sw, vb, o[0] + 4 * G, o[1], "20m")
    a = xy(m, "ALERT")
    n0 = xy(u, "EN")[0] - 5 * G
    W(a, (a[0] - 3 * G, a[1]), (a[0] - 3 * G, al), (n0, al))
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
    led("USB%d" % n, e + 6 * G, o[1] + 12 * G)
    for h in (u, m, d, j):
        finish(h, stub=2 * G, size=1.0)
    return u, m, d, j


def draw_usba(c):
    title(25.4, 25.4, "USB ports 1 to 4, type A: 5 V at 1.5 A, power and data switched apart")
    hs = {}
    for n in range(1, 5):
        r, col = divmod(n - 1, 2)
        hs[n] = usba_cell(n, 88.9 + col * 393.7, 66.04 + r * 213.36)
    u, m, d, j = hs[1]
    about(d, "TS5USBC402, a USB 2.0 cross switch whose connector side takes a VBUS of up to 18 V (20 V is its absolute maximum).\n- OE high (100k): the data lines are open "
             "with no firmware.\n- SEL1 and SEL2 together exchange D+ and D-, for a board whose pair is wired reversed.", cols=52, dy=8 * G)
    about(u, "OVLO: the fuse opens if the 5 V rail itself passes %.2f V." % 5.69, cols=44, dx=60.0, dy=12 * G)


def usbc_cell(n, x, y):
    tile(1000 + 100 * n)
    t, tv, vb, sw, sup = "U%d" % n, "V%d" % n, "VBUS%d" % n, "VBSW%d" % n, "SUP%d" % (n - 4)
    heading(x - 22 * G, y - 6 * G, "USB port %d (type C), 5 V or supply %d" % (n, n - 4))
    y2 = y + 44 * G
    al1, al2 = y + 32 * G, y2 + 32 * G
    u = fuse(t, x, y, "5V", "EN_USB%d" % n, ovlo="OV_" + t, alert_at=al1)
    u2 = fuse(tv, x, y2, sup, "EN_PSV%d" % n, ovlo="OV_" + tv, alert_at=al2)
    o, o2 = xy(u, "OUT"), xy(u2, "OUT")
    tag(o[0] + G, o[1], sw, size=0.8)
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
    tag(a[0] - G, a[1], "TRIP%d" % n, size=0.8)
    # the interlock: unless this transistor holds the lock-out pin at ground, above 5.7 V the second fuse stays open
    ov = xy(u2, "OVLO")
    xq, yq = ov[0] - 14 * G, ov[1] + 5.08 + 2 * G
    q = chip(the("2N7002"), xq, yq, ref_at=(xq + 4.0, yq - 0.3), val_at=(xq + 4.0, yq + 0.3), fsize=1.0)
    dq, sq, gq = xy(q, "D"), xy(q, "S"), xy(q, "G")
    W((ov[0] - 2 * G, ov[1]), (dq[0], ov[1]), dq)
    J(ov[0] - 2 * G, ov[1])
    W(sq, (sq[0], sq[1] + G))
    gnd(sq[0], sq[1] + G)
    W(gq, (gq[0] - 5 * G, gq[1]))
    port(gq[0] - 5 * G, gq[1], "UNLOCK%d" % n, face="left", shape="input", size=1.0)
    down(part("R", "UNLOCK%d" % n, "GND"), gq[0] - 2 * G, gq[1], text="left")
    tag(far[0] + 2 * G, o[1], vb, size=1.0)
    W(far, (far[0] + 9 * G, o[1]))
    e = guard(vb, far[0] + 9 * G, o[1], ["22u"])
    xj = e + 28 * G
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
        tag(p[0] + G, p[1], cc, size=0.8)
        xt = p[0] + 5 * G
        q1 = ser(part("R", cc, cc + "_R"), xt, p[1])
        xb = q1[0] + 6 * G
        W(q1, (xb, q1[1]))
        tag(q1[0] + G, q1[1], cc + "_R", size=0.8)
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
    led("USB%d" % n, xj + 22 * G, o[1] + 4 * G)
    for h in (u, u2, m, d, b, q, j):
        finish(h, stub=2 * G, size=1.0)
    return dict(u=u, u2=u2, m=m, d=d, b=b, q=q, j=j)


def draw_usbc(c):
    title(25.4, 25.4, "USB ports 5 to 8, type C: 5 V at 3 A, or a programmable supply on VBUS")
    hs = {}
    for n in range(5, 9):
        r, col = divmod(n - 5, 2)
        hs[n] = usbc_cell(n, 88.9 + col * 432.0, 66.04 + r * 256.54)
    tile(530, 10)
    for i, (a, b) in enumerate(((5, 6), (7, 8))):
        d = chip(the("SRV05-4", IO1="CC%dA_R" % a), 114.3 + i * 101.6, 594.36, pin="IO1")
        decouple(d, ["VCC"], [part("C", "3V3", "GND", "100n")], side=+1)
        finish(d, stub=2 * G, size=1.0)
        if i == 0:
            about(d, "SRV05-4: a VBUS short to a CC pin pushes current through 2k2 into the 3.3 V rail's diode, not into the "
                     "expander.", cols=44, dy=2 * G)
    h = hs[5]
    about(h["u2"], "The second source: a programmable supply, for a board that asks for another voltage. Two things guard a 5 V "
                   "board from it.\n- OVLO keeps this fuse open above 5.69 V until the firmware raises UNLOCK, on a command that names the "
                   "port and the voltage.\n- Its enable is off with no firmware.", cols=56, dx=40.0, dy=10 * G)
    about(h["j"], "The type-C pull-ups to 3.3 V: 36.2k offers 0.5 A, 12.0k offers 1.5 A, 4.7k offers 3 A. All open: the board sees no "
                  "host.", cols=48, dx=20.0, dy=4 * G)


# ---- the programmable supplies -------------------------------------------------------------------------------------------------
def supply_cell(n, x, y):
    tile(3000 + 100 * n)
    p, out, en = "S%d_" % n, "SUP%d" % n, "ENA_S%d" % n
    heading(x - 50 * G, y - 14 * G, "Programmable supply %d: 0.8 to 20 V, 5 A" % n)
    u = chip(the("TPS55288"), x, y, pin="DR1H")
    dh, s1, dl = xy(u, "DR1H"), xy(u, "SW1"), xy(u, "DR1L")
    xq = dh[0] - 10 * G
    qh = chip(the("AON7544", G=p + "HR"), xq, dh[1], pin="G", mirror="y")
    ql = chip(the("AON7544", G=p + "LG"), xq, dl[1], pin="G", mirror="y")
    W(dl, xy(ql, "G"))
    rg = ser(part("R", p + "HG", p + "HR"), dh[0] - 3 * G, dh[1], dx=-1)
    W(dh, (dh[0] - 3 * G, dh[1]))
    W(rg, xy(qh, "G"))
    tag(dh[0] - G, dh[1], p + "HG", size=0.8)                  # not at 2 G: SW1's wire crosses there, and a label on a crossing joins the two
    tag(rg[0], rg[1], p + "HR", right=False, size=0.8)
    tag(dl[0] - 4 * G, dl[1], p + "LG", size=0.8)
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
    tag(xl + 2 * G, yt, p + "SW1", size=0.8)
    xm = (b1[0] + b2[0]) / 2
    W((b1[0], yt), (snap(xm - 4 * G), yt))
    e = ser(part("L", p + "SW1", p + "SW2"), snap(xm - 4 * G), yt)
    s2 = [xy(u, "21"), xy(u, "25")]
    xs = s2[0][0] + 2 * G
    W(e, (xs, yt), (xs, s2[1][1]))
    W(s2[0], (xs, s2[0][1]))
    W(s2[1], (xs, s2[1][1]))
    J(xs, s2[0][1])
    tag(xs - 4 * G, yt, p + "SW2", size=0.8)
    # its snubber
    J(xs, yt)
    W((xs, yt), (xs + 7 * G, yt))
    k = vser(part("R", p + "SW2", p + "SN"), xs + 7 * G, yt)
    name_v(k[0], k[1], p + "SN")
    down(part("C", p + "SN", "GND"), k[0], k[1])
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
        tag(z[0] - G, z[1], p + pin, up=(pin == "SCL"), right=False, size=0.8)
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
    tag(xb + G, yo, p + "VO", size=0.8)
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
    for h in (u, m, j, t):
        finish(h, stub=2 * G, size=1.0)
    return u, m, j, qh


def draw_supplies(c):
    title(25.4, 25.4, "Four programmable supplies: a buck-boost converter each, set over I2C")
    hs = {}
    for n in range(1, 5):
        r, col = divmod(n - 1, 2)
        hs[n] = supply_cell(n, 187.96 + col * 497.84, 88.9 + r * 256.54)
    u, m, j, q = hs[1]
    about(u, "TPS55288: four-switch buck-boost converter, the 12 V side's pair outside, the output's pair inside.\n- The voltage "
             "comes over I2C in steps of 5 to 20 mV, the current limit in 50 mA steps across the 10 mohm it shares with the monitor.\n- "
             "RILIM %s: 10.4 A average in the inductor. FSW 49.9k: 400 kHz.\n- MODE gives the address, 0x74 or 0x75, two on each bus."
          % design.fmt_r(V_["R_ILIM_SUP"]), cols=60, dx=60.0, dy=20 * G)


# ---- the input and the rails -----------------------------------------------------------------------------------------------------
def draw_power(c):
    title(25.4, 25.4, "The 12 V input, 5.1 V and 3.3 V")
    tile(200, 20)
    x, y = 63.5, 81.28
    heading(x - 10 * G, y - 12 * G, "12 V in: fuse, reverse and over-voltage cut-off, meter")
    j = chip(the("XT60"), x, y, pin="P")
    a = ser(part("F", "12V_XT", "12V_IN"), x, y, lead=3 * G)
    tag(x + G, y, "12V_XT", size=0.8)
    b = (a[0] + 4 * G, y)
    W(a, b)
    down(part("D", "12V_IN", "GND", "SMBJ24CA"), b[0], y, flip=False)
    flagged("12V_IN", b[0] + 4 * G, y)
    W(b, (b[0] + 4 * G, y))
    down(part("C", "12V_IN", "GND", "100n"), b[0] + 8 * G, y)
    W((b[0] + 4 * G, y), (b[0] + 8 * G, y))
    # the controller hangs below the two transistors, each over its gate pin
    xa = b[0] + 14 * G
    u = chip(the("LM74800"), xa, y + 16 * G, pin="A")
    W((b[0] + 8 * G, y), (xa, y))
    W((xa, y), xy(u, "A"))
    J(xa, y)
    g1, g2 = xy(u, "DGATE"), xy(u, "HGATE")
    q1 = chip(the("BSC014N04LS", S="12V_IN"), g1[0], y + 5.08 + 2.54, pin="G", rot=90, mirror="y", ref_at=(g1[0] - 3.0, y - 2.6), val_at=(g1[0] - 3.0, y - 2.3), fsize=1.0)
    q2 = chip(the("BSC014N04LS", S="12V_SW"), g2[0], y + 5.08 + 2.54, pin="G", rot=90, ref_at=(g2[0] - 3.0, y - 2.6), val_at=(g2[0] - 3.0, y - 2.3), fsize=1.0)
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
    tag(vs[0] + 2 * G, y, "12V_MID", size=0.8)
    yy = y + 9 * G
    W(cap, (cap[0], yy))
    e = ser(part("C", "IN_CAP", "12V_MID"), vs[0], yy, lead=0)
    J(vs[0], yy)
    W(e, (cap[0], yy))
    name_v(cap[0], y + 12 * G, "IN_CAP")
    xm = cap[0] + 6 * G
    down(part("C", "12V_MID", "GND"), xm, y)
    r = ser(part("R", "HGATE", "HG_SLOW"), g2[0], y + 7 * G, dx=-1)
    down(part("C", "HG_SLOW", "GND"), r[0] - G, y + 7 * G, text="left")
    W(r, (r[0] - G, y + 7 * G))
    tag(r[0], y + 7 * G, "HG_SLOW", right=False, size=0.8)
    s = xy(q2, "S")
    o = xy(u, "OUT")
    dz = ser(part("D", "HGATE", "12V_SW"), g2[0], y + 10 * G, text="below", lead=G, flip=True)
    J(g2[0], y + 10 * G)
    J(o[0], y + 10 * G)
    W(dz, (o[0], y + 10 * G))
    W(s, (o[0], y))
    W((o[0], y), o)
    J(o[0], y)
    tag(o[0] + G, y, "12V_SW", size=0.8)
    W((o[0], y), (o[0] + 6 * G, y))
    far, m = shunt_and_monitor("12V_SW", "12V", o[0] + 6 * G, y, "1m")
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
    tag(w[0] - G, w[1], "IN_SW", right=False, size=0.8)
    J(z[0], ov[1])
    down(part("R", "IN_OV", "GND"), z[0], ov[1])
    tag(ov[0] - G, ov[1], "IN_OV", up=False, size=0.8)
    q = xy(u, "EN")
    W(q, (q[0] - 2 * G, q[1]))
    up(part("R", "12V_IN", "IN_UV"), q[0] - 2 * G, q[1])
    down(part("R", "IN_UV", "GND"), q[0] - 2 * G, q[1])
    tag(q[0] - G, q[1], "IN_UV", up=False, size=0.8)
    for h in (j, u, m):
        finish(h, stub=2 * G, size=1.0)
    about(u, "LM74800 with two MOSFETs.\n- The left one is an ideal diode: a reversed supply never reaches the board.\n- The right one "
             "opens above %.1f V in and below %.1f V, so a 24 V supply does no harm.\n- SW feeds the over-voltage divider only while the "
             "chip is on. Pad 13 is left open, as its data sheet requires." % (15.4, 9.8), cols=60, dx=20.0, dy=6 * G)
    about(m, "INA226 across 1 mohm: the whole input's current. Its ALERT pulls ALLOFF_N: past the limit every output drops "
             "together.", cols=44, dx=30.0, dy=4 * G)

    y2 = y + 76 * G
    heading(x - 10 * G, y2 - 10 * G, "5.1 V, 8 A, for the USB ports")
    tile(210, 50)
    u, xe, yo = buck("TPS56A37", x + 24 * G, y2, "EN_5V", "FB_5V", "SW_5V", "BST_5V", "5V_L", ["100n", "22u", "22u", "22u"])
    for pin, kind in (("MODE", "R"), ("SS", "C")):
        p_ = xy(u, pin)
        W(p_, (p_[0] - 2 * G, p_[1]))
        down(part(kind, netof(u.ref, pin), "GND"), p_[0] - 2 * G, p_[1], drop=0)
        tag(p_[0] - G, p_[1], netof(u.ref, pin), size=0.8)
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
    down(part("C", "5V", "GND", "220u"), xe, yo)
    W((xe, yo), (xe + 5 * G, yo))
    down(part("C", "5V", "GND", "220u"), xe + 5 * G, yo)
    for h in (u, m):
        finish(h, stub=2 * G, size=1.0)
    about(u, "TPS56A37, 10 A buck converter at 500 kHz. 5.10 V, so that 4.9 V is left at a board's connector after a fuse, a shunt and "
             "a metre of cable.", cols=52, dx=0.0, dy=8 * G)

    y3 = y2 + 44 * G
    heading(x - 10 * G, y3 - 10 * G, "3.3 V, 3 A, for everything on the board")
    tile(220, 10)
    ref = "U220"
    tile(260, 20)
    u, xe, yo = buck(ref, x + 24 * G, y3, "EN_3V3", "FB_3V3", "SW_3V3", "BST_3V3", "3V3", ["100n", "22u"])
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
    port(p_[0] + 10 * G, p_[1], "PG_3V3", face="right", shape="output")
    finish(u, stub=2 * G, size=1.0)
    about(u, "TPS62933P, 3 A buck converter. PG holds the hubs in reset until 3.3 V is good.", cols=48, dy=8 * G)


def buck(value, x, y, en, fb, sw, bst, out, cin):
    """A buck converter with its VIN pin at (x, y): input capacitors, enable divider, bootstrap, inductor, feedback.
    Returns (chip, the output line's x, its y)."""
    u = chip(value if value in M_parts() else the(value), x, y, pin="VIN")
    v = xy(u, "VIN")
    xe = v[0]
    for k, val in enumerate(cin):
        xc = v[0] - (8 + 5 * k) * G
        W((xe, y), (xc, y))
        down(part("C", "12V", "GND", val), xc, y)
        xe = xc
    W((xe, y), (xe - 3 * G, y))
    flagged("12V", xe - 3 * G, y)
    e = xy(u, "EN")
    n = (e[0] - 3 * G, e[1])
    W(e, n)
    t = vser(part("R", "12V", en), n[0], n[1], dy=-1)
    W(t, (n[0], y))
    J(n[0], y)
    down(part("R", en, "GND"), n[0], n[1])
    tag(e[0] - G, e[1], en, size=0.8)
    b, s, f = xy(u, "BOOT" if "BOOT" in names_of(u) else "BST"), xy(u, "SW"), xy(u, "FB")
    xb = b[0] + 3 * G
    W(b, (xb, b[1]))
    z = vser(part("C", bst, sw), xb, b[1])
    W(z, (xb, s[1]))
    tag(b[0] + G, b[1], bst, size=0.8)
    W(s, (xb, s[1]))
    J(xb, s[1])
    tag(s[0] + G, s[1], sw, size=0.8)
    o = ser(part("L", sw, out), xb, s[1], lead=3 * G)
    xf = o[0] + 3 * G
    W(o, (xf, s[1]))
    if out not in ("3V3", "5V"):
        tag(o[0] + G, s[1], out, size=0.8)
    t = vser(part("R", out, fb), xf, s[1])
    W(t, (xf, f[1]), f)
    J(xf, s[1])
    down(part("R", fb, "GND"), xf, f[1])
    J(xf, f[1])
    tag(f[0] + 2 * G, f[1], fb, size=0.8)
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
    y = chip(ref, xc, ym, rot=0)
    grounds(y, ["2", "4"])
    p, q = xy(y, "1"), xy(y, "3")
    W(a, (p[0], a[1]), p) if abs(p[0] - a[0]) > 0.01 else W(a, p)
    W(b, (q[0], b[1]), q)
    return y, p, q


def draw_upstream(c):
    title(25.4, 25.4, "Upstream: the PC's cable, the isolator, the hub tree")
    tile(100, 20)
    x, y = 63.5, 106.68
    heading(x - 10 * G, y - 26 * G, "The PC's side: joined to the bench by the isolator alone")
    j = chip(the("USB-C"), x, y, pin="A6", mirror="y")
    ps = [xy(j, k) for k in ("A4", "A9", "B4", "B9")]
    bar(ps, ps[0][0] + 2 * G)
    v = (ps[0][0] + 2 * G, ps[0][1])
    grounds(j, ["A1", "A12", "B1", "B12", "SH"])
    tag(v[0] + G, v[1], "PC_VBUS", size=0.8)
    fb = ser(part("FB", "PC_VBUS", "PC_5V"), v[0], v[1], lead=5 * G)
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
        W(p, (p[0] - 3 * G, p[1]))
        down(part("R", net, "PC_GND"), p[0] - 3 * G, p[1], text="left")
        tag(p[0] - G, p[1], net, right=False, size=0.8)
    u = chip(the("ADuM3165"), x + 62 * G, y, pin="UD_P")
    dp, dn = xy(j, "A6"), xy(j, "A7")
    up_, un = xy(u, "UD_P"), xy(u, "UD_N")
    esd = chip(the("USBLC6-2SC6"), x + 30 * G, y + 20 * G, pin="1")
    xa, xb = x + 20 * G, x + 23 * G
    W((dp[0] + 2 * G, dp[1]), (xa, dp[1]), up_)
    W((dn[0] + 2 * G, dn[1]), (xb, dn[1]), (x + 44 * G, dn[1]), (x + 44 * G, un[1]), un)
    e1, e3 = xy(esd, "1"), xy(esd, "3")
    W((xa, dp[1]), (xa, e1[1]), e1)
    J(xa, dp[1])
    W((xb, dn[1]), (xb, e3[1]), e3)
    J(xb, dn[1])
    tag(xa + G, dp[1], "PC_DP", size=0.8)
    tag(xb + 2 * G, dn[1], "PC_DM", size=0.8)
    p = xy(u, "VDD1")
    W(p, (p[0], p[1] - 7 * G))
    q = (p[0], p[1] - 7 * G)
    W(q, (q[0] - 10 * G, q[1]))
    down(part("C", "PC_VDD1", "PC_GND"), q[0] - 10 * G, q[1], text="left", drop=0)
    tag(q[0] - 2 * G, q[1], "PC_VDD1", size=0.8, right=False)
    decouple(u, ["VDD2", "VBUS2"], parts(2, "C", "3V3", "GND", "100n"), side=+1, rise=4 * G)
    grounds(u, ["2", "4", "7", "10"])
    grounds(u, ["11", "15", "16", "17", "19"])
    yx, p, q = xtal(u, "XI1", "XO1", "PC_XI", "PC_XO", reach=9)
    xtal_caps(p, q, part("C", "PC_XI", "PC_GND"), part("C", "PC_XO", "PC_GND"), "PC_XI", "PC_XO")
    about(u, "ADuM3165, a USB isolator for 480 Mbit/s, 3.75 kV for a minute. The left half runs from the PC's 5 V, the right half from "
             "the bench's 3.3 V.\n- PGOOD tells the controller and the first hub that a PC is there.\n- The crystal must start in 0.3 ms: small "
             "load capacitors, 8.2 pF.", cols=56, dx=0.0, dy=8 * G)
    # the hubs
    h0 = hub("H0", 120, x + 122 * G, y, "The first hub: probes, ports 1 to 4, ports 5 to 8, controller")
    W(xy(u, "DD_P"), xy(h0, "UP_P"))
    W(xy(u, "DD_N"), xy(h0, "UP_N"))
    p = xy(u, "DD_P")
    tag(p[0] + 4 * G, p[1], "H0_UP_DP", size=0.8)
    tag(p[0] + 4 * G, p[1] + G, "H0_UP_DM", up=False, size=0.8)
    xg = xy(u, "PGOOD")
    vd = xy(h0, "VBUS_DET")
    W(xg, (xg[0] + 6 * G, xg[1]))
    port(xg[0] + 6 * G, xg[1], "HOST_PRESENT", face="right", shape="output", size=1.0)
    xh = x + 122 * G + 86 * G
    hs = {}
    for i, (h, base, cap) in enumerate((("HS", 140, "The probes' hub"), ("HA", 160, "Ports 1 to 4"), ("HC", 180, "Ports 5 to 8"))):
        hs[h] = hub(h, base, xh, y + i * 58 * G, cap)
    for i, h in enumerate(("HS", "HA", "HC")):
        for leg, pin, k in (("P", "UP_P", 0), ("N", "UP_N", 1)):
            s, d = xy(h0, "DN%d_%s" % (i + 1, leg)), xy(hs[h], pin)
            xv = s[0] + (20 - 5 * i - 2 * k) * G
            W(s, (xv, s[1]), (xv, d[1]), d)
            tag(d[0] - 6 * G, d[1], netof(hs[h].ref, pin), up=(k == 0), size=0.8)
    for h in [h0] + list(hs.values()):
        finish(h, stub=2 * G, size=1.0)
    for h in (j, u, esd):
        finish(h, stub=2 * G, size=1.0)
    tile(198, 2)
    for i, net in enumerate(("HUBA_RST_N", "HUBC_RST_N")):
        x9, y9 = x + 20 * G, y + (60 + 8 * i) * G
        port(x9, y9, "PG_3V3", face="left", shape="input", size=1.0)
        q = ser(part("R", "PG_3V3", net), x9, y9)
        port(q[0], q[1], net, face="right", size=1.0)
    note(x + 6 * G, y + 72 * G, "Each port hub's reset: low until 3.3 V is good. The expander can pull it low, to unplug four ports at "
                                "once.", cols=56)


def xtal_caps(p, q, c1, c2, n1, n2):
    """The two load capacitors left of a crystal whose upper end is p and lower end q."""
    xa, xb = p[0] - 13 * G, p[0] - 7 * G
    W(p, (xa, p[1]))
    down(c1, xa, p[1], text="left")
    W(q, (xb, q[1]))
    down(c2, xb, q[1], text="left")
    tag(p[0] - G, p[1], n1, size=0.8, right=False)
    tag(q[0] - G, q[1], n2, size=0.8, right=False, up=False)


def hub(h, base, x, y, cap):
    """A USB2514B with its upstream D+ pin at (x, y)."""
    tile(base, 20 if base != 180 else 18)
    heading(x - 6 * G, y - 16 * G, cap)
    u = chip(the("USB2514B"), x, y, pin="UP_P")
    decouple(u, ["5", "10", "29", "36", "15", "23"], [], side=+1, rise=3 * G)
    pts = xy(u, "23")
    yb = pts[1] - 3 * G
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
            name_v(xk, p[1] + 2 * G, netof(u.ref, pin), 0.7)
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
    tag(q[0] + G, q[1], av, up=False, size=0.8)
    grounds(u, ["61", "47"])
    # USB
    for pin, leg, net, k in (("USB_DP", "_DP", "_UDP", 0), ("USB_DM", "_DM", "_UDM", 1)):
        p = xy(u, pin)
        yy = p[1] + (-2 * G if k == 0 else 2 * G)
        W(p, (p[0] - 2 * G, p[1]), (p[0] - 2 * G, yy))
        z = ser(part("R", usb + leg, tag_ + net), p[0] - 2 * G, yy, dx=-1, lead=4 * G, text="above" if k == 0 else "below")
        port(z[0], z[1], usb + leg, face="left", shape="bidirectional", size=1.0)
        tag(p[0] - 3 * G, yy, tag_ + net, up=(k == 0), right=False, size=0.8)
    # the crystal, with 1k in the drive line
    xi, xo = xy(u, "XIN"), xy(u, "XOUT")
    n1, n2 = "XI_" + tag_, "XT_" + tag_
    r = ser(part("R", "XO_" + tag_, n2), xo[0], xo[1], dx=-1, text="below")
    tag(xo[0], xo[1], "XO_" + tag_, right=False, size=0.7)
    ref = [r_ for r_, i in sch.M.parts.items() if i.type.prefix == "Y" and i.net["1"] == n1][0]
    xq, yq = xo[0] - 8 * G, (xi[1] + xo[1]) / 2
    yx = chip(ref, xq, yq, ref_at=(xq + 8.6, yq - 0.3), val_at=(xq + 8.6, yq + 0.3), fsize=1.0)
    p, q = xy(yx, "1"), xy(yx, "3")
    W(xi, (p[0], xi[1]), p) if abs(p[1] - xi[1]) > 0.01 else W(xi, p)
    W(r, (q[0], xo[1]), q) if abs(q[1] - xo[1]) > 0.01 else W(r, q)
    xtal_caps(p, q, part("C", n1, "GND"), part("C", n2, "GND"), n1, n2)
    grounds(yx, ["2", "4"])
    # BOOT
    s = xy(u, "QSPI_SS")
    z = ser(part("R", "SS_" + tag_, boot_net), s[0], s[1], dx=-1, lead=3 * G)
    tag(s[0] - G, s[1], "SS_" + tag_, right=False, size=0.8)
    # the 1.1 V converter
    lx = xy(u, "VREG_LX")
    v11 = "1V1_" + tag_
    z2 = ser(part("L", "LX_" + tag_, v11), lx[0], lx[1], dx=-1, lead=3 * G)
    tag(lx[0] - G, lx[1], "LX_" + tag_, right=False, size=0.8)
    vv = [xy(u, k) for k in ("50", "6", "23", "39")]
    bar(vv, vv[0][0] - 2 * G)
    yv = vv[0][1]
    xk = z2[0] - G
    W(z2, (xk, z2[1]), (xk, yv), (vv[0][0] - 2 * G, yv))
    tag(vv[0][0] - 6 * G, yv, v11, size=0.8)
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
    title(25.4, 25.4, "Control: the controller, the expanders that switch everything, the two analog multiplexers")
    tile(300, 40)
    x, y = 215.9, 104.14
    u, z = rp("M", x, y, "MCU", "RUN_M", "BOOT_M")
    # the BOOT and RUN buttons
    W(z, (z[0] - 3 * G, z[1]))
    tag(z[0] - G, z[1], "BOOT_M", right=False, size=0.8)
    a, b = H(part("SW", "BOOT_M", "GND"), z[0] - 3 * G - 5.08, z[1], text="above")
    W(a, (a[0] - G, a[1]))
    gnd(a[0] - G, a[1], rot=270)
    r = xy(u, "RUN")
    xr = z[0] - 3 * G
    W(r, (xr, r[1]))
    tag(r[0] - G, r[1], "RUN_M", right=False, size=0.8)
    a, b = H(part("SW", "RUN_M", "GND"), xr - 5.08, r[1], text="above")
    W(a, (a[0] - 6 * G, a[1]))
    gnd(a[0] - 6 * G, a[1], rot=270)
    # RUN's capacitor stands between RUN's line and ground, left of the button
    cr = part("C", "RUN_M", "GND")
    q1, q2 = H(cr, xr - 5.08, r[1] - 4 * G, text="above")
    W(q2, (xr, r[1] - 4 * G), (xr, r[1]))
    J(xr, r[1])
    W(q1, (a[0] - G, r[1] - 4 * G), (a[0] - G, r[1]))
    J(a[0] - G, r[1])
    # debug
    jd = chip(the("SH 1x3", P1="DBG_SWCLK"), x - 40 * G, y + 64 * G, pin="P1", mirror="y")
    ju = chip(the("SH 1x3", P1="DBG_RXJ"), x - 40 * G, y + 76 * G, pin="P1", mirror="y")
    for jj, pairs in ((jd, (("P1", "DBG_SWCLK", "SWCLK_M"), ("P3", "DBG_SWDIO", "SWDIO_M"))), (ju, (("P1", "DBG_RXJ", "DBG_RX"), ("P3", "DBG_TXJ", "DBG_TX")))):
        for k, (pin, n1, n2) in enumerate(pairs):
            p = xy(jj, pin)
            q = ser(part("R", n1, n2), p[0], p[1], lead=5 * G, text="above" if k == 0 else "below")
            tag(p[0] + 2 * G, p[1], n1, up=(k == 0), size=0.8)
            port(q[0], q[1], n2, face="right", size=1.0)
        finish(jj, stub=2 * G)
    note(x - 52 * G, y + 84 * G, "The controller's own debug sockets, the pinout Raspberry Pi's Debug Probe plugs into.", cols=50)
    # pull-ups of the two buses, and all-off
    xb, yb = x - 4 * G, y + 66 * G
    for i, net in enumerate(("I2CA_SDA", "I2CA_SCL", "I2CB_SDA", "I2CB_SCL")):
        W((xb + 14 * i * G, yb), (xb + 14 * i * G, yb + G))
        up(part("R", "3V3", net), xb + 14 * i * G, yb)
        port(xb + 14 * i * G, yb + G, net, face="down", size=1.0)
    ya = y + 82 * G
    port(xb, ya, "ALLOFF_N", face="left", size=1.0)
    W((xb, ya), (xb + 14 * G, ya))
    up(part("R", "3V3", "ALLOFF_N"), xb + 4 * G, ya)
    down(part("C", "ALLOFF_N", "GND"), xb + 9 * G, ya)
    a, b = H(part("SW", "ALLOFF_N", "GND"), xb + 14 * G + 5.08, ya)
    W(b, (b[0] + G, b[1]))
    gnd(b[0] + G, b[1], rot=90)
    note(xb, ya + 8 * G, "ALL OFF resets every expander, so every enable falls to its resistor. The button, the controller, and the input's and the 5 V "
                         "rail's monitors all pull this one line.", cols=56)
    # the LEDs' data at 5 V levels
    b5 = chip(the("SN74AHCT1G125"), xb + 40 * G, ya, pin="A")
    p = xy(b5, "A")
    W(p, (p[0] - 3 * G, p[1]))
    port(p[0] - 3 * G, p[1], "LED_DATA", face="left", shape="input", size=1.0)
    decouple(b5, ["VCC"], [part("C", "5V", "GND")], side=+1)
    grounds(b5, ["1", "3"])
    p = xy(b5, "Y")
    q = ser(part("R", "LED_5V", "LED_0"), p[0], p[1], lead=5 * G)
    tag(p[0] + G, p[1], "LED_5V", size=0.8)
    port(q[0], q[1], "LED_0", face="right", shape="output", size=1.0)
    led("STATUS", q[0] + 14 * G, ya)
    finish(b5)
    finish(u, stub=2 * G, size=1.0)
    about(u, "RP2354A, an RP2350 with its flash inside: it runs every sequence and protects nothing. The protections are the fuses' and the "
             "monitors', so a crash of this chip leaves them working.", cols=56, dx=60.0, dy=6 * G)
    # the expanders
    tile(500, 30)
    for i, (nm, (bus, addr, kind, lines)) in enumerate(pins.EXPANDER.items()):
        r_, col = divmod(i, 3)
        xx, yy = x + 86 * G + col * 62 * G, y + r_ * 46 * G
        t = chip(the(kind, P00=lines[0]), xx, yy, pin="SCL")
        heading(xx - 2 * G, yy - 12 * G, "%s: bus %s, 0x%02X" % (nm, bus, addr))
        decouple(t, ["VCCI", "VCCP"] if kind == "TCA6416A" else ["VCC"], [part("C", "3V3", "GND", "100n")], side=+1)
        grounds(t, ["9", "25"] if kind == "TCA6416A" else ["12"])
        finish(t, stub=2 * G, size=1.0)
        if i == 0:
            about(t, "TCA6416A, 16 lines over I2C. After reset every line is an input, so each enable, unlock and data line falls to its own "
                     "resistor.", cols=48, dy=4 * G)
    for i, (z_, chans) in enumerate((("MUX1_OUT", pins.MUX1), ("MUX2_OUT", pins.MUX2))):
        xx, yy = x + 86 * G + i * 62 * G, y + 94 * G
        t = chip(the("74HC4067", Z=z_), xx, yy, pin="Y0")
        heading(xx - 2 * G, yy - 12 * G, "Multiplexer %d" % (i + 1))
        decouple(t, ["VCC"], [part("C", "3V3", "GND", "100n")], side=+1)
        grounds(t, ["15", "12"])
        p = xy(t, "Z")
        W(p, (p[0] + 7 * G, p[1]))
        down(part("C", z_, "GND"), p[0] + 2 * G, p[1])
        port(p[0] + 7 * G, p[1], z_, face="right", shape="output", size=1.0)
        finish(t, stub=2 * G, size=1.0)
    # what the spare channels read
    xx, yy = x + 208 * G, y + 58 * G
    for i, net in enumerate(("TEMP_5V", "TEMP_SUP", "TEMP_IN", "TEMP_AIR", "LVL_5V", "LVL_3V3")):
        xi, yi = xx + (i % 2) * 28 * G, yy + (i // 2) * 20 * G
        rail = "5V" if net == "LVL_5V" else "3V3"
        W((xi, yi), (xi + 10 * G, yi))
        up(part("R", rail, net), xi, yi)
        low = part("TH", net, "GND") if net.startswith("TEMP") else part("R", net, "GND")
        down(low, xi, yi)
        down(part("C", net, "GND"), xi + 7 * G, yi)
        port(xi + 10 * G, yi, net, face="right", shape="output", size=1.0)
        J(xi, yi)
    note(xx, yy - 16 * G, "Four thermistors (by the 5 V converter, among the supplies, by the input, in the open) and the two rails, halved.", cols=50)


# ---- the two debug probes --------------------------------------------------------------------------------------------------------------
def probe_cell(n, x, y):
    tile(300 + 50 * n, 50)
    p_ = "PRB%d_" % n
    heading(x - 60 * G, y - 16 * G, "Debug probe %d" % n)
    u, z = rp("P%d" % n, x, y, "PRB%d" % n, p_ + "RUN", p_ + "BOOT")
    tag(z[0], z[1], p_ + "BOOT", right=False, size=0.8)
    b = chip(the("BAT54C", A1=p_ + "BOOT"), z[0] - 6 * G, z[1], pin="A1", mirror="y", ref_at=(z[0] - 11 * G, z[1] + 3.4 * G), val_at=(z[0] - 11 * G, z[1] + 4.0 * G), fsize=1.0)
    b1, b2, k = xy(b, "A1"), xy(b, "A2"), xy(b, "K")
    W(z, b1)
    W((b1[0] + G, b1[1]), (b1[0] + G, b2[1]), b2)
    J(b1[0] + G, b1[1])
    W(k, (k[0] - 4 * G, k[1]))
    up(part("R", "3V3", "PRB_BOOT_N"), k[0] - 2 * G, k[1])
    J(k[0] - 2 * G, k[1])
    port(k[0] - 4 * G, k[1], "PRB_BOOT_N", face="left", shape="input", size=1.0)
    r = xy(u, "RUN")
    W(r, (r[0] - 13 * G, r[1]))
    up(part("R", "3V3", p_ + "RUN"), r[0] - 11 * G, r[1])
    J(r[0] - 11 * G, r[1])
    port(r[0] - 13 * G, r[1], p_ + "RUN", face="left", shape="input", size=1.0)
    # out to the target's side: a column of buffers and resistors, the clamps, the two sockets
    xs = xy(u, "GPIO4")[0]
    xx = xs + 34 * G
    ju = chip(the("SH 1x3", P1=p_ + "J_TX"), xx + 40 * G, y + 0 * G, pin="P1")
    jd = chip(the("SH 1x3", P1=p_ + "J_SWCLK"), xx + 40 * G, y + 26 * G, pin="P1")
    esd = chip(the("SRV05-4", IO1=p_ + "J_SWCLK"), xx + 40 * G, y + 48 * G, pin="IO1")
    for s, jj, pin, k in (("TX", ju, "P1", 0), ("SWCLK", jd, "P1", 0)):
        q = xy(jj, pin)
        net = p_ + "J_" + s
        W(q, (q[0] - 4 * G, q[1]))
        tag(q[0] - 3 * G, q[1], net, size=0.8, right=False)
        r = ser(part("R", p_ + s, net), q[0] - 4 * G, q[1], dx=-1, lead=0)
        port(r[0], r[1], p_ + s, face="left", shape="input", size=1.0)
    for s, y9, jj, src in (("RX", y + 6 * G, ju, p_ + "RX"), ("SWDIO", y + 32 * G, jd, p_ + "SWDI")):
        net = p_ + "J_" + s
        q = xy(jj, "P3")
        lv = chip(the("SN74LV1T34", A=net), xx + 14 * G, q[1] + 6 * G, pin="A", mirror="y")
        a = xy(lv, "A")
        xk = q[0] - 8 * G
        W(q, (xk, q[1]), (xk, a[1]), a)
        if s == "SWDIO":
            r = ser(part("R", p_ + s, net), xk, q[1], dx=-1, lead=4 * G)
            J(xk, q[1])
            port(r[0], r[1], p_ + s, face="left", shape="bidirectional", size=1.0)
        W((xk, a[1]), (xk + 4 * G, a[1]))
        J(xk, a[1])
        t = part("R", "3V3", net)
        z0 = ser(t, xk + 4 * G, a[1], lead=0)
        W(z0, (z0[0] + G, z0[1]))
        flag("3V3", z0[0] + G, z0[1], rot=90)
        tag(q[0] - 4 * G, q[1], net, up=False, size=0.8, right=False)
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
    title(25.4, 25.4, "Two debug probes: SWD and a UART each, as Raspberry Pi's Debug Probe")
    for n in (1, 2):
        u, ju, jd = probe_cell(n, 203.2, 104.14 + (n - 1) * 233.68)
        if n == 1:
            about(u, "RP2354A running Raspberry Pi's own debugprobe firmware, in its Debug Probe pinning: SWCLK 12, SWDIO 14 with its input on 13, "
                     "UART 4 and 5.\n- The controller holds BOOT and RUN, so a probe is loaded over USB with nobody present.\n- The two buffers read "
                     "a 1.8 V target; what the probe drives is 3.3 V through 100 ohm, too much for one.\n- The clamps' supply pin is open: a live board must not feed a unit that is off.", cols=60, dx=60.0, dy=6 * G)


# ---- voltage inputs, contacts, Qwiic ----------------------------------------------------------------------------------------------------
def draw_inputs(c):
    title(25.4, 25.4, "16 voltage inputs, 8 contact closures, 2 Qwiic sockets")
    tile(600, 20)
    x, y = 109.22, 88.9
    xf, yf = x + 116 * G, y - 14 * G
    for a in (0, 1):
        ad = chip(the("ADS131M08", REFIN="REF%d" % (a + 1)), x + 100 * G, y + a * 56 * G, pin="AIN0P")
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
        tag(p[0] + 2 * G, p[1], "ADC_SDO%d" % (a + 1), up=False, size=0.8)
        port(r[0], r[1], "ADC_MISO", face="right", shape="output", size=1.0)
        if a == 1:
            p = xy(ad, "DRDY")
            W(p, (p[0] + 3 * G, p[1]))
            r = ser(part("R", "ADC_DRDY2_N", "3V3"), p[0] + 3 * G, p[1], lead=5 * G)
            W(r, (r[0] + G, r[1]))
            flag("3V3", r[0] + G, r[1], rot=90)
            tag(p[0] + G, p[1], "ADC_DRDY2_N", up=False, size=0.8)
        finish(ad, stub=2 * G, size=1.0)
        if a == 0:
            about(ad, "ADS131M08: eight 24-bit converters that sample together. 1M over 37.4k brings plus or minus 35 V into its range.\n- Both "
                      "run from the controller's 8.192 MHz; SYNC starts them together.", cols=52, dx=20.0, dy=10 * G)
    p = (x + 160 * G, y - 6 * G)
    fbx = part("FB", "3V3", "3V3_ADC")
    flagged("3V3", *p)
    q = ser(fbx, p[0], p[1])
    flagged("3V3_ADC", *q)
    p = (x + 160 * G, y + 4 * G)
    port(p[0], p[1], "ADC_MCLK", face="left", shape="input", size=1.0)
    q = ser(part("R", "ADC_MCLK", "ADC_CK"), *p)
    port(q[0], q[1], "ADC_CK", face="right", shape="output", size=1.0)
    for a in (0, 1):
        h = chip(the("2x8", P1="VIN%d" % (8 * a + 1)), x + 176 * G, y + (20 + a * 30) * G)
        heading(x + 166 * G, y + (6 + a * 30) * G, "Voltage inputs %d to %d" % (8 * a + 1, 8 * a + 8))
        finish(h, stub=2 * G, size=1.0)
    tile(620, 80)
    for i in range(1, 17):
        r_, col = divmod(i - 1, 3)
        xx, yy = x + col * 30 * G, y + r_ * 14 * G
        port(xx, yy, "VIN%d" % i, face="left", shape="input", size=1.0)
        q = ser(part("R", "VIN%d" % i, "AIN%d" % i), xx, yy)
        W(q, (q[0] + 11 * G, yy))
        down(part("R", "AIN%d" % i, "GND"), q[0] + G, yy)
        down(part("C", "AIN%d" % i, "GND"), q[0] + 7 * G, yy)
        port(q[0] + 11 * G, yy, "AIN%d" % i, face="right", shape="output", size=1.0)
    note(x - 6 * G, y - 14 * G, "Each voltage input: plus or minus 35 V, 1 Mohm to ground. A pin shorted to 50 V passes 50 uA. 1 nF settles in 40 us.", cols=60)
    # contacts
    tile(700, 20)
    yc = y + 124 * G
    heading(x - 10 * G, yc - 8 * G, "Eight contact closures")
    for i in range(1, 9):
        r_, col = divmod(i - 1, 3)
        xx, yy = x + col * 42 * G, yc + r_ * 10 * G
        port(xx, yy, "CONT%d" % i, face="left", shape="input", size=1.0)
        q = ser(part("R", "CONT%d" % i, "CONT%d_A" % i), xx, yy)
        o = chip(the("GAQY212GS", A="CONT%d_A" % i), q[0] + 3 * G, yy, pin="A")
        W(q, xy(o, "A"))
        tag(q[0] + G, yy, "CONT%d_A" % i, size=0.7)
        finish(o, stub=2 * G, size=1.0)
        if i == 1:
            first = o
    h = chip(the("2x8", P1="K1A"), x + 146 * G, yc + 10 * G)
    finish(h, stub=2 * G, size=1.0)
    note(x + 76 * G, yc + 22 * G, "GAQY212GS, a photo-relay: 60 V, 0.8 A, either way round, open with no firmware. It presses a board's button or closes its "
                                  "jumper, at that board's own voltage.", cols=56)
    # Qwiic
    tile(720, 20)
    yq = yc + 44 * G
    heading(x - 10 * G, yq - 10 * G, "Two Qwiic sockets, each its own bus")
    for i in (1, 2):
        q_ = "QW%d_" % i
        xx = x + (i - 1) * 96 * G
        s = chip(the("TPS2553", EN="EN_QW%d" % i), xx + 14 * G, yq, pin="IN")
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
        tag(xo + G, o[1], q_ + "3V3", size=0.8)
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
            tag(xr + 2 * G, yl, q_ + l, size=0.8)
            m = ser(part("R", q_ + l, q_ + l + "_M"), xr, yl, dx=-1, lead=(1 + 6 * k) * G)
            port(m[0], m[1], q_ + l + "_M", face="left", shape="bidirectional", size=1.0)
        finish(s, stub=2 * G, size=1.0)
        finish(j, stub=2 * G, size=1.0)
        if i == 1:
            about(s, "TPS2553: 3.3 V on pin 2 when asked, limited near 330 mA, and it blocks a board that powers the pin itself.\n- The 4.7k pull-ups "
                     "go to pin 2, so the bus follows whichever board feeds it.", cols=50, dy=12 * G)
    d = chip(the("SRV05-4", IO1="QW1_SDA"), x + 200 * G, yq + 4 * G, pin="IO1")
    finish(d, stub=2 * G, size=1.0)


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
