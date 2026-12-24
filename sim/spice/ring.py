#!/usr/bin/env python3
"""ring.py - how far the converters' switching nodes overshoot, with the loops that sim/field/hot.py found in the laid copper.
    python3 sim/spice/ring.py

The copper is a matrix of coupled inductors between the chip's supply pad, its ground pad and the capacitors; the capacitors' bodies are in it, as plates 0.2 mm
above the board. What is inside the parts is estimated: 0.1 nH more in a 100 nF 0402, 0.2 in a 22 uF 1206, 0.3 nH in a chip without bond wires (TPS55288, TPS56A37:
HotRod) and in the pair of AON7544, 0.6 in the SOT-583.

Three models of the transistors:
"supply out"  the TPS55288's own pair, of which the sheet says only the resistance. Its capacitance and speed are fitted to measured waveforms of a like board
              in TI's forum (thread 1056397: 13.78 V, rise 15 ns, fall 26 ns, peak 17.4 to 18.0 V, 14.8 with a snubber). 4 nF and 45 ns fit best; the others of FITS
              bracket it. The limit is the chip's 25 V.
"supply in"   two AON7544 as VDMOS models with the sheet's capacitances, gate charge, gate resistance and body-diode charge (13.6 nC at 20 A and 500 A/us, 10.2 ns), driven by
              1 A up and 1.8 A down at the most. The limit is 30 V (36 for 100 ns).
"5 V in", "3.3 V in"  edges of 3 ns, and once of 1.5, and 10 nC of recovery: estimates. TPS56A37 SW 32 V (35 for 10 ns), TPS62933 32 V."""
import json
import os
import sys

import numpy as np

import deck as DK

HOT = json.load(open(os.path.join(DK.HERE, "..", "field", "hot.json")))
FITS = [(4e-9, 45e-9), (2e-9, 45e-9), (2e-9, 20e-9), (1e-9, 45e-9), (1e-9, 20e-9)]             # both transistors' capacitance F and the gate's time s; the best first
SNUB, SNUB_L = (2.2, 1e-9), 3e-9                                                                # R3n09, C3n22; the way there and back: 1.2 nH in the 1206, 0.5 in the 0402, 0.3 in the via, 1 in 12 mm of strip 0.21 mm over the plane; estimate
R_GATE = 4.7                                                                                    # R3n08
ESL = {"100n": (.1e-9, 15e-3), "22u": (.2e-9, 3e-3)}
CAPS = {"C3114": 60e-9, "C3109": 4.8e-6, "C3108": 4.8e-6, "C3104": 90e-9, "C3100": 9.5e-6, "C3101": 9.5e-6, "C233": 90e-9, "C230": 9.5e-6, "C231": 9.5e-6, "C261": 90e-9, "C260": 9.5e-6}      # at their voltage
SMALL = {"C3114", "C3104", "C233", "C261"}
FET = "VDMOS nchan(Vto=1.9 Kp=230 Rs=0.4m Rd=3m Rg=1.5 Cgs=880p Cgdmax=450p Cgdmin=55p A=0.6 Cjo=1.35n M=0.45 Vj=0.6 Is=2e-11 N=1.05 Rb=3m TT=2n lambda=0.005)"


def copper(d, name, v, times):
    """The laid copper of a loop from vp and gp to its capacitors, and the bank far behind it."""
    H = HOT[name]
    L = np.array(H["nH"]) * 1e-9 * times
    ends = [("gp", "0")] + [("vp", "a_" + c) for c in H["loops"][1:]]
    for i, (a, b) in enumerate(ends):
        d.add("LP%d %s %s %g" % (i, a, b, L[i, i]))
        for j in range(i):
            k = L[i, j] / np.sqrt(L[i, i] * L[j, j])
            if abs(k) > 1e-3:
                d.add("K%d_%d LP%d LP%d %g" % (i, j, i, j, max(-.98, min(.98, k))))
    for c in H["loops"][1:]:
        esl, esr = ESL["100n" if c in SMALL else "22u"]
        d.add("C_%s a_%s c1_%s %g" % (c, c, c, CAPS[c]), "R_%s c1_%s c2_%s %g" % (c, c, c, esr), "L_%s c2_%s 0 %g" % (c, c, esl))
    d.add("Vb vb 0 %g" % v, "Lb vb vq 20n", "Rq vq vp 5m", "Rg gp 0 1e6")


def pair(name, v, amps, coss, edge, inside, ron, trr, damp, snub, times=1.0):
    """A pair with the low transistor as a switch that lets go of the coil's current, then takes it back from the high one's diode.
    -> peak across the low one, across the high one, and the most and least between the chip's supply and ground pads"""
    d = DK.Deck("pair")
    copper(d, name, v, times)
    d.model(".model DB D(Is=1e-9 N=1.05 Rs=%g TT=%g Cjo=1p)" % (ron, trr))
    sat, t1, t2 = 3 * amps, 40e-9, 240e-9
    d.add("Li vp d1 %g" % (inside / 2), "Lj s1 gp %g" % (inside / 2), "Dh sw d1 DB", "Ch sw dh %g" % coss, "Rch dh d1 %g" % damp, "Cl sw dl %g" % coss, "Rcl dl s1 %g" % damp,
          "Bl sw s1 I=V(g)*tanh(V(sw,s1)/(%g*max(V(g),0.01)))" % ron, "Vg g 0 PWL(0 %g %g %g %g 0.001 %g 0.001 %g %g)" % (sat, t1, sat, t1 + edge, t2, t2 + edge, sat), "Rg2 g 0 1k", "Il 0 sw %g" % amps)
    if snub:
        d.add("Rs sw n1 %g" % snub[0], "Csn n1 n2 %g" % snub[1], "Lsn n2 0 %g" % SNUB_L)
    o = d.tran(5e-11, 420e-9, most=5e-11, options="method=gear reltol=1e-3", uic=False, want=["sw", "s1", "d1", "vp", "gp"])
    t = o["time"]
    a, b, p = (t > t1) & (t < t2), t > t2, (o["vp"] - o["gp"])[t > t1]
    return (o["sw"] - o["s1"])[a].max(), (o["d1"] - o["sw"])[b].max(), p.max(), p.min()


def leg(v, amps, rgate, times=1.0, inside=.3e-9, dead=30e-9):
    """The buck side's two transistors: at 100 ns the upper one turns on into the lower one's diode, at 250 ns off. -> as pair()"""
    d = DK.Deck("leg")
    copper(d, "supply in", v, times)
    d.model(".model FT " + FET)
    d.add("Mh dh gh sh FT", "Lh vp dh %g" % (inside / 2), "Lhs sh sw %g" % (inside / 2), "Ml dl gl sl FT", "Ll sw dl %g" % (inside / 2), "Lls sl gp %g" % (inside / 2))
    for n, g, ref, sig, r in (("h", "gh", "sw", "ph", rgate), ("l", "gl", "gp", "pl", 0)):          # 2 ohm up and 1 down: 0.2 and 0.1 V at 100 mA in the sheet
        d.add("B%s %s x%s I=max(-1.8,min(1,(V(%s)-V(x%s,%s))/(V(%s)>2.5?2:1)))" % (n, ref, n, sig, n, ref, sig), "Rx%s x%s %s 1e5" % (n, n, ref), "Rg%s x%s y%s %g" % (n, n, n, r + 1e-3), "Lg%s y%s %s 3n" % (n, n, g))
    t0, t1 = 100e-9, 250e-9
    d.add("Vl pl 0 PWL(0 5 %g 5 %g 0 %g 0 %g 5)" % (t0 - dead, t0 - dead + 1e-9, t1 + dead, t1 + dead + 1e-9), "Vh ph 0 PWL(0 0 %g 0 %g 5 %g 5 %g 0)" % (t0, t0 + 1e-9, t1, t1 + 1e-9), "Il sw 0 %g" % amps)
    o = d.tran(5e-11, 400e-9, most=5e-11, options="method=gear reltol=1e-3", uic=False, want=["sw", "dh", "sh", "dl", "sl", "vp", "gp"])
    t, p = o["time"], o["vp"] - o["gp"]
    return (o["dl"] - o["sl"])[(t > t0 - 5e-9) & (t < t1 - 5e-9)].max(), (o["dh"] - o["sh"])[t > t1].max(), p[t > t0].max(), p[t > t0].min()


def main(times=1.0, snub=SNUB, rgate=R_GATE):
    bad = 0

    def say(what, r, lim, ok):
        nonlocal bad
        bad += not ok
        print("%-88s %4.1f V across the low transistor, %4.1f across the high one, %4.1f to %4.1f V at the pads (%d)%s" % (what, *r[:2], r[3], r[2], lim, "" if ok else "   <-"))

    for amps, why in ((6.5, "60 W"), (9.5, "the coil's limit")):
        for coss, edge in FITS:
            r = pair("supply out", 20.4, amps, coss / 2, edge, .3e-9, 8e-3, 1.5e-9, .3, snub, times)
            say("supply out 20.4 V, %.1f A (%s), %.0f nF and %.0f ns" % (amps, why, coss * 1e9, edge * 1e9), r, 25, r[0] < 25)
    for amps in (6.5, 9.5):
        r = leg(12.6, amps, rgate, times)
        say("supply in  12.6 V, %.1f A, %.1f ohm in the upper gate" % (amps, rgate), r, 30, max(r[:2]) < 30)
    for name, amps, coss, ron, inside, trr in (("5 V in", 12.0, 700e-12, 12e-3, .3e-9, 1.5e-9), ("3.3 V in", 2.4, 150e-12, 50e-3, .6e-9, 1.5e-9)):
        for edge in (3e-9, 1.5e-9):
            r = pair(name, 12.6, amps, coss, edge, inside, ron, trr, .3, None, times)
            say("%-10s 12.6 V, %.1f A, edges of %.1f ns" % (name, amps, edge * 1e9), r, 32, max(r[:3]) < 32)
    return bad


if __name__ == "__main__":
    sys.exit(int(main() > 0))
