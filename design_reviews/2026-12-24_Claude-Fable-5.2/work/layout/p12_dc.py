#!/usr/bin/env python3
"""DC drop and current density in the 12 V plane (In3, 15.2 um) from the input shunt R205 to loads. Sheet model, 0.25 mm cells, copper at 20 C.
   Only In3 conducts sideways here (the F.Cu and In2 12 V copper at the shunt is counted where it is); a cell counts when it is 95 % copper,
   'opt': partly perforated cells conduct by half their copper fraction."""
import sys, numpy as np, scipy.sparse as sp, scipy.sparse.linalg as spl
from scipy.sparse.csgraph import connected_components
import ras
mode = sys.argv[1] if len(sys.argv) > 1 else "opt"
CELL = 0.25; SUB = 5; px = SUB/CELL; box = (0, 0, 200, 150); RHO = 1.72e-5
ny, nx = int(150/CELL), int(200/CELL)
G = np.zeros((ny, nx))
hol = ras.holes(box, px)
for L, t in (("In3.Cu", 0.0152), ("F.Cu", 0.035), ("In2.Cu", 0.0152), ("B.Cu", 0.035)):
    cu = ras.raster(L, box, px, nets={"12V"}, vias=False, tracks=False) & ~hol
    frac = cu.reshape(ny, SUB, nx, SUB).mean(axis=(1, 3))
    G += np.where(frac >= 0.95, 1.0, 0.5*frac if (mode == "opt" and L == "In3.Cu") else 0.0)*t/RHO
    if L == "In3.Cu": G3 = G.copy()
idx = -np.ones((ny, nx), dtype=int); m = G > 0; idx[m] = np.arange(m.sum()); N = m.sum()
rows, cols, vals = [], [], []
for (A, B, GA, GB) in ((idx[:, :-1], idx[:, 1:], G[:, :-1], G[:, 1:]), (idx[:-1, :], idx[1:, :], G[:-1, :], G[1:, :])):
    a, b, ga, gb = A.ravel(), B.ravel(), GA.ravel(), GB.ravel(); ok = (a >= 0) & (b >= 0); g = 2*ga[ok]*gb[ok]/(ga[ok]+gb[ok])
    rows += [a[ok], b[ok], a[ok], b[ok]]; cols += [b[ok], a[ok], a[ok], b[ok]]; vals += [-g, -g, g, g]
Lm = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(N, N))
def cells(x0, y0, x1, y1):
    s = idx[int(y0/CELL):int(np.ceil(y1/CELL)), int(x0/CELL):int(np.ceil(x1/CELL))].ravel(); return s[s >= 0]
src = cells(130.6, 45.8, 134.0, 47.0)        # R205's pad 2
nc, lab = connected_components(Lm, directed=False); main = lab == lab[src[0]]
free = main.copy(); free[src] = False
lu = spl.splu(Lm[free][:, free].tocsc())
OUT = {k+1: (13.6+13.5*k, 32.5, 16.2+13.5*k, 36.4) for k in range(8)}
SUP = {k+1: (160.1, 25.0+25*k, 166.3, 29.1+25*k) for k in range(4)}
SCEN = {"OUT 1 to 8 at 2.5 A (20 A)": [(OUT[k], 2.5) for k in OUT], "OUT 1 to 6 at 3 A (18 A)": [(OUT[k], 3.0) for k in range(1, 7)],
        "supplies 1 to 3 at 5.4 A, 5 V converter 3.7 A (19.9 A)": [(SUP[1], 5.4), (SUP[2], 5.4), (SUP[3], 5.4), ((181.6, 121.4, 186, 127.4), 3.7)]}
print("mode", mode)
for name, loads in SCEN.items():
    b = np.zeros(N)
    for bx, amp in loads:
        c = cells(*bx); c = c[main[c]]; b[c] -= amp/len(c)
    v = np.zeros(N); v[free] = lu.solve(b[free]); V = np.full((ny, nx), np.nan); V[m] = v; Vx = np.where(m, V, 0)
    jx = np.zeros((ny, nx)); jy = np.zeros((ny, nx))
    gx = np.where((G[:, :-1] > 0) & (G[:, 1:] > 0), 2*G[:, :-1]*G[:, 1:]/(G[:, :-1]+G[:, 1:]+1e-30), 0); jx[:, :-1] = gx*(Vx[:, :-1]-Vx[:, 1:])/CELL
    gy = np.where((G[:-1, :] > 0) & (G[1:, :] > 0), 2*G[:-1, :]*G[1:, :]/(G[:-1, :]+G[1:, :]+1e-30), 0); jy[:-1, :] = gy*(Vx[:-1, :]-Vx[1:, :])/CELL
    J = np.hypot(jx, jy)
    P = float(-(b @ v))
    print("\n%s: power in the 12 V copper %.2f W" % (name, P))
    for bx, amp in loads:
        c = cells(*bx); c = c[main[c]]; print("   load at (%.0f, %.0f): %.0f mV below R205" % (bx[0], bx[1], -1e3*v[c].mean()))
    only3 = (G3 > 0) & (G <= G3*1.001)            # cells where only the plane carries
    Jm = np.where(only3, J, 0); Jm[int(43/CELL):int(60/CELL), int(124/CELL):int(141/CELL)] = 0
    for _ in range(5):
        iy, ix = np.unravel_index(np.argmax(Jm), Jm.shape)
        print("   plane alone: %.2f A/mm (%.0f A/mm2 in 15.2 um) at (%.1f, %.1f)" % (Jm[iy, ix], Jm[iy, ix]/0.0152, ix*CELL, iy*CELL))
        Jm[max(0, iy-16):iy+16, max(0, ix-16):ix+16] = 0
    # the heat by region: where is the power
    p = np.zeros((ny, nx)); p[m] = 0
    pw = np.zeros((ny, nx)); pw[:, :-1] += jx[:, :-1]**2/np.where(gx > 0, gx, 1)*CELL*CELL; pw[:-1, :] += jy[:-1, :]**2/np.where(gy > 0, gy, 1)*CELL*CELL
    for (x0, y0, x1, y1) in ((110, 36, 130, 50), (118, 38, 130, 48), (100, 0, 130, 40), (0, 0, 100, 40), (128, 42, 140, 60)):
        print("   power in (%d..%d, %d..%d): %.2f W on %.0f mm2" % (x0, x1, y0, y1, pw[int(y0/CELL):int(y1/CELL), int(x0/CELL):int(x1/CELL)].sum(), (x1-x0)*(y1-y0)))
    if name.startswith("OUT 1 to 8"): np.save("../big/layout/p12_J_%s.npy" % mode, J); np.save("../big/layout/p12_G.npy", G); np.save("../big/layout/p12_pw_%s.npy" % mode, pw)
