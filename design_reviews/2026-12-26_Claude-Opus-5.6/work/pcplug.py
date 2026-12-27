"""The PC's plug pushed in live (the PC's port always has its 5 V): the highest voltage on PC_5V, where the ADuM3165's VBUS1 bears 6.5 V.

Source - cable (R, L) - FB100 (its resistance, an inductance that saturates) - C100 with its ESR. Estimates, no measurement: the cable's 0.6 uH/m, the bead's 2 uH below
0.2 A and falling as 1/cosh^2 above it, 0.2 to 0.35 ohm in the bead (its sheet gives 0.45 ohm at the most, no least), C100 at 3 to 4.7 uF at 5 V. The PC's own output resistance is
left out, which makes every figure too high. Compared: the board as it is, 10 uF in C100's place, and 0.47 ohm in the bead's place. A few seconds: python3 pcplug.py"""
import math

CABLES = (("0.3 m, thick", 0.2e-6, 0.08), ("1 m, 24 AWG", 0.6e-6, 0.23), ("2 m, 24 AWG", 1.2e-6, 0.40), ("1 m, 20 AWG", 0.6e-6, 0.13))


def peak(v0, lc, rc, r, l0, c, isat=0.2, esr=5e-3, load=60e-3, dt=4e-9):
    i = vc = top = 0.0
    for _ in range(6000):                                       # 24 us
        v = vc + esr * i
        i += (v0 - (rc + r) * i - v) / (lc + 0.1e-6 + l0 / math.cosh(min(abs(i) / isat, 50)) ** 2) * dt
        vc += (i - (load if vc > 4 else 0)) / c * dt
        top = max(top, v)
    return top


if __name__ == "__main__":
    ways = (("as it is: bead, 4.7 uF", ((0.20, 2e-6, 3.0e-6), (0.35, 2e-6, 4.7e-6))), ("bead, 10 uF", ((0.20, 2e-6, 5.5e-6), (0.35, 2e-6, 10e-6))),
            ("0.47 ohm, 4.7 uF", ((0.465, 0, 3.0e-6), (0.475, 0, 4.7e-6))))
    print("PC at 5.25 V; worst and best corner of each, V\n%-14s" % "cable" + "".join("%26s" % n for n, _ in ways))
    for name, l, r in CABLES:
        print("%-14s" % name + "".join("%26s" % " / ".join("%.2f" % peak(5.25, l, r, *w) for w in ws) for _, ws in ways))
