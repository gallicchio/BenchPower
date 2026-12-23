#!/usr/bin/env python3
"""The USB pairs' impedance, by a two-dimensional finite-difference solve of the odd mode:  python3 sim/usb_pair.py

The cross-section is gen/stack.py's: two legs on the top over In1's ground, solder mask over them, the top's ground pour
beside them. The middle plane between the legs is at 0 V (odd mode), so half the picture is solved, once with the
dielectrics and once with air: Z_odd = 1 / (c sqrt(C C_air)), and the pair's impedance is twice that.
Dielectric constants: JLCPCB's impedance page gives 4.4 for 7628 prepreg; mask 3.8, 30 um on the laminate and 15 um on
copper are their figures too. Checked on a single line against Hammerstad and Jensen's formula.
"""
import math, os, sys
import numpy as np
import scipy.sparse as sp, scipy.sparse.linalg as sla
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "gen"))
import stack                                                                                               # noqa: E402
E0, C0 = 8.854e-12, 2.99792458e8


def cells(v, step):
    """A length in whole cells; one that is not whole is a mistake here, not something to round."""
    n = v / step
    if abs(n - round(n)) > 1e-6:
        raise SystemExit("%g mm is not a whole number of %g mm cells" % (v, step))
    return int(round(n))


def cap(w, s, h, t, er, pour=None, mask=True, odd=True, step=0.005, air=False, width=2.6, top=1.4):
    """Charge per metre on one leg at 1 V, in F/m. x = 0 is the plane of symmetry; the leg runs s/2 .. s/2 + w."""
    nx, ny, nh, nt = int(round(width / step)) + 1, int(round((h + top) / step)) + 1, int(round(h / step)), max(1, int(round(t / step)))
    m, over = max(1, int(round(0.03 / step))), max(1, int(round(0.015 / step)))
    eps = np.ones((ny - 1, nx - 1))
    if not air:
        eps[:nh] = er
        if mask:
            eps[nh:nh + m] = 3.8
    fixed, volt = np.zeros((ny, nx), bool), np.zeros((ny, nx))
    a, b = cells(s / 2, step), cells(s / 2 + w, step)
    if not air and mask:
        eps[nh + nt:nh + nt + over, a:b] = 3.8
    fixed[0] = fixed[-1] = True; fixed[:, -1] = True
    if odd:
        fixed[:, 0] = True
    fixed[nh:nh + nt + 1, a:b + 1] = True; volt[nh:nh + nt + 1, a:b + 1] = 1.0
    if pour is not None:
        k = int(round((s / 2 + w + pour) / step)); fixed[nh:nh + nt + 1, k:] = True
    # conductance of each grid edge: the mean of the cells on its two sides
    e = np.zeros((ny + 1, nx + 1)); e[1:-1, 1:-1] = eps
    gx = (e[:-1, 1:-1] + e[1:, 1:-1]) / 2                                     # (ny, nx-1): along x
    gy = (e[1:-1, :-1] + e[1:-1, 1:]) / 2                                     # (ny-1, nx): along y
    idx = np.arange(nx * ny).reshape(ny, nx)
    i = np.concatenate([idx[:, :-1].ravel(), idx[:-1].ravel()]); j = np.concatenate([idx[:, 1:].ravel(), idx[1:].ravel()]); g = np.concatenate([gx.ravel(), gy.ravel()])
    L = sp.coo_matrix((np.concatenate([-g, -g, g, g]), (np.concatenate([i, j, i, j]), np.concatenate([j, i, i, j]))), shape=(nx * ny,) * 2).tocsr()
    f, v = fixed.ravel(), volt.ravel().copy()
    v[~f] = sla.spsolve(L[~f][:, ~f].tocsc(), -L[~f][:, f] @ v[f])
    q = (L @ v).reshape(ny, nx)
    return E0 * q[nh:nh + nt + 1, a:b + 1].sum()


def zdiff(w, s, h, t, er, **k):
    return 2 / (C0 * math.sqrt(cap(w, s, h, t, er, **k) * cap(w, s, h, t, er, air=True, **k)))


def hammerstad(w, h, er):
    u = w / h; f = 6 + (2 * math.pi - 6) * math.exp(-(30.666 / u) ** 0.7528)
    a = 1 + math.log((u ** 4 + (u / 52) ** 2) / (u ** 4 + 0.432)) / 49 + math.log(1 + (u / 18.1) ** 3) / 18.7; b = 0.564 * ((er - 0.9) / (er + 3)) ** 0.053
    return 60 * math.log(f / u + math.sqrt(1 + (2 / u) ** 2)) / math.sqrt((er + 1) / 2 + (er - 1) / 2 * (1 + 10 / u) ** (-a * b))


if __name__ == "__main__":
    h, er, t = 0.21, 4.4, 0.035
    # one thin line, 0.4 mm wide, its mirror 2.4 mm away: 5 % is what the grid and the box cost
    one, ref = zdiff(0.4, 2.4, h, 0.001, er, mask=False, width=5.0, top=3.0) / 2, hammerstad(0.4, h, er)
    print("check: one 0.4 mm line %.1f ohm, by formula %.1f ohm" % (one, ref))
    if abs(one / ref - 1) > 0.05:
        raise SystemExit("the solver disagrees with the formula")
    pour = 0.2
    for w in (0.18, 0.20, 0.22, 0.24, 0.26):
        print("legs %.2f mm: " % w + "  ".join("gap %.2f %5.1f" % (s, zdiff(w, s, h, t, er, pour=pour)) for s in (0.12, 0.15, 0.18, 0.20)) + "   ohm")
    w, s = stack.PAIR
    z = zdiff(w, s, h, t, er, pour=pour); far = zdiff(w, s, h, t, er)
    print("this board: legs %.3f, gap %.3f: %.1f ohm between the legs with the pour %.1f mm away, %.1f without it (USB wants 90 +- 15 %%)" % (w, s, z, pour, far))
    if not 90 * 0.93 < z < 90 * 1.07:
        raise SystemExit("the pair is not within 7 % of 90 ohm")
