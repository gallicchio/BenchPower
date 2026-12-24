#!/usr/bin/env python3
"""inrush_heat.py - does a TPS25947 reach thermal shutdown while its output ramps (dVdt 4.7 nF)?

TI's figure 8-3 (SLVSFC9C page 45, "Thermal Shut-Down Plot During Inrush") gives the time to shutdown at a constant power.
Read off the picture (my reading, +-15 %): (W, ms) below. With shutdown at 154 C and a start at 25 C (assumed: TI does not say)
that is a thermal impedance Zth(t) = 129 K / P. The junction's rise for a power that changes is the convolution of P with dZth/dt.
Slew rate = 2000 / C(pF) V/ms at the typical 2.21 uA of the dVdt pin; 0.81 to 3.82 uA is its spread (section 6.5), so the slew
spreads by the same ratio. This is an estimate: it says where the margin is thin, not where the part trips.
    python3 -B inrush_heat.py
"""
import math
CURVE = [(90, 0.09), (50, 0.15), (40, 0.22), (30, 0.35), (20, 0.95), (10, 6.5), (8, 32), (7, 125), (5.8, 450), (4, 1200), (2.5, 10000)]
PTS = sorted((t, 129.0 / p) for p, t in CURVE)          # (ms, K/W)

def zth(t):
    if t <= 0: return 0.0
    if t <= PTS[0][0]: return PTS[0][1] * math.sqrt(t / PTS[0][0])
    for (t0, z0), (t1, z1) in zip(PTS, PTS[1:]):
        if t <= t1:
            f = math.log(t / t0) / math.log(t1 / t0)
            return math.exp(math.log(z0) + f * math.log(z1 / z0))
    return PTS[-1][1]

def peak_rise(power, t_end, n=1500):
    """power(t in ms) -> W.  Largest junction rise during 0..t_end."""
    dt = t_end / n
    p = [power((k + 0.5) * dt) for k in range(n)]
    best = 0.0
    for k in range(1, n + 1, 5):
        t = k * dt
        rise = sum(p[j] * (zth(t - j * dt) - zth(t - (j + 1) * dt)) for j in range(k))
        best = max(best, rise)
    return best

SR_TYP = 2000 / 4700.0
print("slew: typical %.3f V/ms; slow %.3f, fast %.3f" % (SR_TYP, SR_TYP * 0.81 / 2.21, SR_TYP * 3.82 / 2.21))
print("%-44s %8s %8s %8s   (junction rise in K; shutdown at a rise of 129 K from 25 C, 104 K from 50 C)" % ("load", "slow", "typical", "fast"))
def row(name, vin, r=None, c_uf=0.0, ilim=None):
    out = []
    for k in (0.81 / 2.21, 1.0, 3.82 / 2.21):
        sr = SR_TYP * k; t_end = vin / sr
        def power(t, sr=sr):
            v = min(vin, sr * t)
            i = c_uf * 1e-3 * sr + (v / r if r else 0.0)       # uF x V/ms = mA
            if ilim: i = min(i, ilim)
            return (vin - v) * i
        out.append((peak_rise(power, t_end), t_end))
    print("%-44s %s" % (name, "  ".join("%4.0f K in %3.0f ms" % x for x in out)))
row("12 V, 1022 uF alone", 12, c_uf=1022)
row("12 V, 4.0 ohm (3 A) alone", 12, r=4.0)
row("12 V, 3.43 ohm (3.5 A) alone", 12, r=3.43)
row("12 V, 4.0 ohm and 1022 uF, limit 4.04 A", 12, r=4.0, c_uf=1022, ilim=4.04)
row("12 V, 12 ohm (1 A) and 1022 uF", 12, r=12.0, c_uf=1022)
row("5.1 V USB-C, 1.7 ohm (3 A) and 122 uF", 5.1, r=1.7, c_uf=122)
row("20 V from a supply, 1022 uF alone", 20, c_uf=1022)
row("20 V from a supply, 122 uF alone", 20, c_uf=122)
row("20 V from a supply, 6.67 ohm (3 A) alone", 20, r=6.67)
row("20 V from a supply, 20 ohm (1 A) alone", 20, r=20)
row("20 V from a supply, 13.3 ohm (1.5 A) alone", 20, r=13.3)
row("9 V from a supply, 3 ohm (3 A) alone", 9, r=3.0)
