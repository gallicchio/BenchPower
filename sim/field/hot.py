#!/usr/bin/env python3
"""hot.py - the converters' switching loops as laid: the inductance between a chip's (or transistor's) supply pad, its ground pad and each capacitor, in three dimensions.

    ~/.local/micromamba/envs/em/bin/python sim/field/hot.py [NAME ...] [--threads 5]        writes hot.json, which sim/spice/ring.py reads

One port stands under each of the two pads, down to the first plane, and one in the middle of each capacitor, whose ends stand on its pads and whose plate runs 0.2 mm above the copper. Each is driven once. The pour
that joins the supply pad and the capacitors ends before the window's walls, so what goes in at the pad comes out at the capacitors: the result is a matrix of loops, one through
each capacitor (in at the supply pad, through the capacitor, back in the plane) and one from the ground pad to the plane. From Y = G / jw + jw C, fitted from 100 to 800 MHz."""
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "em_lib")]
import board_geom, window as W                                                                             # noqa: E402
BOARD = os.environ.get("FIELD_BOARD") or os.path.join(W.ROOT, "hardware", "BenchPower.kicad_pcb")
# name: supply pad, ground pad, capacitors, the window's margin
LOOPS = {"supply out": (("U3100", "26"), ("U3100", "24"), ("C3114", "C3109", "C3108")),
         "supply out, by its pins": (("U3100", "11"), ("U3100", "9"), ("C3114", "C3109", "C3108")),       # the chip has the output on a bar under it (26) and on two pins: the truth lies between
         "supply VCC": (("U3100", "19"), ("U3100", "24"), ("C3115",)),                                    # what feeds the gates: 1 A in a nanosecond or two
         "supply in": (("Q3100", "5"), ("Q3101", "2"), ("C3104", "C3100", "C3101")),
         "5 V in": (("U210", "8"), ("U210", "9"), ("C233", "C230", "C231")),
         "3.3 V in": (("U220", "3"), ("U220", "4"), ("C261", "C260"))}


def main():
    a = sys.argv[1:]
    thr = int(a[a.index("--threads") + 1]) if "--threads" in a else 5
    B = board_geom.Board(BOARD)
    path = os.path.join(HERE, "hot.json")
    kept = json.load(open(path)) if os.path.exists(path) else {}
    for name in [x for x in a if x in LOOPS] or LOOPS:
        up, down, caps = LOOPS[name]
        ports = {1: up, 2: down, **{3 + k: (c, "1", "2") for k, c in enumerate(caps)}}
        at = [q[7] for q in B.items["pads"] if q[0] in caps + (up[0], down[0]) and (q[0] in caps or (q[0], q[1]) in (up, down))]
        x0, x1, y0, y1 = min(p[0] for p in at) - 2.5, max(p[0] for p in at) + 2.5, min(p[1] for p in at) - 2.5, max(p[1] for p in at) + 2.5
        w = W.Window(B, name.replace(" ", "_").replace(".", "_").replace(",", ""), tuple(round(v, 2) for v in (max(x0, .3), max(y0, .3), min(x1, 199.7), min(y1, 149.7))), ports, fine=0.08, coarse=0.10, trim=0.5)
        bad = [m for m in w.meets() if set(m[1:3]) & w.nets]
        assert not bad, "copper of two nets is one in this mesh: %s" % bad[:3]
        n = len(ports)
        S = None
        for d in ports:
            f = w.file({d: 1}, "d%d" % d)
            if not os.path.exists(f):
                i = w.run({d: 1}, "d%d" % d, thr, f_max=2.5e9, ns=6)
                print("%s, port %d: %.2f M cells, %d s, tail %.0f dB" % (name, d, i["cells"] / 1e6, i["seconds"], i["tail_db"]), flush=True)
            z = np.load(f, allow_pickle=True)
            S = np.zeros((len(z["f"]), n, n), complex) if S is None else S
            for k in ports:
                S[:, k - 1, d - 1] = z["ref%d" % k] / z["inc%d" % d]
        F = z["f"]
        band = np.nonzero((F >= 1e8) & (F <= 8e8))[0]
        E = np.eye(n)
        Y = np.array([np.linalg.solve(E + S[q], E - S[q]) / 50 for q in band])
        w1 = 2 * np.pi * F[band] / 1e9                                                                    # in 1/ns, or the fit's two columns lie 1e18 apart and one is dropped
        A = np.stack([-1 / w1, w1], 1)                                                                    # Im Y = -G / w + w C
        G = np.linalg.lstsq(A, Y.imag.reshape(len(band), -1), rcond=None)[0][0].reshape(n, n)
        G = (G + G.T) / 2
        e, v = np.linalg.eigh(G)
        zero = v[:, np.argmin(np.abs(e))]                                                                  # the pour lifted as a whole: no current. It says which way round each port stands
        sign = zero / zero[0]
        ways = np.abs(S[band] - S[band].transpose(0, 2, 1)).max()
        assert ways < 0.02 and 0.9 < min(abs(sign[2:])) and max(abs(sign[2:])) < 1.1, "%s: S differs by %.3f one way and the other, or the pour does not float: %s" % (name, ways, np.round(sign, 2))
        loops = np.zeros((n, n - 1))
        loops[1, 0] = 1
        for k in range(len(caps)):
            loops[0, 1 + k], loops[2 + k, 1 + k] = 1, -np.sign(sign[2 + k])
        L = loops.T @ np.linalg.pinv(G, rcond=1e-3) @ loops                                               # nH
        kept[name] = dict(loops=["%s.%s" % down] + list(caps), nH=[[round(float(x), 4) for x in r] for r in L])
        print("%-10s pour as one: %s" % (name, " ".join("%.2f" % x for x in sign)))
        for k, c in enumerate(caps):
            print("%-10s through %-6s alone: %.2f nH; together %.2f nH" % (name, c, L[1 + k, 1 + k] + L[0, 0], L[0, 0] + 1 / np.linalg.inv(L[1:, 1:]).sum()))
        json.dump(kept, open(path, "w"), indent=1)


if __name__ == "__main__":
    main()
