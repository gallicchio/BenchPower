#!/usr/bin/env python3
"""thermal.py - the board's temperatures in 3D, from its own copper: six layers of 0.5 mm cells, every net's copper apart from the next, FR-4 between them, each via a barrel.

    ~/.local/micromamba/envs/em/bin/python sim/thermal.py [--plot]        about a minute; exits 1 past a limit

It asks three things. How hot does a supply's chip get at 60 W, alone and with the others? What does the supplies' one thermistor TH501 read then, so where must the
firmware's limit be? And the same for the 5 V converter and TH500, the input and TH502. The fullest load here, supplies 1 to 3 at 60 W and 5 V at 8 A, is 248 W by the
firmware's sum, more than the 228 that it allows. A limit must let through what the firmware allows, in a room of 40 C, and
stop the board before a chip that shares its copper is over 150 C.

Losses are worked out part by part from the data sheets below; TI's own board loses 3 % at 12 V to 20 V and 3 A, and the sum here is held against that. The board lies in
still air in a room of 25 C, or of 40 C: each face gives off heat by natural convection (a plate face up, and half of that face down) and radiation at 0.9. Left out, and all of
it makes the real board cooler: the parts' own faces (a coil stands 4 mm tall), the plugs and cables, the standoffs."""
import math
import multiprocessing
import os
import re
import subprocess
import sys

for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ.setdefault(v, "2")                                         # with a thread for every core the solver spends its time waiting for itself
import numpy as np                                                                                         # noqa: E402
import scipy.sparse as sp                                                                                  # noqa: E402
import scipy.sparse.linalg as spla                                                                         # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(HERE, "pi"), os.path.join(ROOT, "tools")]
import geom                                                                                                # noqa: E402
import stack as S                                                                                          # noqa: E402

CELL = 0.5
K_CU, K_FR4 = 390.0, 0.3                    # W/m K; FR-4 through the board (along it 0.8: small beside copper)
TSD = 175                                    # C, where the TPS55288 stops itself; its table is for 150 at the most
LIMIT_5V, LIMIT_SUP, LIMIT_IN = (float(re.search(r"\[%s\] = ([\d.]+)f" % n, open(os.path.join(ROOT, "firmware", "src", "outlet.c")).read())[1]) for n in ("T_5V", "T_SUPPLIES", "T_INPUT"))
SIGMA = 5.67e-8
# K/W from a chip to its pads. TPS55288: its table, junction to case at the bottom. TPS56A37: what makes this model give TI's own board (76 mm square, 2-1-1-2 oz)
# the 30 K/W of its table; `calibrate` holds it to that. TPS62933: junction to board.
JUNCTION = {"U3100": 7.8, "U3200": 7.8, "U3300": 7.8, "U3400": 7.8, "U210": 3.5, "U220": 19.3}


def supply_loss(v=20.0, a=3.0, vin=11.8, hot=1.4):
    """Watts in {chip, high FET, low FET, coil, snubber's resistor} of one supply. TPS55288: 7.1 and 7.6 mohm on the boost side; AON7544: 5.6 mohm at 125 C, 10 V; FXL1040-4R7: 17 mohm at the most.
    Edges: 15 ns for both, estimate; 60 nC of charge in the output's node, estimate; the coil's core 0.2 W, estimate."""
    f = 400e3
    il = max(a, v * a / 0.96 / vin)
    rip = (vin * (1 - vin / v) if v > vin else v * (1 - v / vin)) / (4.7e-6 * f)
    i2 = il * il + rip * rip / 12
    if v > vin:
        d = 1 - vin / v
        chip = i2 * hot * (7.1e-3 * d + 7.6e-3 * (1 - d)) + 0.5 * v * il * 15e-9 * f + 60e-9 * v * f / 2 + 0.1
        hi, lo = i2 * 5.6e-3, 0.0
    else:
        d = v / vin
        chip = i2 * hot * 7.6e-3 + 0.1 + 0.1                              # its gate drivers and regulator too
        hi, lo = i2 * d * 5.6e-3 + 0.5 * vin * il * 15e-9 * f + 0.05, i2 * (1 - d) * 5.6e-3 + 0.03
    return dict(chip=chip, hi=hi, lo=lo, coil=i2 * 17e-3 + 0.2, snub=1e-9 * v * v * f if v > vin else 0.0)


def board():
    import kienv
    out = os.path.join(ROOT, "build", "pi", "thermal.json")
    pcb = os.path.join(ROOT, "hardware", "BenchPower.kicad_pcb")
    if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(pcb):
        subprocess.run(kienv.python() + [os.path.join(HERE, "pi", "extract.py"), pcb, out], check=True, stdout=subprocess.DEVNULL)
    return geom.Board(out)


class Plate:
    def __init__(self, B, cell=CELL, only=None, cu=None):
        """`only`: (x0, y0, x1, y1), a smaller board cut from this one; `cu`: other thicknesses of copper, mm."""
        self.B, self.g, cu = B, B.grid(cell, margin=0), cu or S.CU_T
        g = self.g
        nets = sorted(B.netnames)
        self.lab = np.zeros((6, g.ny, g.nx), np.int32)
        for k, l in enumerate(S.LAYERS):
            for n, net in enumerate(nets, 1):
                if (net, l) in B.zones or any(t[0] == l for t in B.tracks.get(net, [])) or any(l in p["layers"] for p in B.pads.get(net, [])):
                    m = B.mask(g, net, l, tracks=True, min_track=0.0)
                    self.lab[k][m] = n
        inside = B.raster_outline(g)
        if only:
            (i0, j0), (i1, j1) = g.ij(*only[:2]), g.ij(*only[2:])
            m = np.zeros_like(inside)
            m[i0:i1, j0:j1] = True
            inside &= m
        idx = np.arange(6 * g.ny * g.nx).reshape(6, g.ny, g.nx)
        I, J, V = [], [], []

        def join(a, b, c):
            I.append(a.ravel()), J.append(b.ravel()), V.append(np.broadcast_to(c, a.shape).ravel())
        h = cell * 1e-3
        for k, l in enumerate(S.LAYERS):
            t = cu[l] * 1e-3
            fr = 0.8 * (S.DIEL[min(k, 4)] + S.DIEL[max(k - 1, 0)]) / 2 * 1e-3                 # the FR-4 beside each copper layer, along the board
            for a, b in (((slice(None), slice(None, -1)), (slice(None), slice(1, None))), ((slice(None, -1), slice(None)), (slice(1, None), slice(None)))):
                la, lb = self.lab[k][a], self.lab[k][b]
                ok = inside[a] & inside[b]
                join(idx[k][a], idx[k][b], np.where(ok, fr + np.where((la == lb) & (la > 0), K_CU * t, 0), 1e-9))
        down = np.stack([np.full((g.ny, g.nx), K_FR4 * h * h / (S.DIEL[k] * 1e-3)) for k in range(5)])
        number = {n: i for i, n in enumerate(nets, 1)}
        for net, vs in B.vias.items():
            for x, y, dr, dia, top, bot in vs:
                i, j = g.ij(x, y)
                if g.inside(i, j):
                    for k in range(5):
                        if self.lab[k, i, j] == number[net] and self.lab[k + 1, i, j] == number[net]:
                            down[k, i, j] += K_CU * math.pi * dr * 1e-3 * S.VIA_PLATING * 1e-3 / (S.DIEL[k] * 1e-3)
        for k in range(5):
            join(idx[k], idx[k + 1], np.where(inside, down[k], 1e-9))
        I, J, V = map(np.concatenate, (I, J, V))
        n = idx.size
        W = sp.coo_matrix((V, (I, J)), (n, n)).tocsr()
        W = W + W.T
        self.L = sp.diags(np.asarray(W.sum(1)).ravel()) - W
        self.idx, self.inside, self.area = idx, inside, h * h
        import pyamg
        self.help = pyamg.smoothed_aggregation_solver((self.L + self.films(10, 8)).tocsr(), max_coarse=500).aspreconditioner()

    def films(self, top, bot):
        D = np.full(self.idx.size, 1e-12)
        D[self.idx[0][self.inside]] += top * self.area
        D[self.idx[5][self.inside]] += bot * self.area
        return sp.diags(D)

    def feet(self, ref):
        """Where a part's heat goes in: its pads by their areas, without a chip's small ones, whose metal is a wire's width: (cells, shares)"""
        area = lambda q: abs(np.dot(q[:, 0], np.roll(q[:, 1], 1)) - np.dot(q[:, 1], np.roll(q[:, 0], 1))) / 2    # noqa: E731
        got = [(area(np.array(p["poly"])), p) for p in self.B.pads_by_ref[ref] if p["poly"] and "F.Cu" in p["layers"]]
        most = max(a for a, _ in got)
        c, s = [], []
        for a, p in got:
            if a > 0.2 * most:
                q = np.array(p["poly"])
                (i0, j0), (i1, j1) = self.g.ij(q[:, 0].min() + .05, q[:, 1].min() + .05), self.g.ij(q[:, 0].max() - .05, q[:, 1].max() - .05)
                k = self.idx[0][i0:i1 + 1, j0:j1 + 1].ravel()
                same = self.lab[0].ravel()[k] == self.lab[0][self.g.ij(p["x"], p["y"])]
                k = k[same] if same.any() else k
                c.append(k), s.append(np.full(len(k), a / len(k)))
        c, s = np.concatenate(c), np.concatenate(s)
        return c, s / s.sum()

    def at(self, T, ref):
        """The temperature of a part's feet, as its heat is shared among them"""
        c, s = self.feet(ref)
        return float((T.ravel()[c] * s).sum())

    def cells(self, ref, grow=0.0):
        """The cells of a part's pads on the top, or of the ring of `grow` mm round them."""
        g, m = self.g, np.zeros((self.g.ny, self.g.nx), bool)
        xs, ys = [], []
        for p in self.B.pads_by_ref[ref]:
            for x, y in p["poly"]:
                xs.append(x), ys.append(y)
            q = np.array(p["poly"])
            i0, j0 = g.ij(q[:, 0].min(), q[:, 1].min())
            i1, j1 = g.ij(q[:, 0].max(), q[:, 1].max())
            m[max(i0, 0):i1 + 1, max(j0, 0):j1 + 1] = True
        if grow:
            i0, j0 = g.ij(min(xs) - grow, min(ys) - grow)
            i1, j1 = g.ij(max(xs) + grow, max(ys) + grow)
            r = np.zeros_like(m)
            r[max(i0, 0):i1 + 1, max(j0, 0):j1 + 1] = True
            i0, j0 = g.ij(min(xs), min(ys))
            i1, j1 = g.ij(max(xs), max(ys))
            r[max(i0, 0):i1 + 1, max(j0, 0):j1 + 1] = False
            return r & self.inside
        return m & self.inside

    def solve(self, watts, room, fan=0.0):
        """{part: W} -> temperatures (6, ny, nx) in C, {chip: junction}. A chip is a point of its own, joined to its pads by its junction-to-board resistance shared by area:
        its heat goes where the copper takes it."""
        n = self.idx.size
        die = [r for r in watts if r in JUNCTION]
        q = np.zeros(n + len(die))
        I, J, V, own = [], [], [], np.zeros(n + len(die))
        for ref, w in watts.items():
            c, s = self.feet(ref)
            if ref in JUNCTION:
                k, y = n + die.index(ref), s / JUNCTION[ref]
                q[k] = w
                I += [c, np.full(len(c), k)]
                J += [np.full(len(c), k), c]
                V += [-y, -y]
                np.add.at(own, c, y)
                own[k] = y.sum()
            else:
                np.add.at(q, c, w * s)
        join = sp.coo_matrix((np.concatenate(V), (np.concatenate(I), np.concatenate(J))), (n + len(die),) * 2).tocsr() if die else sp.csr_matrix((n, n))
        join = join + sp.diags(own)
        both = spla.LinearOperator(join.shape, lambda v: np.r_[self.help @ v[:n], v[n:] / own[n:]])
        A = self.inside.sum() * self.area
        mean, x = room + sum(watts.values()) / (18 * A), None
        for turn in range(4):
            Tf, d = 273 + (mean + room) / 2, max(mean - room, 1)
            wide = self.inside.sum() * self.area / (2 * (0.2 + 0.15))                              # area over perimeter
            ra = 9.81 / Tf * d * wide ** 3 / (1.7e-5 * 2.4e-5)
            conv = 0.54 * 0.027 / wide * ra ** 0.25
            forced = 0.664 * 0.027 / 0.2 * (fan * 0.2 / 1.7e-5) ** 0.5 * 0.89 if fan else 0
            rad = 0.9 * SIGMA * ((mean + 273) ** 4 - (room + 273) ** 4) / d
            top, bot = max(conv, forced) + rad, max(conv / 2, forced) + rad
            D = self.films(top, bot)
            x, no = spla.cg((sp.block_diag((self.L + D, sp.csr_matrix((len(die), len(die))))) + join).tocsr(), q, x0=x, rtol=1e-5, maxiter=300, M=both)
            assert not no, "the solver did not come to an end"
            new = room + float(x[:n].reshape(self.idx.shape)[0][self.inside].mean())
            if abs(new - mean) < 1:
                break
            mean = new
        self.film = top, bot
        assert abs((D @ x[:n]).sum() / sum(watts.values()) - 1) < 0.01, "heat is lost"
        return x[:n].reshape(self.idx.shape) + room, {r: float(x[n + k]) + room for k, r in enumerate(die)}


def chips(k):
    return dict(chip="U3%d00" % k, hi="Q3%d00" % k, lo="Q3%d01" % k, coil="L3%d00" % k, snub="R3%d09" % k)


def work(case):
    _, on, times, rest, room, fan = case
    if times == "TI":
        w = {"U210": 1.8}
        return (w,) + Plate(P.B, only=(124, 74, 200, 150), cu={"F.Cu": .07, "In1.Cu": .035, "In2.Cu": 1e-4, "In3.Cu": 1e-4, "In4.Cu": .035, "B.Cu": .07}).solve(w, room)
    w = {chips(k)[part]: p * times for k in on for part, p in supply_loss().items() if p}
    if rest:
        w.update(OTHERS)
    return (w,) + P.solve(w, room, fan)


# 5 V at 8 A: gen/design.py's 1.8 W in the chip (TI's curve, 94.5 % at 8 A, says as much), and the coil 9 mohm; the input at 20 A; the hubs by their tables' currents: estimates to a tenth of a watt
OTHERS = {"U210": 1.8, "L230": 0.9, "U220": 0.35, "Q200": 0.8, "Q201": 0.8, "R205": 0.4, "U100": 0.15, "U120": 0.3, "U160": 0.4, "U180": 0.4, "U601": 0.1}


def main(only="", limits=None, plot=False):
    global LIMIT_SUP, LIMIT_5V, LIMIT_IN
    if limits:
        LIMIT_5V, LIMIT_SUP, LIMIT_IN = limits
    global P
    B = board()
    P = Plate(B)
    print("%d x %d x 6 cells; copper on %s of each layer" % (P.g.nx, P.g.ny, ", ".join("%.0f %%" % (100 * (P.lab[k][P.inside] > 0).mean()) for k in range(6))))
    usual, tot = supply_loss(), sum(supply_loss().values())
    print("A supply at 20 V and 3 A loses %.2f W (%s): %.1f %% (TI's board 3 %%). At 12 V and 5 A %.2f W, at 5 V and 5 A %.2f W" % (
        tot, ", ".join("%s %.2f" % x for x in usual.items()), 100 * tot / (60 + tot), sum(supply_loss(11.9, 5, 12).values()), sum(supply_loss(5, 5, 12).values())))
    bad = 0
    cases = [("SUPPLY %d alone" % k, [k], 1, 0, 25, 0) for k in (1, 2, 3, 4)] + [
        ("SUPPLY 1 alone, 1.6 times the loss", [1], 1.6, 0, 25, 0), ("SUPPLY 4 alone, 1.6 times the loss", [4], 1.6, 0, 25, 0),
        ("all four", [1, 2, 3, 4], 1, 0, 25, 0), ("1 to 3, and 5 V at 8 A", [1, 2, 3], 1, 1, 25, 0),
        ("1 to 3, and 5 V at 8 A, room 40 C", [1, 2, 3], 1, 1, 40, 0), ("1 to 3, and 5 V at 8 A, room 40 C, air at 1 m/s", [1, 2, 3], 1, 1, 40, 1.0),
        ("1 to 3 at 1.6 times the loss, and 5 V at 8 A", [1, 2, 3], 1.6, 1, 25, 0), ("the same, room 40 C", [1, 2, 3], 1.6, 1, 40, 0),
        ("only 5 V at 8 A", [], 1, 1, 25, 0), ("TI's board, 1.8 W", [], "TI", 0, 25, 0)]
    keep = None
    cases = [c for c in cases if only in c[0]]
    with multiprocessing.get_context("fork").Pool(5) as pool:
        done = pool.map(work, cases, chunksize=1)
    for (name, on, times, rest, room, fan), (w, T, die) in zip(cases, done):
        if times == "TI":
            k = (die["U210"] - room) / w["U210"]
            print("%-52s %.0f K/W from the 5 V converter to the room; its table says 30%s" % (name, k, "" if 27 < k < 33 else "   <-"))
            bad += not 27 < k < 33
            continue
        tj, sup, five = {k: die[chips(k)["chip"]] for k in on}, P.at(T, "TH501"), P.at(T, "TH500")
        says = "" if not on else ("; chips " + ", ".join("%d: %.0f" % x for x in tj.items()) + "; TH501 %.0f" % sup)
        t5 = ""
        if rest:
            t5 = "; 5 V converter %.0f, TH500 %.0f; input FET %.0f, TH502 %.0f" % (die["U210"], five, P.at(T, "Q200"), P.at(T, "TH502"))
        over = max([0] + list(tj.values())) > 150 and sup < LIMIT_SUP or die.get("U210", 0) > 150 and five < LIMIT_5V
        trips = times == 1 and (sup > LIMIT_SUP - 3 or five > LIMIT_5V - 3 or P.at(T, "TH502") > LIMIT_IN - 3)
        bad += trips
        bad += over
        print("%-52s %4.1f W, board %3.0f to %3.0f C%s%s%s" % (name, sum(w.values()), T[0][P.inside].min(), T[0][P.inside].max(), says, t5, "   <- hotter than 150 and nothing stops it" if over else "   <- within 3 C of a limit that switches everything off" if trips else ""))
        if name == "1 to 3, and 5 V at 8 A":
            keep = T, die
        if name.startswith("only"):
            print("%52s   the limit of %.0f C at TH500 comes when the chip is at %.0f C" % ("", LIMIT_5V, room + (die["U210"] - room) * (LIMIT_5V - room) / (five - room)))
        if len(on) == 1 and times == 1:
            print("%52s   the limit of %.0f C at TH501 comes when this chip is at %.0f C" % ("", LIMIT_SUP, room + (tj[on[0]] - room) * (LIMIT_SUP - room) / (sup - room)))
    if plot:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        f, a = plt.subplots(figsize=(8, 5.6))
        top = np.where(P.inside, keep[0][0], np.nan)
        os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
        np.savez_compressed(os.path.join(ROOT, "build", "heat.npz"), top=top.astype(np.float32), chips=np.array(sorted(keep[1])), junction=np.array([keep[1][k] for k in sorted(keep[1])]))      # for tools/readme_figures.py
        im = a.imshow(top, extent=(0, 200, 150, 0), cmap="inferno")
        f.colorbar(im, label="C on the top, room 25 C", shrink=0.8)
        a.set_title("Supplies 1 to 3 at 60 W and the 5 V rail at 8 A, still air", fontsize=9)
        f.tight_layout(), f.savefig(os.path.join(HERE, "thermal.png"), dpi=100)
    return bad


if __name__ == "__main__":
    sys.exit(int(main(plot="--plot" in sys.argv) > 0))
