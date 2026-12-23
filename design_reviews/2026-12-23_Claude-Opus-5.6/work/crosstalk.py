"""N1: two 90 ohm pairs side by side on the front, over the plane of In1. Potential on a grid (finite differences), then C and L of the four tracks, and from them what one pair gives the
other's near and far end:  python3 crosstalk.py [gap between the pairs, mm] [length, mm]
Stack JLC06161H-7628: 0.21 mm to the plane, Er 4.4 (its sheet), 0.035 mm copper; no mask, no ground between the pairs. USB 2.0 asks for edges of 500 ps or slower."""
import sys
import numpy as np, scipy.sparse as sp, scipy.sparse.linalg as la
GAP, LEN = (float(sys.argv[1]) if len(sys.argv) > 1 else .15), (float(sys.argv[2]) if len(sys.argv) > 2 else 21.)
W, S, H, T, ER, D = .22, .15, .21, .035, 4.4, .01
xs = np.cumsum([0, W + S, W + GAP, W + S]); mid = (xs[-1] + W) / 2; NX, NY = int(5 / D), int(1.6 / D)
X = (np.arange(NX) - NX / 2) * D + mid; Y = np.arange(1, NY + 1) * D                       # the plane is y = 0
def cap(er):
    at = np.full((NY, NX), -1)
    for k, x in enumerate(xs):
        at[np.ix_((Y > H - D / 2) & (Y < H + T + D / 2), (X > x - 1e-6) & (X < x + W + 1e-6))] = k
    n = np.arange(NX * NY).reshape(NY, NX); e = lambda y: np.where(y < H - 1e-9, er, 1.)              # noqa: E731
    I, J, V = [], [], []
    def link(a, b, w):
        for p, q in ((a, b), (b, a)): I.extend((p, p)); J.extend((p, q)); V.extend((w, -w))
    ev = np.repeat(e(Y[:-1] + D / 2)[:, None], NX, 1); eh = np.repeat(((e(Y - D / 2) + e(Y + D / 2)) / 2)[:, None], NX - 1, 1)
    link(n[:-1].ravel(), n[1:].ravel(), ev.ravel()); link(n[:, :-1].ravel(), n[:, 1:].ravel(), eh.ravel())
    I.append(n[0]); J.append(n[0]); V.append(np.full(NX, er))
    A = sp.csr_matrix((np.concatenate(V), (np.concatenate(I), np.concatenate(J))), (NX * NY,) * 2)
    f, m = at.ravel() < 0, at.ravel(); lu = la.splu(A[f][:, f].tocsc()); C = np.zeros((4, 4))
    for k in range(4):
        v = (m == k).astype(float); v[f] = lu.solve(-(A[f] @ v)); q = A @ v
        for j in range(4): C[j, k] = q[m == j].sum()
    return C * 8.854e-12
C, C0 = cap(ER), cap(1.); L = np.linalg.inv(C0) / 2.998e8 ** 2
M = np.array([[1, -1, 0, 0], [0, 0, 1, -1]]); Ld = M @ L @ M.T; Cd = np.linalg.inv(M @ np.linalg.inv(C) @ M.T)      # each pair as one line, legs opposite
Z, v = np.sqrt(Ld[0, 0] / Cd[0, 0]), 1 / np.sqrt(Ld[0, 0] * Cd[0, 0]); kl, kc = Ld[0, 1] / Ld[0, 0], -Cd[0, 1] / Cd[0, 0]
tr = 500e-12; near = abs(kl + kc) / 4 * min(1, 2 * LEN * 1e-3 / v / tr); far = abs(kc - kl) / 2 * LEN * 1e-3 / v / tr
print("pair %.0f ohm, %.0f ps for %.0f mm; gap %.2f mm: near end %.2f %%, far end %.2f %% of the neighbour's signal: %.1f and %.1f mV of 400" % (Z, LEN * 1e-3 / v * 1e12, LEN, GAP, 100 * near, 100 * far, 400 * near, 400 * far))
