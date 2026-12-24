#!/usr/bin/env python3
"""input.py - the 12 V input: plugged in live, the slow switch-on into the bus, the cut-off at full current, a short on the bus.
LM74800 (SNOSD95): HGATE 55 uA (39 to 75), pulled down by 180 mA at the least when it cuts off; BSC014N04LS: 40 V, 1.4 mohm, threshold 1.2 to 2 V; SMBJ24CA: 26.7 to 29.5 V at 1 mA,
38.9 V at 15.4 A; the zener 12 V. The cable is 1 m of 2 x 2.5 mm2: 0.7 uH, 15 mohm; the supply holds 12 V behind 2 mF and 10 mohm (estimates).
    python3 sim/spice/input.py"""
import sys

import numpy as np

import deck as DK

CER, ELE = 19 * 22e-6 * .45, 4 * 220e-6                                 # on the bus at 12 V (docs/DESIGN_NUMBERS.md)


def base(cable=0.7e-6, vbr=28.0):
    d = DK.Deck("input")
    d.model(".model NM NMOS(Level=1 Vto=1.6 Kp=250 Rd=0.5m Rs=0.4m Cbd=1.5n Is=1e-10 N=1.1)")
    d.model(".model DT D(Is=1e-12 N=1 Rs=0.61 BV=%g IBV=1m Cjo=1n)" % vbr), d.model(".model DZ D(Is=1e-13 N=1 Rs=5 BV=12 IBV=5m Cjo=200p)")
    d.add("Vsup s0 0 12", "Rsup s0 s1 0.01", "Csup s1 0 2m IC=12", "Lc s2 c1 %g" % cable, "Rlc s2 c1 200", "Rc c1 in0 0.015", "Rf in0 in 2.5m",
          "C202 in c2 95n", "R202 c2 0 20m", "D200a in tv DT", "D200b 0 tv DT", "Rtv tv 0 1e9", "Rq in 0 1e5",
          # Q200, the reverse-current one: its body diode, and the channel once DGATE is up (shown as always up; at the plug the diode alone, 0.5 V, is the kinder case)
          "Rq200 in mid 1.5m", "C200 mid cm 60n", "R200 cm 0 20m",
          "M201 mid g sw sw NM W=1u L=1u", "Cgs g sw 9n", "Cgd g mid 200p", "D202 sw g DZ", "R204 g gs 100", "C203 gs 0 0.9u",
          "R205 sw bus 1m", "Lbus bus b1 5n", "Ccer b1 0 %g" % CER, "Rcer b1 b2 30m", "Cele b2 0 %g" % ELE)
    return d


def plug():
    """Contact made at 10 us with an empty board: the peak at the input, the gate's jump, the current into the bus before the controller wakes"""
    d = base()
    d.model(".model SP SW(Vt=0.5 Vh=0.2 Ron=2m Roff=1e8)")
    d.add("Sp s1 s2 p 0 SP", "Vp p 0 PULSE(0 1 10u 5n 5n 1 2)", "Rg g sw 1e7", "Rl bus 0 1e4")
    o = d.tran(2e-8, 80e-6, most=2e-8)
    return o["in"].max(), (o["g"] - o["sw"]).max(), np.abs(o["bus"]).max()


def start(i_gate, load=None, vto=1.6):
    """The gate charges: the bus's inrush, the transistor's energy and its hottest moment against its safe area"""
    d = base()
    d.l = [x.replace("Vto=1.6", "Vto=%g" % vto) for x in d.l]
    d.add("Rp s1 s2 1m", "Ig 0 g PWL(0 0 1m 0 1.01m %g)" % i_gate, "Dc g vcp DC", "Vcp vcp mid 11", "Rl bus 0 %g" % (load or 1e4), "Sh g sw h 0 SH", "Vh h 0 PWL(0 1 1m 1 1.01m 0)")
    d.model(".model SH SW(Vt=0.5 Vh=0.2 Ron=10 Roff=1e9)")
    d.model(".model DC D(Is=1e-14 Rs=1)")
    o = d.tran(2e-4, 0.45, most=2e-4)
    t, v, i = o["time"], o["mid"] - o["sw"], (o["sw"] - o["bus"]) / 1e-3
    p = v * i
    up = t[np.argmax(o["bus"] > 11.4)] - 1e-3
    return i.max(), p.max(), np.trapezoid(p, t), up


def cut(amps, to=0.0, cable=0.7e-6, vbr=29.5):
    """The switch opens at full current; the bus stands at 12 V, or is shorted: peak at the input and across the switch"""
    d = base(cable, vbr)
    d.add("Rp s1 s2 1m", "Vz off 0 PWL(0 0 200u 0 200.1u 1)", "Bg vg 0 V=V(off)>0.5 ? V(sw) : V(mid)+11", "Rgd vg g 5", "Il bus 0 %g" % amps)
    if to:
        d.model(".model SS SW(Vt=0.5 Vh=0.2 Ron=%g Roff=1e8)" % to)
        d.add("Ss bus 0 q 0 SS", "Vq q 0 PWL(0 0 198u 0 198.1u 1)")
    o = d.tran(2e-8, 260e-6, most=5e-8)
    t = o["time"]
    e = np.trapezoid(np.maximum(o["in"] - 20, 0) > 0, t)
    return o["in"].max(), (o["mid"] - o["sw"]).max(), e * 1e6, ((o["sw"] - o["bus"]) / 1e-3).max()


def main(vbr=29.5, gate=1.0):
    bad = 0
    vin, vgs, bus = plug()
    ok = vin < 40 and vgs < 1.0 and bus < .5
    print("plugged in live: %.1f V at the input (65 the controller, 40 the transistors), gate up to %.2f V (1.2 opens it), bus at %.2f V%s" % (vin, vgs, bus, "" if ok else "  <-"))
    bad += not ok
    for what, ig, vto in (("usual", 55e-6, 1.6), ("quickest", 75e-6, 1.2)):
        i, p, e, up = start(ig * gate, vto=vto)
        ok = i < 1 and p < 5                                              # at 12 V it stands 5 W for ever: BSC014N04LS's safe area, 10 ms line 1 A at 20 V
        bad += not ok
        print("switched on, %s: %.2f A into the bus, up after %.0f ms, %.1f W at the most and %.2f J in the transistor%s" % (what, i, up * 1e3, p, e, "" if ok else "  <-"))
    for a in (5, 20):
        for c in (.7e-6, 2e-6):
            v, ds, us, _ = cut(a, cable=c, vbr=vbr)
            ok = ds < 40 and v < 60
            bad += not ok
            print("cut off at %2d A, %.1f uH of cable: %.1f V at the input for %.1f us, %.1f V across the switch (40)%s" % (a, c * 1e6, v, us, ds, "" if ok else "  <-"))
    return bad


if __name__ == "__main__":
    sys.exit(int(main() > 0))
