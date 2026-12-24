#!/usr/bin/env python3
"""cc.py : the CC voltages of a USB-C port of BenchPower as a source, nominal and at the corners; the crystal's pulling and drive (estimates)."""
import math, itertools
par = lambda *r: 1 / sum(1 / x for x in r)
RS, RDN, R = 2.2e3, 100e3, (34e3, 13.7e3, 3.4e3)
want = (("0.5 A", 36e3, 1.6, (0.25, 0.61), (64e-6, 96e-6)), ("1.5 A", 12e3, 1.6, (0.70, 1.16), (166e-6, 194e-6)), ("3 A", 4.7e3, 2.6, (1.31, 2.04), (304e-6, 356e-6)))
for k, (nm, tot, opened, win, cur) in enumerate(want):
    rows = []
    for v, tr, rd in itertools.product((3.3 * .97, 3.3, 3.3 * 1.03), (.99, 1, 1.01), (5.1e3 * .9, 5.1e3, 5.1e3 * 1.1)):
        rp = par(*[x * tr for x in R[:k + 1]])
        vo = v * RDN / (RDN + rp)                         # open wire, at the socket (no current in RS)
        node = par(RDN, RS * tr + rd)
        vn = v * node / (node + rp); vs = vn * rd / (rd + RS * tr)
        rows.append((vo, vs, vs / rd))
    nom = rows[len(rows) // 2]
    print("%-6s Rp %.2f k + 2.2 k = %.2f k (wants %.1f k)  open %.2f V nominal, %.2f least (over %.1f)  with Rd %.3f V nominal, %.3f to %.3f (sink's window %.2f to %.2f)  current %.0f uA nominal, %.0f to %.0f (%.0f to %.0f)" % (
        nm, par(*R[:k + 1]) / 1e3, (par(*R[:k + 1]) + RS) / 1e3, tot / 1e3, nom[0], min(r[0] for r in rows), opened, nom[1], min(r[1] for r in rows), max(r[1] for r in rows), *win,
        nom[2] * 1e6, min(r[2] for r in rows) * 1e6, max(r[2] for r in rows) * 1e6, cur[0] * 1e6, cur[1] * 1e6))
print("20 V on CC, unit on : %.1f mA, %.0f mW in 2.2 k" % ((20 - 4.1) / RS * 1e3, (20 - 4.1) ** 2 / RS * 1e3))
print("20 V on CC, unit off: %.1f mA, %.0f mW" % ((20 - 0.8) / RS * 1e3, (20 - 0.8) ** 2 / RS * 1e3))
# crystal: pulling and drive (C1, C0, stray are estimates)
f = 24e6
for what, c, vpp in (("hub, 15 pF", 15e-12, 1.2), ("isolator, 8.2 pF", 8.2e-12, 3.3)):
    for cs in (3e-12, 4e-12, 6e-12, 8e-12):
        cl = (c + cs) / 2
        pull = [c1 / 2 * (1 / (1e-12 + cl) - 1 / (1e-12 + 10e-12)) * 1e6 for c1 in (2.5e-15, 5e-15)]
        i = 2 * math.pi * f * (cl + 1e-12) * vpp / 2 / math.sqrt(2)
        print("%-18s stray %.0f pF: load %.1f pF, %+.0f to %+.0f ppm, drive at most %.0f uW (ESR 50 ohm, %.1f V p-p)" % (what, cs * 1e12, cl * 1e12, *pull, i * i * 50 * 1e6, vpp))
