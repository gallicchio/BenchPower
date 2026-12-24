#!/usr/bin/env python3
"""i2c.py - the two I2C buses as laid, with every chip on them, and a supply's own wires behind its transistors.
Fast mode: 300 ns at most from 0.3 to 0.7 of the supply; 0.4 V at most at 3 mA; the TPS55288 takes 1.2 V for high and 0.4 V for low.
    python3 sim/spice/i2c.py"""
import sys

import numpy as np

import deck as DK

# a pin's capacitance, usual and most: INA226 3 pF typical and no maximum (5 is an estimate); the expanders' SDA from their tables; the TPS55288 and the RP2350 give none: 5, and the
# bus standard's most, 10
PIN = {"INA226": (3e-12, 5e-12), "TCA6416A": (7e-12, 10e-12), "TCA9539": (7e-12, 10e-12)}


def pf(d, u, most):
    v = d.comps[u]["value"]
    return next((c for k, c in PIN.items() if v.startswith(k)), (5e-12, 10e-12))[most]


SINK = {"usual": 50, "weakest": 133}                    # 0.4 V at 3 mA, the least that the data sheets promise


def run(bus, line, who, cpin, ron, leak, ohm=None, supplies=True, tol=1.0):
    """One line, pulled low by `who`: (rise time ns, highest low V at any chip, V at 1.3 us of high, how far it swings under ground)"""
    net = "I2C%s_%s" % (bus, line)
    d = DK.Deck("i2c")
    d.copper(net, longest=12)
    r = d.ref_of(net, "R")[0][0]
    d.comps[r]["value"] = ohm or d.comps[r]["value"]
    d.tol[r] = tol
    d.part(r)
    n, laid = 0, [net]
    d.model(".model Q7002 NMOS(Level=1 Vto=1.6 Kp=0.25 Lambda=0.01 Rd=0.7 Rs=0.3 Cbd=15p Is=1e-14)")     # its gate's capacitances by hand below: level 1 would make them of the oxide's default
    for q, p in d.ref_of(net, "Q"):
        own = d.comps[q]["pins"]["2"]
        d.copper(own, longest=12)
        laid.append(own)
        d.add("M%s %s g%s %s %s Q7002 W=1u L=1u" % (q, d.pin(q, 3), q, d.pin(q, 2), d.pin(q, 2)), "Vg%s g%s 0 %g" % (q, q, 5.2 if supplies else 0),
             "Cgs%s g%s %s 30p" % (q, q, d.pin(q, 2)), "Cgd%s g%s %s 6p" % (q, q, d.pin(q, 3)))
        for u, p2 in d.ref_of(own, "U"):
            d.add("C_%s_%s %s 0 %g" % (u, p2, d.pin(u, p2), pf(d, u, cpin)), "Rk_%s %s 0 1e8" % (u, d.pin(u, p2)))
    for u, p in d.ref_of(net, "U"):
        d.add("C_%s_%s %s 0 %g" % (u, p, d.pin(u, p), pf(d, u, cpin)), "I_%s_%s %s 0 %g" % (u, p, d.pin(u, p), leak))
        n += 1
    d.add("Vr 3V3 0 3.3")
    pull = [x for m in laid for x in d.nets[m] if x[0] == who]
    at = d.pin(*pull[0])
    d.model(".model SWD SW(Vt=0.5 Vh=0.1 Ron=%g Roff=1e9)" % ron)
    d.add("Sd %s 0 g 0 SWD" % at, "Vg g 0 PULSE(1 0 0.1u 20n 20n 1.2u 2.5u)")
    far = [d.pin(u, p).lower() for m in laid for u, p in d.ref_of(m, "U") if m == net or supplies]
    o = d.tran(1e-9, 2.6e-6, most=5e-9, want=far, options="method=gear reltol=3e-3 trtol=7")
    t = o["time"]
    rise = max(DK.crossing(t, o[f], .7 * 3.3) - DK.crossing(t, o[f], .3 * 3.3) for f in far)
    k = t < 1.3e-6
    return rise * 1e9, max(o[f][0] for f in far), min(max(o[f][k]) for f in far), min(min(o[f][t > 1.3e-6]) for f in far), n


def main(buses="AB", lines=("SDA", "SCL"), ohm=None):
    bad = 0
    print("The buses as laid (limits: rise 300 ns; low 0.4 V; high 2.31 V by the end of 1.2 us; undershoot -0.3 V):")
    for bus in buses:
        for line in lines:
            net = "I2C%s_%s" % (bus, line)
            cu = DK.copper().nets[net]
            print("  %s: %.0f mm of copper, %d vias, %.0f pF of it" % (net, sum(t["length"] for t in cu["tracks"]), len(cu["vias"]), DK.Deck("").lumped(net) * 1e12))
            d = DK.Deck("")
            far = sorted({u for u, _ in d.ref_of(net, "U")})
            conv = sorted({u for q, _ in d.ref_of(net, "Q") for u, _ in d.ref_of(d.comps[q]["pins"]["2"], "U")})
            for what, c, ron, leak, tol in (("usual", 0, SINK["usual"], 0, 1), ("worst", 1, SINK["weakest"], 1e-6, 1.01)):
                rows = {w: run(bus, line, w, c, ron, leak, ohm=ohm, tol=tol) for w in (["U300"] if line == "SCL" else ["U300", far[1], far[-1]] + conv)}
                a = np.array(list(rows.values()))
                ok = a[:, 0].max() < 300 and a[:, 1].max() < 0.4 and a[:, 2].min() > 2.31 and a[:, 3].min() > -0.3
                bad += not ok
                print("    %s parts: rise %3.0f ns, low %.2f V (pulled by %s), high %.2f V, undershoot %.2f V%s" % (
                    what, a[:, 0].max(), a[:, 1].max(), list(rows)[int(a[:, 1].argmax())], a[:, 2].min(), a[:, 3].min(), "" if ok else "   <- OUTSIDE"))
    return bad


if __name__ == "__main__":
    sys.exit(int(main() > 0))
