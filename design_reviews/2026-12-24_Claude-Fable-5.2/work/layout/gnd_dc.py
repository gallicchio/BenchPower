#!/usr/bin/env python3
"""DC return through ground to J200.1: a sheet of the five ground layers summed (stitched everywhere is assumed), cells of 0.4 mm.
   Two bounds for the perforated planes: 'opt' = a cell conducts by half its copper fraction, 'pes' = cells under 95 % copper do not conduct.
   Copper at 20 C, 1.72e-8 ohm m.  gnd_dc.py [opt|pes]"""
import sys, numpy as np, scipy.sparse as sp, scipy.sparse.linalg as spl
import ras
mode = sys.argv[1] if len(sys.argv) > 1 else "opt"
CELL = 0.4; SUB = 8; px = SUB/CELL; box = (0, 0, 200, 150)
TH = {"F.Cu": 0.035, "In1.Cu": 0.0152, "In2.Cu": 0.0152, "In4.Cu": 0.0152, "B.Cu": 0.035}
RHO = 1.72e-5          # ohm mm
ny, nx = int(150/CELL), int(200/CELL)
G = np.zeros((ny, nx)); per = {}
for L, t in TH.items():
    cu = ras.raster(L, box, px, nets={"GND"}, vias=False)
    hol = ras.holes(box, px)
    cu &= ~hol
    frac = cu.reshape(ny, SUB, nx, SUB).mean(axis=(1, 3))
    if L in ("In1.Cu", "In4.Cu"):
        g = np.where(frac >= 0.95, 1.0, 0.5*frac if mode == "opt" else 0.0)
    else:
        g = np.where(frac >= 0.95, 1.0, 0.0)
    per[L] = g*t/RHO           # sheet conductance, siemens per square
    G += per[L]
idx = -np.ones((ny, nx), dtype=int); m = G > 0; idx[m] = np.arange(m.sum()); N = m.sum()
rows, cols, vals = [], [], []
def link(a, b, ga, gb):
    ok = (a >= 0) & (b >= 0)
    g = 2*ga[ok]*gb[ok]/(ga[ok]+gb[ok])
    return a[ok], b[ok], g
for (A, Bx, GA, GB) in ((idx[:, :-1], idx[:, 1:], G[:, :-1], G[:, 1:]), (idx[:-1, :], idx[1:, :], G[:-1, :], G[1:, :])):
    a, b, g = link(A.ravel(), Bx.ravel(), GA.ravel(), GB.ravel())
    rows += [a, b, a, b]; cols += [b, a, a, b]; vals += [-g, -g, g, g]
Lm = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(N, N))
def cells(x0, y0, x1, y1):
    s = idx[int(y0/CELL):int(np.ceil(y1/CELL)), int(x0/CELL):int(np.ceil(x1/CELL))].ravel(); return s[s >= 0]
sink = cells(122.4, 6.0, 127.4, 11.0)            # around J200.1's pad, outside its relief
SC = {"S1": (162, 23, 166, 31, 5.4), "S2": (162, 48, 166, 56, 5.4), "S3": (162, 73, 166, 81, 5.4), "S4": (162, 98, 166, 106, 5.4), "5V conv": (185, 121, 189, 127, 3.7),
      "OUT1": (13, 6, 20, 14, 3.0), "OUT4": (54, 6, 60, 14, 3.0), "OUT8": (108, 6, 114, 14, 3.0), "USB8": (148, 138, 158, 146, 3.3)}
SCEN = {"supplies 1-3 at 60 W, 5 V converter full (19.9 A)": {"S1": 5.4, "S2": 5.4, "S3": 5.4, "5V conv": 3.7},
        "supply 1 alone, 5.4 A": {"S1": 5.4}, "supply 4 alone, 5.4 A": {"S4": 5.4},
        "OUT 1 to 8 at 2.5 A (20 A)": None}
from scipy.sparse.csgraph import connected_components
nc, lab = connected_components(Lm, directed=False)
main = lab == lab[sink[0]]
print("ground cells not joined to J200.1 in this model: %d of %d (%.0f mm2)" % ((~main).sum(), N, (~main).sum()*CELL*CELL))
free = main.copy(); free[sink] = False
A = Lm[free][:, free].tocsc(); lu = spl.splu(A)
print("mode", mode, "cells", N)
for name, sc in SCEN.items():
    b = np.zeros(N)
    if sc is None:
        for k in range(8):
            c = cells(13+13.5*k, 6, 20+13.5*k, 14); c = c[main[c]]; b[c] += 2.5/len(c)
    else:
        for k, amp in sc.items():
            c = cells(*SC[k][:4]); c = c[main[c]]; b[c] += amp/len(c)
    v = np.zeros(N); v[free] = lu.solve(b[free])
    V = np.full((ny, nx), np.nan); V[m] = v
    # current density per mm of sheet (all layers), and what F.Cu and a plane carry
    Vx = np.where(m, V, 0)
    jx = np.zeros((ny, nx)); jy = np.zeros((ny, nx))
    gx = np.where((G[:, :-1] > 0) & (G[:, 1:] > 0), 2*G[:, :-1]*G[:, 1:]/(G[:, :-1]+G[:, 1:]+1e-30), 0); jx[:, :-1] = gx*(Vx[:, :-1]-Vx[:, 1:])/CELL
    gy = np.where((G[:-1, :] > 0) & (G[1:, :] > 0), 2*G[:-1, :]*G[1:, :]/(G[:-1, :]+G[1:, :]+1e-30), 0); jy[:-1, :] = gy*(Vx[:-1, :]-Vx[1:, :])/CELL
    J = np.hypot(jx, jy)                  # A per mm of width, all layers together
    P = float(b @ v)
    print("\n%s: worst drop %.1f mV, power in the ground copper %.0f mW" % (name, 1e3*np.nanmax(V), 1e3*P))
    if sc:
        for k in sc: c = cells(*SC[k][:4]); print("   %-8s %.1f mV above J200.1" % (k, 1e3*v[c].mean()))
    # where is the density highest, away from the sink's own square
    Jm = J.copy(); Jm[int(4/CELL):int(13/CELL), int(120.4/CELL):int(129.4/CELL)] = 0
    for _ in range(4):
        iy, ix = np.unravel_index(np.argmax(Jm), Jm.shape)
        share = {L: per[L][iy, ix]/G[iy, ix] for L in per}
        print("   %.2f A/mm of sheet at (%.1f, %.1f); the plane In1 carries %.2f A/mm there (%.0f A/mm2), layers present: %s" % (Jm[iy, ix], ix*CELL, iy*CELL, Jm[iy, ix]*share["In1.Cu"], Jm[iy, ix]*share["In1.Cu"]/0.0152,
              ",".join(L for L in per if per[L][iy, ix] > 0)))
        Jm[max(0, iy-12):iy+12, max(0, ix-12):ix+12] = 0
    # current crossing x = 133.6 by y range (the column of the input's vias) and x = 128.6
    for xc in (128.8, 138.8):
        ix = int(xc/CELL)
        seg = [(0, 6), (6, 15), (15, 24), (24, 37), (37, 42), (42, 60), (60, 150)]
        print("   crossing x = %.1f leftwards:" % xc, ", ".join("y %d-%d: %.1f A" % (a, c, -jx[int(a/CELL):int(c/CELL), ix].sum()*CELL) for a, c in seg))
    if name.startswith("supplies"):
        np.save("../big/layout/gnd_V_%s.npy" % mode, V); np.save("../big/layout/gnd_J_%s.npy" % mode, J)
