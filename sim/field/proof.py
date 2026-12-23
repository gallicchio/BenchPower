#!/usr/bin/env python3
"""Is the window model right? A straight pair and one at 45 degrees, each 12 mm of gen/stack.py's 0.22 / 0.15 mm legs over a whole plane, against the two-dimensional
solver of sim/usb_pair.py. Same mesh, ports and walls as the board's windows.      ~/.local/micromamba/envs/em/bin/python sim/field/proof.py [threads]"""
import math, os, sys
import numpy as np
from shapely.geometry import box
from shapely import affinity
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "em_lib")]
import board_geom, window as W                                                                             # noqa: E402
import stack                                                                                               # noqa: E402

w, gap = stack.PAIR
L = 12.0


def synth(angle, fine=None):
    B = board_geom.SynthBoard()
    s = (w + gap) / 2
    a = math.radians(angle)
    c, d = math.cos(a), math.sin(a)
    at = lambda u, v: (8 + u * c - v * d, 8 + u * d + v * c)                                               # noqa: E731
    for net, v in (("P", s), ("N", -s)):
        B.track("F.Cu", net, at(-L / 2, v), at(L / 2, v), w)
        for num, u in (("1", -L / 2), ("2", L / 2)):
            x, y = at(u, v)
            B.pad("T" + net, num, net, ("F.Cu",), affinity.rotate(box(x - w / 2, y - w / 2, x + w / 2, y + w / 2), angle, origin=(x, y)), (x, y))
    B.fill("In1.Cu", "GND", box(-1, -1, 17, 17))
    return W.Window(B, "proof%d" % angle, (0, 0, 16, 16), {1: ("TP", "1"), 2: ("TN", "1"), 3: ("TP", "2"), 4: ("TN", "2")}, floor="In1.Cu", **(dict(fine=fine) if fine else {}))


def zline(win, drive, label):
    """The pair's odd-mode impedance and delay from its two ends: S11 and S21 of the odd mode, a uniform line between 50 ohm ports."""
    d = np.load(win.file(drive, label))
    f = d["f"]
    a = (d["inc1"] - d["inc2"]) / math.sqrt(2)
    s11, s21 = (d["ref1"] - d["ref2"]) / math.sqrt(2) / a, (d["ref3"] - d["ref4"]) / math.sqrt(2) / a
    k = (f > 0.3e9) & (f < 2.5e9)
    z = 50 * np.sqrt(((1 + s11) ** 2 - s21 ** 2) / ((1 - s11) ** 2 - s21 ** 2))
    g = (1 - s11 ** 2 + s21 ** 2) / (2 * s21)
    g = g + np.sqrt(g ** 2 - 1) * np.where(np.abs(g + np.sqrt(g ** 2 - 1)) > 1, 1, -1)
    ph = np.unwrap(np.angle(g))
    slope = np.polyfit(2 * np.pi * f[k], ph[k], 1)[0]
    return float(np.median(np.real(z[k]))), slope * 1e12 / L


if __name__ == "__main__":
    thr = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    sys.path.insert(0, os.path.dirname(HERE))
    import usb_pair
    want = usb_pair.zdiff(w, gap, stack.LAYERS[1][2], 0.035, stack.ER["prepreg"])
    print("two-dimensional solver: %.1f ohm" % want)
    for angle, fine in [(a, f) for f in (0.06, 0.04, 0.03) for a in (0, 22, 45)]:
        win = synth(angle, fine)
        drive = {1: 1, 2: -1}
        if not os.path.exists(win.file(drive, "odd")):
            info = win.run(drive, "odd", thr, end=1e-5)
            print({k: info[k] for k in ("cells", "grid", "least", "ratio", "seconds", "ns", "tail_db")})
        z, ps = zline(win, drive, "odd")
        print("%.2f mm, %2d degrees: %.1f ohm (%+.1f %%), %.2f ps a mm" % (fine, angle, 2 * z, 200 * z / want - 100, ps))
