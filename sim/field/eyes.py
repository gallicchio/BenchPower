#!/usr/bin/env python3
"""eyes.py - what each link does to 480 Mbit/s: the field solver's S-parameters (usb.py) chained with the chips' and the switch's own parts, driven with bits. At a plug
against USB 2.0's template 1 (section 7.1.2.2: 300 mV open from 35 to 65 % of a bit, no more than 525 mV after an edge); at a chip's input against its template 4, what a
receiver has to understand: 150 mV, 0 V from 15 to 85 %, no more than 575 mV. Each link by itself: isolator and hubs make the bits anew, and what jitter they add is not in here.
No cable either: template 1 is at the plug, before it.

    python3 sim/field/eyes.py [--plot]                 reads links.json, so it needs no field solver
    python3 sim/field/eyes.py --keep                   first takes the solver's results (build/field/raw) into links.json

A driver is 17.78 mA into its own 45 ohm and the far end's 45 (7.1.1.3); its edges 500 ps from 10 to 90 %, the fastest the standard lets it be. The
isolator's pins have 19 pF at 240 MHz (ADuM3165, table 1, typical: no worst is given); a hub's 5 (estimate), or 10 at the most (7.1.6.1 allows a high-speed device that). The
switch, TS5USBC402: 5.6 ohm and 4.5 pF when it is on, at the most 9 and 6.2 (its table), half of it at each side.
Until Kimi's review of 2026-12-23 the isolator had 5 pF here as well, and the worst case the switch's typical capacitance."""
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "..", "..", "build", "field", "raw")
UI = 1 / 480e6
F = np.arange(0, 6.0001e9, 10e6)


KEPT = json.load(open(os.path.join(HERE, "links.json"))) if os.path.exists(os.path.join(HERE, "links.json")) else {}
NAMES = ["PC", "H0_UP", "HA_UP", "HC_UP", "HS_UP", "J1", "J5"] + ["HD%d" % k for k in range(1, 9)]


def keep():
    """The odd mode of every solved link, and what of it comes out as common mode, from 20 MHz to 3 GHz."""
    for name in NAMES:
        p = glob.glob(os.path.join(RAW, name + "_a_*.npz"))
        if len(p) != 1:
            print("%s: %d results in build/field/raw (usb.py solve %s)" % (name, len(p), name))
            continue
        d = np.load(p[0], allow_pickle=True)
        f, inc = d["f"], (d["inc1"] - d["inc2"]) / 2
        ok = f > 1.9e7
        s = {"s11": (d["ref1"] - d["ref2"]) / 2, "s21": (d["ref3"] - d["ref4"]) / 2, "c21": (d["ref3"] + d["ref4"]) / 2}
        KEPT[name] = dict(MHz=[round(x / 1e6, 1) for x in f[ok]], tail_db=json.loads(str(d["info"]))["tail_db"], **{k: [[round(float(x.real), 4), round(float(x.imag), 4)] for x in (v[ok] / inc[ok])] for k, v in s.items()})
    with open(os.path.join(HERE, "links.json"), "w") as f:
        f.write("{\n" + ",\n".join('"%s": %s' % (k, json.dumps(KEPT[k])) for k in NAMES if k in KEPT) + "\n}\n")


def shunt(y):
    return np.array([[np.ones_like(F), 0 * F], [y, np.ones_like(F)]], complex).transpose(2, 0, 1)


def series(z):
    return np.array([[np.ones_like(F), z + 0 * F], [0 * F, np.ones_like(F)]], complex).transpose(2, 0, 1)


def cap(pf):
    """Of each line to ground: half of it between the lines."""
    return shunt(2j * np.pi * F * pf * 1e-12 / 2)


def link(name):
    """The odd mode of a solved link as a chain matrix, referred to 100 ohm between the lines. One end was driven: the other direction is the same by reciprocity, and
    what comes back at the other end follows from losslessness, scaled to the losses there are. Beyond the solver's 3 GHz the last value and the slope of the phase go on."""
    d = KEPT[name]
    f = np.array(d["MHz"]) * 1e6
    s11, s21, c21 = (np.array(d[k])[:, 0] + 1j * np.array(d[k])[:, 1] for k in ("s11", "s21", "c21"))
    a, ph = np.abs(s21), np.unwrap(np.angle(s21))
    slope = np.sum(ph * f) / np.sum(f * f)                              # at no frequency no phase
    turns = round((ph[0] - slope * f[0]) / (2 * np.pi))
    ph = ph - 2 * np.pi * turns
    delay = -np.polyfit(f, ph, 1)[0] / 2 / np.pi
    A = np.interp(F, np.r_[0, f], np.r_[1, a])
    P = np.where(F <= f[-1], np.interp(F, np.r_[0, f], np.r_[0, ph]), ph[-1] - 2 * np.pi * delay * (F - f[-1]))
    S21 = A * np.exp(1j * P)
    S11 = np.interp(F, np.r_[0, f], np.r_[0, s11.real]) + 1j * np.interp(F, np.r_[0, f], np.r_[0, s11.imag])
    S11[F > f[-1]] *= np.exp(-1j * 4 * np.pi * delay * (F[F > f[-1]] - f[-1])) * .5
    S22 = -np.conj(S11) * S21 / np.conj(S21)
    Z, D = 100.0, 2 * S21
    m = np.array([[(1 + S11) * (1 - S22) + S21 ** 2, Z * ((1 + S11) * (1 + S22) - S21 ** 2)], [((1 - S11) * (1 - S22) - S21 ** 2) / Z, (1 - S11) * (1 + S22) + S21 ** 2]]) / D
    skew = float(np.median(2 * np.abs(c21[(f > .2e9) & (f < 1e9)]) / (2 * np.pi * f[(f > .2e9) & (f < 1e9)])))
    return m.transpose(2, 0, 1), delay, skew


def chain(*parts):
    m = parts[0]
    for q in parts[1:]:
        m = m @ q
    return m


def pulse_edge():
    """The spectrum of a source's edge of 500 ps (10 to 90 %), a Gaussian."""
    s = 500e-12 / 2.563
    return np.exp(-(2 * np.pi * F * s) ** 2 / 2)


def bits(n=1016, seed=1):
    """A pseudo-random sequence, stuffed as USB does: no more than six equal levels, and a packet's idle before it does not matter here."""
    r, out, run = np.random.default_rng(seed), [0], 1
    while len(out) < n:
        b = int(r.integers(2)) if run < 7 else 1 - out[-1]
        run = run + 1 if b == out[-1] else 1
        out.append(b)
    out[-1] = 1 - out[0]
    return np.array(out) * 2 - 1


PLUG, CHIP = ([0, .05, .35, .65, .95, 1], .3, .525), ([0, .15, .35, .65, .85, 1], .15, .575)            # templates 1 and 4: corners in a bit, V open, V at the most


def eye(m, at=PLUG, rs=90.0, rl=90.0, amps=8.89e-3):
    """-> dict of the eye at the load, between the lines: volts. 17.78 mA that change from one wire to the other are 8.89 mA one way and the other between the two."""
    # a current source into rs beside the chain: V_load = I / ((A/rs + C) rl + B/rs + D) rl  ...  A + B/rl etc.
    A, B, C, D = m[:, 0, 0], m[:, 0, 1], m[:, 1, 0], m[:, 1, 1]
    H = 1 / (A / rs + C + (B / rs + D) / rl)
    H = H * pulse_edge() * amps
    n, per = 1016, 64
    x = np.repeat(bits(n), per).astype(float)
    dt = UI / per
    X, fx = np.fft.rfft(x), np.fft.rfftfreq(len(x), dt)
    h = np.interp(fx, F, np.abs(H), right=0) * np.exp(1j * np.interp(fx, F, np.unwrap(np.angle(H))))
    y = np.fft.irfft(X * h, len(x))
    # where the bits change: crossings against the mean one
    z = np.nonzero(np.diff(np.sign(y)))[0]
    tc = (z + y[z] / (y[z] - y[z + 1])) % per
    ref = np.angle(np.mean(np.exp(2j * np.pi * tc / per))) / 2 / np.pi * per
    j = (tc - ref + per / 2) % per - per / 2
    y = np.roll(y, -int(round(ref)))
    e = np.abs(y).reshape(n, per)
    mid = e[:, int(.35 * per):int(.65 * per) + 1]
    u = (np.arange(per)) / per
    mask = np.interp(u, at[0], [0, 0, at[1], at[1], 0, 0])                 # straight between the corners
    return dict(open=mid.min(), peak=e.max(), jitter=(j.max() - j.min()) / per * UI, margin=(e - mask)[:, (u > at[0][1]) & (u < at[0][4])].min(), wave=y.reshape(n, per))


def tdr(m, rl=90.0, rise=400e-12):
    """The impedance that an edge of 400 ps sees going in (7.1.6.2: 70 to 110 ohm at the plug, but for 1.4 ns): least, most, and seconds outside"""
    A, B, C, D = m[:, 0, 0], m[:, 0, 1], m[:, 1, 0], m[:, 1, 1]
    with np.errstate(all="ignore"):
        zin = (A * rl + B) / (C * rl + D)
    g = (zin - 90) / (zin + 90)
    g[0] = (np.real(g[1]))
    s = rise / 2.563
    n = 4096
    fx = np.fft.rfftfreq(2 * n, 5e-12)
    G = np.interp(fx, F, g.real, right=0) + 1j * np.interp(fx, F, g.imag, right=0)
    h = np.fft.irfft(G * np.exp(-(2 * np.pi * fx * s) ** 2 / 2), 2 * n)
    step = np.cumsum(np.roll(h, 400))[:n]
    r = np.clip(step, -.99, .99)
    z = 90 * (1 + r) / (1 - r)
    return z.min(), z.max(), float(np.sum((z < 70) | (z > 110)) * 5e-12)


def main(plot=False, iso=19.0, hubs=(5.0, 10.0)):
    have = {n: link(n) for n in NAMES if n in KEPT}
    iso, bad, rows = cap(iso), 0, {}
    # Everything at its limit at once (the hub's 10 pF are the standard's limit, not its maker's word): 5 % under the plug's template is let pass and said. A port's receiver, a
    # board's, wants half of what the template asks.
    slack = dict(usual=0.0, most=.015)
    for what, pf, ron, con in (("usual", hubs[0], 5.6, 4.5), ("most", hubs[1], 9.0, 6.2)):
        hub, sw = cap(pf), chain(cap(con / 2), series(2 * ron), cap(con / 2))
        paths = {"isolator to the PC's plug": (chain(iso, have["PC"][0]), PLUG), "isolator to first hub": (chain(iso, have["H0_UP"][0], hub), CHIP)}
        paths.update({"first hub to %s" % h: (chain(hub, have["H%s_UP" % h][0], hub), CHIP) for h in "ASC"})
        paths.update({"hub to USB%d" % k: (chain(hub, have["HD%d" % k][0], sw, have["J1" if k < 5 else "J5"][0]), PLUG) for k in range(1, 9)})
        for name, (m, at) in paths.items():
            e = eye(m, at)
            ok = e["margin"] > -slack[what] and e["peak"] < at[2]
            bad += not ok
            name += ", " + what
            rows[name] = e
            print("%-32s %3.0f mV open at 35 to 65 %% (%.0f), %3.0f at the most (%.0f), crossings within %3.0f ps, %+4.0f mV to the template%s" % (
                name, e["open"] * 1e3, at[1] * 1e3, e["peak"] * 1e3, at[2] * 1e3, e["jitter"] * 1e12, e["margin"] * 1e3, "" if e["margin"] > 0 and ok else "   (under it)" if ok else "   <-"))
    print("Impedance of the copper and its clamps to an edge of 400 ps (70 to 110 at a plug, 7.1.6.2, but for 1.4 ns): " +
          ", ".join("%s %.0f to %.0f" % (n, *tdr(v[0])[:2]) for n, v in have.items()))
    bad += any(tdr(v[0])[2] > 1.4e-9 for v in have.values())
    print("Between D+ and D-, from what arrives as common mode: " + ", ".join("%s %.0f ps" % (n, v[2] * 1e12) for n, v in have.items()) + " (100 for the cable)")
    if plot:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        pick = [n for n in rows if re_worst(n)]
        ROOT = os.path.dirname(os.path.dirname(HERE)); os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
        np.savez_compressed(os.path.join(ROOT, "build", "eyes.npz"), **{n: np.array(rows[n]["wave"], np.float32) for n in rows}, plug=np.array(PLUG[:2], dtype=object), chip=np.array(CHIP[:2], dtype=object))      # for tools/readme_figures.py
        fig, ax = plt.subplots(1, len(pick), figsize=(4 * len(pick), 3), squeeze=False)
        for a, n in zip(ax[0], pick):
            w, (at, high) = rows[n]["wave"], (PLUG if "plug" in n or "USB" in n else CHIP)[:2]
            for r in w[::3]:
                a.plot(np.arange(len(r)) / len(r), r * 1e3, "#3366aa", alpha=.05)
            a.fill([at[1], at[2], at[3], at[4], at[3], at[2]], [q * high * 1e3 for q in (0, 1, 1, 0, -1, -1)], "#cc4444", alpha=.4)
            a.set_title(n, fontsize=8), a.set_xlabel("bit"), a.set_ylabel("mV")
        fig.tight_layout()
        fig.savefig(os.path.join(HERE, "eyes.png"), dpi=110)
    return bad


def re_worst(n):
    return n in ("isolator to the PC's plug, usual", "isolator to first hub, most", "hub to USB3, most", "hub to USB6, most")


if __name__ == "__main__":
    if "--keep" in sys.argv:
        keep()
    sys.exit(int(main("--plot" in sys.argv) > 0))
