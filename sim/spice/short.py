#!/usr/bin/env python3
"""short.py - a dead short across an outlet: what the electronic fuse, its input, its output and the diode see.
TPS259474L: opens 0.5 us after the current passes twice the limit or 22.2 A (tSC, tFT, typical). Absolute: IN 28 V; OUT -0.3 V, -0.8 V for less than 1 us.
The outlet's own capacitor rings with the short's inductance: that current, and not the fuse's, is what the diode has to carry below ground.
    python3 sim/spice/short.py"""
import os
import sys

import numpy as np

import deck as DK
from loops import cap22

sys.path.append(os.path.join(DK.ROOT, "gen"))
import design                                                           # noqa: E402

LIMIT = {k: 3334 / design.V["R_ILM_" + k] for k in ("12V", "USBA", "USBC", "SUP")}     # the fuses' limits as fitted: gen/design.py

# MDD's typical forward curves at 25 C. SS34: 0.42 V at 1 A, 0.53 at 3, 0.78 at 10, 1.04 at 20. SS54: 0.34, 0.46, 0.70 and 1.0: no better where it counts. Above 20 A the same slope
DIODES = {"SS34": ".model DS D(Is=6.6e-5 N=1.84 Rs=0.022 Cjo=350p)", "SS54": ".model DS D(Is=3.2e-3 N=2.1 Rs=0.027 Cjo=500p)"}
# the short: ohm, henry. A pair of 0.5 mm2 wires: 0.7 uH and 70 mohm a metre (estimates); the contacts 10 mohm
SHORTS = {"at the jack": (5e-3, 10e-9), "0.1 m of wire": (17e-3, 80e-9), "0.5 m": (45e-3, .36e-6), "1 m": (80e-3, .71e-6), "2 m": (150e-3, 1.4e-6)}
OUTLETS = {  # bus volts, amperes of the limit, shunt, output capacitor 22 uF of its own (derated), bus capacitance behind the planes, plus more output capacitance
    "12 V outlet": (12.0, LIMIT["12V"], .020, cap22(12), 400e-6), "USB-A port": (5.1, LIMIT["USBA"], .020, cap22(5), 60e-6), "USB-C port": (5.1, LIMIT["USBC"], .010, cap22(5), 60e-6),
    "USB-C at 20 V": (20.0, LIMIT["SUP"], .010, cap22(20), 8 * cap22(20) + 20e-6)}
HELD = {"USB-C at 20 V": cap22(20)}  # 22 uF beside the fuse's input, at the end of that feed (gen/blocks.py, usb_port): without it IN goes to 32 to 46 V
FEED = {"USB-C at 20 V": 15e-9}     # USB5's supply is 165 mm of B.Cu away, 4 mm wide and 0.21 mm from its plane: 0.058 nH/mm; and 5 nH for the shunt, the vias and the fuse's end


ISAT, TFALL = 120.0, 0.15e-6        # what the fuse's transistor carries at the most, and how long it takes to open at the end of the 0.5 us: estimates, TI gives neither


def run(outlet, short, diode="SS34", rc=0.0, cin=1e-6, cout=None, held=True):
    """-> dict: fuse A at the opening, OUT min V, ns under -0.8, IN max V, diode's peak A and its A2s, output capacitor's peak A"""
    v, lim, rs, co, cb = OUTLETS[outlet]
    r, L = SHORTS[short]
    co = co if cout is None else cout

    def deck(toff, stop):
        d = DK.Deck("short")
        d.model(DIODES[diode])
        d.model(".model SW2 SW(Vt=0.5 Vh=0.2 Ron=1m Roff=1e7)")
        d.add("Vb b0 0 %g" % v, "Rb b0 b1 0.01", "Lb b1 b 20n", "Cb b bc %g IC=%g" % (cb, v), "Rbc bc 0 1m",       # the bus's capacitors
              "Lp b in %g" % FEED.get(outlet, 1.5e-9), "Rp in inx 1m", *(("Ch in ch1 %g IC=%g" % (HELD[outlet], v), "Rch ch1 ch2 3m", "Lch ch2 0 1.2n") if held and outlet in HELD else ()), "Cin inx cx %g IC=%g" % (cin * (.7 if v < 15 else .45), v), "Rcin cx cy 5m", "Lcin cy 0 0.6n",
              "Vf inx sw 0", "Bf sw out I=V(sat)*tanh(V(sw,out)/(0.0283*V(sat)))", "Vg sat 0 PWL(0 %g %g %g %g 1m)" % (ISAT, max(toff - TFALL, 1e-9), ISAT, max(toff, 2e-9)),
              # a source that is pulled under the gate, at ground when off, turns its transistor on again: 1.5 V of threshold and 20 mohm (estimates)
              "Bg inx out I=V(sat) < %g ? max(0, -1.5-V(out))/0.02 : 0" % (ISAT * .99),
              "Rsh out o1 %g" % rs, "Lsh o1 o 1.5n", "Lco o cp 0.8n", "Rco cp cq %g" % (3e-3 + rc), "Co cq 0 %g IC=%g" % (co, v), "Rbl o 0 4.7k",
              "Ld o dk 2n", "Vd 0 da 0", "D1 da dk DS", "Lj o j 1.5n", "Lsht j k %g" % L, "Vs k k1 0", "Ssh k1 s1 gs 0 SW2", "Rsht s1 0 %g" % r, "Vgs gs 0 PWL(0 0 1u 0 1.02u 1)")
        # the currents of voltage sources are recorded; the capacitors begin charged
        return d.tran(2e-9, stop, most=min(2e-9, 2e-9 + L / 40), options="method=gear reltol=2e-3", uic=False,
                      want=["in", "inx", "out", "o", "vf#branch", "vd#branch", "vs#branch"])

    stop = 60e-6 if L > 2e-7 else 25e-6
    o = deck(1, min(stop, 12e-6))
    t, i = o["time"], o["vf.i"]
    th = min(2 * lim, 22.2)
    if not (i > th).any():
        return None
    t0 = t[np.argmax(i > th)] + 0.5e-6
    o = deck(t0, stop)
    t, out, i, idd = o["time"], o["out"], o["vf.i"], o["vd.i"]
    dt = np.diff(t)
    return {"A": i.max(), "out": out.min(), "ns": 1e9 * dt[out[1:] < -.8].sum(), "in": o["inx"].max(), "lo": o["inx"].min(), "Ad": idd.max(), "A2s": (idd[1:] ** 2 * dt).sum(), "Ash": o["vs.i"].max()}


def supply(v, short, diode="SS34"):
    """The converter's capacitors into a short at its jack; the converter itself stops within a cycle or two and is left out: (A, V at the jack, V at VOUT, V across the shunt)"""
    r, L = SHORTS[short]
    d = DK.Deck("supply")
    d.model(DIODES[diode]), d.model(".model SW2 SW(Vt=0.5 Vh=0.2 Ron=1m Roff=1e7)")
    c = cap22(v * .6)                                                   # the mean over the discharge
    d.add("Vs v0 0 %g" % v, "Rs v0 vo 100", "Cvo vo c1 %g" % (7 * c), "Rvo c1 c2 1m", "Lvo c2 0 0.3n", "Rsh vo o1 0.01", "Lsh o1 o 1.5n", "Ce o e1 100u", "Re e1 0 0.35",
          "Co o e2 %g" % c, "Rco e2 e3 3m", "Lco e3 0 0.8n", "Ld o dk 2n", "Vd 0 da 0", "D1 da dk DS", "Lsht o k %g" % (L + 1.5e-9), "Vk k k1 0", "Ssh k1 s1 gs 0 SW2", "Rsht s1 0 %g" % r,
          "Vgs gs 0 PWL(0 0 1u 0 1.02u 1)")
    o = d.tran(4e-9, 80e-6, most=2e-9 + L / 40, options="method=gear reltol=2e-3")
    return o["vk.i"].max(), o["o"].min(), o["vo"].min(), np.abs(o["vo"] - o["o"]).max(), o["vd.i"].max()


def main():
    bad = 0
    for v in (5, 12, 20):
        for s in ("at the jack", "0.1 m of wire", "0.5 m", "2 m"):
            a, lo, vo, sh, dd = supply(v, s)
            # metal straight across the terminals at 20 V: 7 V for a fraction of a microsecond where TI allows 6, on TI's own board too. README.md
            ok = sh < (7.5 if s == "at the jack" else 6) and vo > -3 and dd < 250
            bad += not ok
            print("supply at %2d V, short %-12s %3.0f A in the short; jack down to %5.2f V, the converter's VOUT to %5.2f (-0.3 by its sheet); %.1f V across the shunt (6); diode %3.0f A%s" % (
                v, s, a, lo, vo, sh, dd, "" if ok else "  <-"))
    for diode in DIODES if "all" in sys.argv else ("SS34",):
        for outlet in OUTLETS:
            for s in SHORTS:
                x = run(outlet, s, diode)
                # OUT: no diode of this size keeps it over -0.8 V, TI's own circuit (its data sheet, 8.3.1) neither; what is asked is that it gets no worse than as built
                deep, long = (-5, 9000) if "20 V" in outlet else (-3, 7000)
                ok = x["out"] > deep and x["ns"] < long and x["in"] < 28 and x["A2s"] < 80 ** 2 * 8.3e-3 / 2
                bad += not ok
                print("%-8s %-11s short %-14s fuse carries %3.0f A; IN %4.1f to %4.1f V; OUT down to %5.2f V, %5.0f ns under -0.8; diode %3.0f A, %.4f A2s; %3.0f A in the short%s" % (
                    diode, outlet, s, x["A"], x["lo"], x["in"], x["out"], x["ns"], x["Ad"], x["A2s"], x["Ash"], "" if ok else "  <-"))
    return bad


if __name__ == "__main__":
    sys.exit(int(main() > 0))
