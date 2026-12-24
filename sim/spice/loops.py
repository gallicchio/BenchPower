#!/usr/bin/env python3
"""loops.py - are the converters' control loops stable with the capacitors that are on them, and with what a user hangs on?
    python3 sim/spice/loops.py          (numpy only)

TPS55288 (SLVSF01B 8.2.2.7, equations 19 to 26): R_SENSE 0.055 ohm, G_EA 190 uA/V, compensation 20 k, 10 nF, 100 pF from gen/blocks.py. The feedback ratio is
the range's (register 04h): V_REF / V_OUT in equation 23 is that ratio.
TPS56A37 (SLVSHC9): D-CAP3 with a zero that TI does not give. The loop's gain and that zero are fitted to TI's own Bode plot (figure 7-5: 24 V in, 5 V, 5 A, 3.3 uH,
35 uF, 49.9 ohm and 150 pF across the upper resistor: peak at 14 kHz, gain 1 at 155 kHz, some 80 degrees there), with the zero where TI's TPS548A28 has it
(SNVSBB1D table 7-2: 84.5 kHz at 600 kHz, 106 at 1 MHz) and lower. (Had TI measured without the 150 pF, their own recommended parts would cross at over
370 kHz: that reading is ruled out.)
Capacitors: 22 uF 25 V 1206 X5R by its value at the voltage (typical curves of that size, est); the electrolytics' ESR from their sheets (0.6 ohm at the
most for the 100 uF) or, for the 220 uF, 0.15 to 1 ohm (est: 0.96 at 120 Hz by its loss factor, less at 100 kHz)."""
import sys

import numpy as np

F = np.logspace(1.5, 5.6, 6000)
S = 2j * np.pi * F
PM_LEAST, GM_LEAST = 45, 10


def cap22(v):
    """22 uF 25 V X5R 1206 at a voltage: est, from the makers' usual curve (90 % at 3 V, 80 at 5, 50 at 10, 32 at 15, 22 at 20)."""
    return 22e-6 * float(np.interp(v, [0, 3, 5, 10, 15, 20, 25], [1, .92, .82, .5, .32, .22, .16]))


def z(*branches):
    """Impedance of branches in parallel: (farads, ohms, henries)."""
    return 1 / sum(1 / (r + S * l + 1 / (S * c)) for c, r, l in branches)


def margins(L):
    """(crossover Hz, phase margin, gain margin dB); the last crossing counts for the phase."""
    m, p = np.abs(L), np.unwrap(np.angle(L)) * 180 / np.pi
    p -= 360 * round((p[0] + 90) / 360)                 # an integrator at the low end: -90 (and no more than -180)
    k = np.nonzero((m[:-1] >= 1) & (m[1:] < 1))[0]
    if not len(k):
        return (np.inf if m[-1] >= 1 else 0.0), 0.0, 0.0
    pm = min(180 + p[i] for i in k)
    q = np.nonzero((p[:-1] > -180) & (p[1:] <= -180))[0]
    q = [i for i in q if i > k[-1] - 1]
    return F[k[-1]], pm, -20 * np.log10(m[q[0]]) if q else 99


# ---- a programmable supply
def tps55288(vin, vout, iout, user=(), fsw=405e3, rc=20e3, cc=10e-9, cp=100e-12, Lc=4.7e-6, esr=0.35):
    ratio = 0.2256 if vout <= 5.3 else 0.1128 if vout <= 10.6 else 0.0752 if vout <= 15.9 else 0.0564
    d1 = min(1, vin * 0.96 / vout)                      # 1 - D in boost
    rl = vout / iout
    c = cap22(vout)
    Zc = z((6 * c, .001, .2e-9), (c, .012, 2e-9), (100e-6, .010 + esr, 5e-9), *user)       # the last behind the 10 mohm shunt
    zo = 1 / (1 / Zc + (2 if d1 < 1 else 1) / rl)       # eq. 19, 20: in boost the pole is at 2 / RC, and the gain R (1 - D) / 2 R_SENSE
    ps = d1 * zo / 0.055
    if d1 < 1:
        ps = ps * (1 - S * Lc / (rl * d1 ** 2))         # eq. 22
    ps = ps / (1 + S / (2 * np.pi * fsw / 5)) * np.exp(-S * 0.5 / fsw)          # the inner current loop, est: a fifth of the switching frequency, half a period late
    zcomp = 1 / (1 / 20e6 + S * cp + 1 / (rc + 1 / (S * cc)))
    return margins(ratio * 190e-6 * zcomp * ps)


# ---- the 5 V rail
def dcap3(Zc, A, fz, cff, rtop=75e3, rbot=10e3, r8=0.0, fi=5e3, L=3.3e-6, rl=1.0, td=0.4e-6, vout=5.1):
    beta0 = rbot / (rbot + rtop)
    zt = 1 / (1 / rtop + (1 / (r8 + 1 / (S * cff)) if cff else 0))
    beta = rbot / (rbot + zt) / beta0
    zo = 1 / (1 / Zc + 1 / rl)
    return margins(A * (5 / vout) * beta * (1 + 2 * np.pi * fi / S) * (1 + S / (2 * np.pi * fz)) * zo / (zo + S * L + 0.015) * np.exp(-S * td))


def fitted():
    """The model's gain, from TI's plot, for each reading of it: [(name, A, zero)]"""
    ti = z((35e-6, .002, .5e-9))
    out = []
    for fz in (40e3, 84.5e3, 106e3):
        name, cff = "zero at %.0f kHz" % (fz / 1e3), 150e-12
        lo, hi = 0.1, 200
        for _ in range(50):
            A = (lo * hi) ** .5
            f, pm, _ = dcap3(ti, A, fz, cff, 73.2e3, r8=49.9, vout=5.0)
            lo, hi = (A, hi) if f < 155e3 else (lo, A)
        out.append((name, A, fz, f, pm))
    return out


def rail5(A, fz, esr, users=(), ceramics=5, c22=None, cff=150e-12):
    c = c22 or cap22(5.1)
    return dcap3(z((ceramics * c, .001, .3e-9), (440e-6, .005 + esr / 2, 4e-9), (12e-6, .008, 1e-9), *users), A, fz, cff)


# ---- what a user's board may have on it
USERS = {"nothing": (), "100 uF ceramic": ((100e-6, .003, 20e-9),), "470 uF polymer, 10 mohm": ((470e-6, .01, 50e-9),), "2200 uF, 20 mohm": ((2200e-6, .02, 50e-9),), "10 mF, 10 mohm": ((10e-3, .01, 50e-9),)}


def main():
    bad = 0
    print("TPS55288, a programmable supply: crossover, phase margin, gain margin (at least %d degrees, %d dB)" % (PM_LEAST, GM_LEAST))
    for user, u in USERS.items():
        worst = None
        for vin in (11.4, 12.6):
            for v in (0.8, 3.3, 5.3, 5.4, 9, 10.6, 10.7, 12, 15, 15.9, 16, 20):
                for i in (0.05, 0.5, min(5, 60 / v)):
                    for esr in (0.05, 0.35, 0.6):
                        f, pm, gm = tps55288(vin, v, i, u, esr=esr)
                        if worst is None or pm < worst[1]:
                            worst = (f, pm, gm, v, i, esr)
        ok = worst[1] >= PM_LEAST and worst[2] >= GM_LEAST
        bad += not ok and user == "nothing"
        print("  %-26s worst %5.1f kHz %4.0f deg %3.0f dB, at %.1f V %.2f A, ESR %.2f%s" % (user, worst[0] / 1e3, worst[1], worst[2], *worst[3:], "" if ok else "   <- under"))
    print("TPS56A37, the 5 V rail with 5 x 22 uF, 2 x 220 uF behind 5 mohm and 12 uF at the ports:")
    for name, A, fz, f, pm in fitted():
        print("  %s: on TI's board %.0f kHz, %.0f deg" % (name, f / 1e3, pm))
        for what, kw in (("as built, ESR 0.15", dict(esr=.15)), ("as built, ESR 0.5", dict(esr=.5)), ("as built, ESR 1", dict(esr=1)), ("ESR 0.02 (polymers in their place)", dict(esr=.02)),
                         ("ceramics 20 % low", dict(esr=.5, c22=.8 * cap22(5.1))), ("ports full: 8 x 150 uF behind 40 mohm", dict(esr=.5, users=((1200e-6, .005 + .01, 10e-9),))),
                         ("without the 150 pF", dict(esr=.5, cff=None))):
            f, pm, gm = rail5(A, fz, **kw)
            ok = pm >= PM_LEAST and gm >= GM_LEAST
            bad += not ok and what.startswith("as built")
            print("    %-40s %5.0f kHz %4.0f deg %3.0f dB%s" % (what, f / 1e3, pm, gm, "" if ok else "   <- under"))
    return bad


if __name__ == "__main__":
    sys.exit(main() > 0)
